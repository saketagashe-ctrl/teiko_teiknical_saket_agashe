import csv
import sqlite3

from constants import (
    CSV_PATH,
    DB_PATH,
    POPULATIONS,
    PERCENTAGE_TOTAL,
    PERCENTAGE_TOLERANCE,
)


# Read the CSV file and return each sample as a dictionary.
def extract_data():
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        rows = list(reader)

    return rows


# Convert CSV rows into records for the four database tables.
# Remove repeated project and subject entries, convert numeric values,
# and check for inconsistent subject metadata or duplicate samples.
def transform_data(rows):
    projects = set()
    subjects = {}
    samples = {}
    cell_counts = []

    for row in rows:
        project_id = row["project"]
        subject_id = row["subject"]
        sample_id = row["sample"]

        projects.add(project_id)

        response = row["response"].strip()

        if response == "":
            response = None

        subject = (
            subject_id,
            project_id,
            row["condition"],
            int(row["age"]),
            row["sex"],
            row["treatment"],
            response,
        )

        if subject_id in subjects:
            if subjects[subject_id] != subject:
                raise ValueError(
                    f"Inconsistent metadata for subject {subject_id}"
                )

        subjects[subject_id] = subject

        if sample_id in samples:
            raise ValueError(f"Duplicate sample ID: {sample_id}")

        sample = (
            sample_id,
            subject_id,
            row["sample_type"],
            int(row["time_from_treatment_start"]),
        )

        samples[sample_id] = sample

        for population in POPULATIONS:
            count = int(row[population])

            if count < 0:
                raise ValueError(
                    f"Negative count for {sample_id}, {population}"
                )

            cell_count = (sample_id, population, count)
            cell_counts.append(cell_count)

    project_records = []

    for project_id in sorted(projects):
        project_records.append((project_id,))

    records = {
        "projects": project_records,
        "subjects": list(subjects.values()),
        "samples": list(samples.values()),
        "cell_counts": cell_counts,
    }

    return records


# Create the database tables and their validation constraints.
# Foreign keys connect projects, subjects, samples, and cell counts.
def create_schema(connection):
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS projects (
            project_id TEXT PRIMARY KEY NOT NULL
        );

        CREATE TABLE IF NOT EXISTS subjects (
            subject_id TEXT PRIMARY KEY NOT NULL,
            project_id TEXT NOT NULL,
            condition TEXT NOT NULL,
            age INTEGER NOT NULL CHECK (age >= 0),
            sex TEXT NOT NULL CHECK (sex IN ('M', 'F')),
            treatment TEXT NOT NULL,
            response TEXT CHECK (response IN ('yes', 'no')),
            FOREIGN KEY (project_id)
                REFERENCES projects(project_id)
        );

        CREATE TABLE IF NOT EXISTS samples (
            sample_id TEXT PRIMARY KEY NOT NULL,
            subject_id TEXT NOT NULL,
            sample_type TEXT NOT NULL,
            time_from_treatment_start INTEGER NOT NULL,
            FOREIGN KEY (subject_id)
                REFERENCES subjects(subject_id)
        );

        CREATE TABLE IF NOT EXISTS cell_counts (
            sample_id TEXT NOT NULL,
            population TEXT NOT NULL CHECK (
                population IN (
                    'b_cell',
                    'cd8_t_cell',
                    'cd4_t_cell',
                    'nk_cell',
                    'monocyte'
                )
            ),
            count INTEGER NOT NULL CHECK (count >= 0),
            PRIMARY KEY (sample_id, population),
            FOREIGN KEY (sample_id)
                REFERENCES samples(sample_id)
        );
    """)


# Replace existing records with the transformed CSV data.
# Run all deletions and insertions in one transaction so a failed
# insertion rolls back the changes and preserves previously loaded data.
def load_data(connection, records):
    with connection:
        # Delete children before parents.
        connection.execute("DELETE FROM cell_counts")
        connection.execute("DELETE FROM samples")
        connection.execute("DELETE FROM subjects")
        connection.execute("DELETE FROM projects")

        # Insert parents before children.
        connection.executemany(
            """
            INSERT INTO projects (project_id)
            VALUES (?)
            """,
            records["projects"],
        )

        connection.executemany(
            """
            INSERT INTO subjects (
                subject_id,
                project_id,
                condition,
                age,
                sex,
                treatment,
                response
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            records["subjects"],
        )

        connection.executemany(
            """
            INSERT INTO samples (
                sample_id,
                subject_id,
                sample_type,
                time_from_treatment_start
            )
            VALUES (?, ?, ?, ?)
            """,
            records["samples"],
        )

        connection.executemany(
            """
            INSERT INTO cell_counts (
                sample_id,
                population,
                count
            )
            VALUES (?, ?, ?)
            """,
            records["cell_counts"],
        )


# Create a view containing each population's count and percentage
# of the total cells in its sample. Zero totals produce NULL percentages.
def create_summary_view(connection):
    connection.execute("""
        CREATE VIEW IF NOT EXISTS population_frequencies AS

        WITH sample_totals AS (
            SELECT
                sample_id,
                SUM(count) AS total_count
            FROM cell_counts
            GROUP BY sample_id
        )

        SELECT
            c.sample_id AS sample,
            t.total_count,
            c.population,
            c.count,
            100.0 * c.count / NULLIF(t.total_count, 0) AS percentage
        FROM cell_counts AS c
        JOIN sample_totals AS t
            ON c.sample_id = t.sample_id
    """)


# Confirm that each table contains the expected number of records.
# Raise an error if a database row count differs from the prepared data.
def verify_row_counts(connection, records):
    queries = {
        "projects": "SELECT COUNT(*) FROM projects",
        "subjects": "SELECT COUNT(*) FROM subjects",
        "samples": "SELECT COUNT(*) FROM samples",
        "cell_counts": "SELECT COUNT(*) FROM cell_counts",
    }

    for table_name, query in queries.items():
        result = connection.execute(query).fetchone()
        actual_count = result[0]
        expected_count = len(records[table_name])

        if actual_count != expected_count:
            raise RuntimeError(
                f"{table_name}: expected {expected_count} rows, "
                f"found {actual_count}"
            )

        print(f"{table_name}: {actual_count} rows loaded")


# Display the first ten summary rows to check the Part 2 output.
# Round percentages only for display, preserving precision in the view.
def display_summary_preview(connection):
    summary_rows = connection.execute("""
        SELECT
            sample,
            total_count,
            population,
            count,
            percentage
        FROM population_frequencies
        ORDER BY sample, population
        LIMIT 10
    """).fetchall()

    print("\nPopulation frequencies — first 10 rows:")
    print("sample | total_count | population | count | percentage")

    for row in summary_rows:
        sample, total_count, population, count, percentage = row

        if percentage is None:
            display_percentage = "undefined"
        else:
            display_percentage = f"{percentage:.2f}%"

        print(
            f"{sample} | {total_count} | {population} | "
            f"{count} | {display_percentage}"
        )


# Coordinate extraction, transformation, database loading,
# verification, and the summary preview. Always close the connection.
def main():
    rows = extract_data()
    print(f"Extracted {len(rows)} samples.")

    records = transform_data(rows)

    for table_name, table_records in records.items():
        print(f"{table_name}: {len(table_records)} records prepared")

    connection = sqlite3.connect(DB_PATH)

    try:
        connection.execute("PRAGMA foreign_keys = ON")

        create_schema(connection)
        load_data(connection, records)
        create_summary_view(connection)
        connection.commit()

        verify_row_counts(connection, records)
        display_summary_preview(connection)

    finally:
        connection.close()

# Check population completeness and percentage totals for every sample.
# Report zero-total samples separately because their percentages are undefined.
def validate_summary(connection):
    incomplete_samples = connection.execute(
        """
        SELECT
            s.sample_id,
            COUNT(c.population)
        FROM samples AS s
        LEFT JOIN cell_counts AS c
            ON s.sample_id = c.sample_id
        GROUP BY s.sample_id
        HAVING COUNT(c.population) != ?
        """,
        (len(POPULATIONS),),
    ).fetchall()

    if incomplete_samples:
        raise ValueError(
            f"{len(incomplete_samples)} samples have missing "
            "or unexpected population records."
        )

    invalid_totals = connection.execute(
        """
        SELECT
            sample,
            SUM(percentage)
        FROM population_frequencies
        WHERE total_count > 0
        GROUP BY sample
        HAVING ABS(SUM(percentage) - ?) > ?
        """,
        (PERCENTAGE_TOTAL, PERCENTAGE_TOLERANCE),
    ).fetchall()

    if invalid_totals:
        raise ValueError(
            f"{len(invalid_totals)} samples have percentages "
            "that do not sum to approximately 100%."
        )

    result = connection.execute("""
        SELECT COUNT(DISTINCT sample)
        FROM population_frequencies
        WHERE total_count = 0
    """).fetchone()

    zero_total_count = result[0]

    print("\nSummary validation passed.")
    print(f"Each sample contains {len(POPULATIONS)} populations.")
    print("Percentages sum to approximately 100% for nonzero samples.")
    print(f"Samples with undefined percentages: {zero_total_count}")


if __name__ == "__main__":
    main()
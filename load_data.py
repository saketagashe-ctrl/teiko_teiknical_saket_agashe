import csv
import sqlite3
import query

from constants import (
    CSV_PATH,
    DB_PATH,
    POPULATIONS,
    PERCENTAGE_TOTAL,
    PERCENTAGE_TOLERANCE,
    SUMMARY_PREVIEW_LIMIT,
)


# Read the source CSV into a list of sample dictionaries.
# Input: None; uses CSV_PATH from constants.py.
# Output: A list of dictionaries mapping column names to CSV string values.d
def extract_data():
    with CSV_PATH.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        rows = list(reader)

    return rows


# Organize CSV rows into records for the four database tables.
# Input: A list of dictionaries returned by extract_data().
# Output: A dictionary mapping table names to lists of tuples ready for insertion.
def transform_data(rows):
    # A set deduplicates projects; dictionaries identify repeated subjects and samples.
    # Repeated subjects must have matching metadata; repeated sample IDs raise an error.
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

        # Numeric strings become integers, and blank responses become None (SQL NULL).
        # The five population columns become five separate cell-count records per sample.
        # Tuple values must follow the column order in the corresponding INSERT statements.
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


# Create the relational tables and constraints defined in query.py.
# Input: An open SQLite connection.
# Output: None; creates any missing tables in the connected database.
def create_schema(connection):
    connection.executescript(query.CREATE_SCHEMA)


# Replace existing table contents with the transformed records.
# Input: An open SQLite connection and the dictionary returned by transform_data().
# Output: None; updates the database and commits the transaction on success.
def load_data(connection, records):
    with connection:
        connection.execute(query.DELETE_CELL_COUNTS)
        connection.execute(query.DELETE_SAMPLES)
        connection.execute(query.DELETE_SUBJECTS)
        connection.execute(query.DELETE_PROJECTS)

        connection.executemany(
            query.INSERT_PROJECTS,
            records["projects"],
        )

        connection.executemany(
            query.INSERT_SUBJECTS,
            records["subjects"],
        )

        connection.executemany(
            query.INSERT_SAMPLES,
            records["samples"],
        )

        connection.executemany(
            query.INSERT_CELL_COUNTS,
            records["cell_counts"],
        )


# Create the view that calculates sample totals and population percentages.
# Input: An open SQLite connection.
# Output: None; creates population_frequencies if it does not already exist.
def create_summary_view(connection):
    connection.execute(query.CREATE_SUMMARY_VIEW)


# Check that each table contains the expected number of records.
# Input: An open SQLite connection and the transformed records dictionary.
# Output: None; prints row counts or raises RuntimeError when a count differs.
def verify_row_counts(connection, records):
    for table_name, statement in query.ROW_COUNT_QUERIES.items():
        result = connection.execute(statement).fetchone()

        actual_count = result[0]
        expected_count = len(records[table_name])

        if actual_count != expected_count:
            raise RuntimeError(
                f"{table_name}: expected {expected_count} rows, "
                f"found {actual_count}"
            )

        print(f"{table_name}: {actual_count} rows loaded")


# Check population completeness and percentage totals for each sample.
# Input: An open SQLite connection; expected values come from constants.py.
# Output: None; prints validation results or raises ValueError for failed checks.
def validate_summary(connection):
    parameters = (len(POPULATIONS),)

    incomplete_samples = connection.execute(
        query.FIND_INCOMPLETE_SAMPLES,
        parameters,
    ).fetchall()

    if incomplete_samples:
        raise ValueError(
            f"{len(incomplete_samples)} samples have missing "
            "or unexpected population records."
        )

    parameters = (
        PERCENTAGE_TOTAL,
        PERCENTAGE_TOLERANCE,
    )

    invalid_totals = connection.execute(
        query.FIND_INVALID_PERCENTAGE_TOTALS,
        parameters,
    ).fetchall()

    if invalid_totals:
        raise ValueError(
            f"{len(invalid_totals)} samples have percentages "
            "that do not sum to approximately 100%."
        )

    result = connection.execute(
        query.COUNT_ZERO_TOTAL_SAMPLES
    ).fetchone()

    zero_total_count = result[0]

    print("\nSummary validation passed.")
    print(f"Each sample contains {len(POPULATIONS)} populations.")
    print("Percentages sum to approximately 100% for nonzero samples.")
    print(f"Samples with undefined percentages: {zero_total_count}")


# Print a limited preview of the population-frequency summary.
# Input: An open SQLite connection; the row limit comes from SUMMARY_PREVIEW_LIMIT.
# Output: None; prints sample IDs, totals, populations, counts, and percentages.
def display_summary_preview(connection):
    parameters = (SUMMARY_PREVIEW_LIMIT,)

    summary_rows = connection.execute(
        query.SELECT_SUMMARY_PREVIEW,
        parameters,
    ).fetchall()

    print(
        f"\nPopulation frequencies — "
        f"first {SUMMARY_PREVIEW_LIMIT} rows:"
    )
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


# Run extraction, transformation, loading, validation, and the summary preview.
# Input: None; file paths and settings come from constants.py.
# Output: None; creates or refreshes the database and prints progress and results.
def main():
    rows = extract_data()
    print(f"Extracted {len(rows)} samples.")

    records = transform_data(rows)

    for table_name, table_records in records.items():
        print(f"{table_name}: {len(table_records)} records prepared")

    connection = sqlite3.connect(DB_PATH)

    try:
        connection.execute(query.ENABLE_FOREIGN_KEYS)

        create_schema(connection)
        load_data(connection, records)
        create_summary_view(connection)
        connection.commit()

        verify_row_counts(connection, records)
        validate_summary(connection)
        display_summary_preview(connection)

    finally:
        connection.close()

# Run the pipeline only when this file is executed directly.
# Importing its functions from another module does not automatically run main().
if __name__ == "__main__":
    main()
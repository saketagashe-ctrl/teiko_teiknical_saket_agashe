# Create the normalized database tables and validation constraints.
CREATE_SCHEMA = """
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
"""


ENABLE_FOREIGN_KEYS = "PRAGMA foreign_keys = ON"


# Delete child records before parent records.
DELETE_CELL_COUNTS = "DELETE FROM cell_counts"
DELETE_SAMPLES = "DELETE FROM samples"
DELETE_SUBJECTS = "DELETE FROM subjects"
DELETE_PROJECTS = "DELETE FROM projects"


# Insert statements name columns explicitly to match the prepared tuples.
INSERT_PROJECTS = """
    INSERT INTO projects (project_id)
    VALUES (?)
"""


INSERT_SUBJECTS = """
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
"""


INSERT_SAMPLES = """
    INSERT INTO samples (
        sample_id,
        subject_id,
        sample_type,
        time_from_treatment_start
    )
    VALUES (?, ?, ?, ?)
"""


INSERT_CELL_COUNTS = """
    INSERT INTO cell_counts (
        sample_id,
        population,
        count
    )
    VALUES (?, ?, ?)
"""


# Calculate sample totals and population percentages from stored counts.
CREATE_SUMMARY_VIEW = """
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
"""


# Count records to verify that loading matches the prepared data.
ROW_COUNT_QUERIES = {
    "projects": "SELECT COUNT(*) FROM projects",
    "subjects": "SELECT COUNT(*) FROM subjects",
    "samples": "SELECT COUNT(*) FROM samples",
    "cell_counts": "SELECT COUNT(*) FROM cell_counts",
}


# Include samples with no counts when checking population completeness.
FIND_INCOMPLETE_SAMPLES = """
    SELECT
        s.sample_id,
        COUNT(c.population)
    FROM samples AS s
    LEFT JOIN cell_counts AS c
        ON s.sample_id = c.sample_id
    GROUP BY s.sample_id
    HAVING COUNT(c.population) != ?
"""


# Check percentage totals only where the sample total is positive.
FIND_INVALID_PERCENTAGE_TOTALS = """
    SELECT
        sample,
        SUM(percentage)
    FROM population_frequencies
    WHERE total_count > 0
    GROUP BY sample
    HAVING ABS(SUM(percentage) - ?) > ?
"""


COUNT_ZERO_TOTAL_SAMPLES = """
    SELECT COUNT(DISTINCT sample)
    FROM population_frequencies
    WHERE total_count = 0
"""


# Limit the preview using a parameter supplied by the caller.
SELECT_SUMMARY_PREVIEW = """
    SELECT
        sample,
        total_count,
        population,
        count,
        percentage
    FROM population_frequencies
    ORDER BY sample, population
    LIMIT ?
"""


# Retrieve all eligible sample-population records for the response analysis.
SELECT_RESPONSE_COHORT = """
    SELECT
        subjects.project_id,
        subjects.subject_id,
        subjects.response,
        samples.sample_id,
        samples.time_from_treatment_start,
        frequencies.population,
        frequencies.count,
        frequencies.total_count,
        frequencies.percentage
    FROM population_frequencies AS frequencies
    JOIN samples
        ON frequencies.sample = samples.sample_id
    JOIN subjects
        ON samples.subject_id = subjects.subject_id
    WHERE subjects.condition = ?
        AND subjects.treatment = ?
        AND samples.sample_type = ?
        AND subjects.response IN (?, ?)
    ORDER BY
        subjects.subject_id,
        samples.time_from_treatment_start,
        samples.sample_id,
        frequencies.population
"""


# Retrieve one row per eligible baseline sample, including subject metadata.
SELECT_BASELINE_SAMPLES = """
    SELECT
        samples.sample_id,
        subjects.subject_id,
        subjects.project_id,
        subjects.condition,
        subjects.treatment,
        subjects.response,
        subjects.sex,
        samples.sample_type,
        samples.time_from_treatment_start
    FROM samples
    JOIN subjects
        ON samples.subject_id = subjects.subject_id
    WHERE subjects.condition = ?
        AND subjects.treatment = ?
        AND samples.sample_type = ?
        AND samples.time_from_treatment_start = ?
    ORDER BY
        subjects.project_id,
        subjects.subject_id,
        samples.sample_id
"""


# Reuse the baseline query in the three summary queries below.
# Filter values remain parameterized.
BASELINE_SAMPLES_CTE = (
    "WITH baseline_samples AS (\n"
    + SELECT_BASELINE_SAMPLES
    + "\n)\n"
)


COUNT_BASELINE_SAMPLES_BY_PROJECT = BASELINE_SAMPLES_CTE + """
    SELECT
        project_id,
        COUNT(*) AS sample_count
    FROM baseline_samples
    GROUP BY project_id
    ORDER BY project_id
"""


COUNT_BASELINE_SUBJECTS_BY_RESPONSE = BASELINE_SAMPLES_CTE + """
    SELECT
        response,
        COUNT(DISTINCT subject_id) AS subject_count
    FROM baseline_samples
    GROUP BY response
    ORDER BY response
"""


COUNT_BASELINE_SUBJECTS_BY_SEX = BASELINE_SAMPLES_CTE + """
    SELECT
        sex,
        COUNT(DISTINCT subject_id) AS subject_count
    FROM baseline_samples
    GROUP BY sex
    ORDER BY sex
"""


# Calculate baseline B-cell counts across all treatments and sample types.
SELECT_BASELINE_MALE_RESPONDER_B_CELLS = """
    SELECT
        COUNT(*) AS sample_count,
        COUNT(DISTINCT subjects.subject_id) AS subject_count,
        AVG(cell_counts.count) AS average_b_cell_count
    FROM cell_counts
    JOIN samples
        ON cell_counts.sample_id = samples.sample_id
    JOIN subjects
        ON samples.subject_id = subjects.subject_id
    WHERE subjects.condition = ?
        AND subjects.sex = ?
        AND subjects.response = ?
        AND samples.time_from_treatment_start = ?
        AND cell_counts.population = ?
"""


# Retrieve the complete Part 2 summary from the database view.
SELECT_POPULATION_FREQUENCIES = """
    SELECT
        sample,
        total_count,
        population,
        count,
        percentage
    FROM population_frequencies
    ORDER BY sample, population
"""


# Join frequencies to metadata for dashboard cohort filters.
# Percentages are calculated before any display filters are applied.
SELECT_POPULATION_OVERVIEW = """
    SELECT
        f.sample,
        f.total_count,
        f.population,
        f.count,
        f.percentage,
        s.subject_id,
        u.project_id,
        u.condition,
        u.age,
        u.sex,
        u.treatment,
        u.response,
        s.sample_type,
        s.time_from_treatment_start
    FROM population_frequencies AS f
    JOIN samples AS s
        ON f.sample = s.sample_id
    JOIN subjects AS u
        ON s.subject_id = u.subject_id
    ORDER BY
        f.sample,
        f.population
"""


# Retrieve the samples contributing to the final B-cell average.
SELECT_BASELINE_MALE_RESPONDER_B_CELL_SAMPLES = """
    SELECT
        samples.sample_id,
        subjects.subject_id,
        subjects.project_id,
        subjects.condition,
        subjects.sex,
        subjects.response,
        subjects.treatment,
        samples.sample_type,
        samples.time_from_treatment_start,
        cell_counts.count AS b_cell_count
    FROM cell_counts
    JOIN samples
        ON cell_counts.sample_id = samples.sample_id
    JOIN subjects
        ON samples.subject_id = subjects.subject_id
    WHERE subjects.condition = ?
        AND subjects.sex = ?
        AND subjects.response = ?
        AND samples.time_from_treatment_start = ?
        AND cell_counts.population = ?
    ORDER BY
        subjects.project_id,
        subjects.subject_id,
        samples.sample_id
"""
import sqlite3
from statistics import median

import plotly.graph_objects as go
from scipy.stats import mannwhitneyu

import query

from constants import (
    DB_PATH,
    POPULATIONS,
    TARGET_CONDITION,
    TARGET_TREATMENT,
    TARGET_SAMPLE_TYPE,
    RESPONDER,
    NON_RESPONDER,
    SIGNIFICANCE_LEVEL,
    BASELINE_TIME,
    ANALYSIS_PREVIEW_LIMIT,
    OUTPUT_DIR,
    SAMPLE_BOXPLOT_PATH,
    SUBJECT_BOXPLOT_PATH,
    RESPONSE_LABELS,
    MALE_SEX,
    B_CELL_POPULATION,
)


# Summary: Retrieve the sample-population records for the response comparison.
# Inputs: An open SQLite connection configured to return sqlite3.Row objects.
# Outputs: A list of rows containing frequencies and sample/subject metadata.
def get_response_cohort(connection):
    # Values match the order of the placeholders in SELECT_RESPONSE_COHORT.
    parameters = (
        TARGET_CONDITION,
        TARGET_TREATMENT,
        TARGET_SAMPLE_TYPE,
        RESPONDER,
        NON_RESPONDER,
    )

    rows = connection.execute(
        query.SELECT_RESPONSE_COHORT,
        parameters,
    ).fetchall()

    return rows


# Summary: Display unique subject and sample counts for each response group.
# Inputs: The sample-population rows returned by get_response_cohort().
# Outputs: None; prints cohort counts.
def display_cohort_summary(rows):
    groups = {
        RESPONDER: {
            "subjects": set(),
            "samples": set(),
        },
        NON_RESPONDER: {
            "subjects": set(),
            "samples": set(),
        },
    }

    for row in rows:
        response = row["response"]

        # Each sample appears once per population; sets prevent double counting.
        groups[response]["subjects"].add(row["subject_id"])
        groups[response]["samples"].add(row["sample_id"])

    print(
        f"{TARGET_CONDITION} / "
        f"{TARGET_TREATMENT} / "
        f"{TARGET_SAMPLE_TYPE} cohort"
    )
    print(f"Population records: {len(rows)}")

    for response, group in groups.items():
        subject_count = len(group["subjects"])
        sample_count = len(group["samples"])

        print(
            f"Response '{response}': "
            f"{subject_count} subjects, "
            f"{sample_count} samples"
        )


# Summary: Average each population's percentage across a subject's visits.
# Inputs: The sample-population rows returned by get_response_cohort().
# Outputs: A list of subject-population dictionaries; prints excluded row count.
def calculate_subject_averages(rows):
    groups = {}
    excluded_records = 0

    for row in rows:
        percentage = row["percentage"]

        # Zero-total samples have undefined percentages and cannot be averaged.
        if percentage is None:
            excluded_records += 1
            continue

        # Group by both subject and population to keep populations separate.
        key = (row["subject_id"], row["population"])

        if key not in groups:
            groups[key] = {
                "subject_id": row["subject_id"],
                "population": row["population"],
                "response": row["response"],
                "percentage_total": 0.0,
                "sample_count": 0,
            }

        group = groups[key]

        if group["response"] != row["response"]:
            raise ValueError(
                f"Inconsistent response for subject {row['subject_id']}"
            )

        group["percentage_total"] += percentage
        group["sample_count"] += 1

    subject_averages = []

    for group in groups.values():
        # Average sample percentages so each included visit has equal weight.
        average_percentage = (
            group["percentage_total"] / group["sample_count"]
        )

        record = {
            "subject_id": group["subject_id"],
            "population": group["population"],
            "response": group["response"],
            "average_percentage": average_percentage,
            "sample_count": group["sample_count"],
        }

        subject_averages.append(record)

    print(
        "\nPopulation records with undefined percentages excluded:",
        excluded_records,
    )

    return subject_averages


# Summary: Display the number of subject averages and a limited preview.
# Inputs: The list returned by calculate_subject_averages().
# Outputs: None; prints subject-average records.
def display_subject_averages(subject_averages):
    print(
        "Subject-population averages:",
        len(subject_averages),
    )

    print(
        f"\nFirst {ANALYSIS_PREVIEW_LIMIT} subject averages:"
    )

    for record in subject_averages[:ANALYSIS_PREVIEW_LIMIT]:
        # Formatting changes display precision, not the stored values.
        print(
            f"{record['subject_id']} | "
            f"{record['population']} | "
            f"response={record['response']} | "
            f"mean={record['average_percentage']:.2f}% | "
            f"samples={record['sample_count']}"
        )


# Summary: Compare response groups for each population with corrected p-values.
# Inputs: The list returned by calculate_subject_averages().
# Outputs: A list of dictionaries containing group summaries and test results.
def compare_response_groups(subject_averages):
    results = []
    number_of_tests = len(POPULATIONS)

    for population in POPULATIONS:
        responder_values = []
        non_responder_values = []

        for record in subject_averages:
            if record["population"] != population:
                continue

            value = record["average_percentage"]

            if record["response"] == RESPONDER:
                responder_values.append(value)
            elif record["response"] == NON_RESPONDER:
                non_responder_values.append(value)

        if len(responder_values) == 0 or len(non_responder_values) == 0:
            raise ValueError(
                f"Both response groups need data for {population}."
            )

        # One value per subject avoids treating repeated visits as independent.
        # The two-sided test considers differences in either direction.
        test = mannwhitneyu(
            responder_values,
            non_responder_values,
            alternative="two-sided",
            method="asymptotic",
        )

        # Bonferroni adjusts for testing all five populations.
        adjusted_p_value = test.pvalue * number_of_tests

        if adjusted_p_value > 1.0:
            adjusted_p_value = 1.0

        responder_median = median(responder_values)
        non_responder_median = median(non_responder_values)

        # This describes the difference in medians; the test compares distributions.
        median_difference = responder_median - non_responder_median
        significant = adjusted_p_value < SIGNIFICANCE_LEVEL

        result = {
            "population": population,
            "responder_count": len(responder_values),
            "non_responder_count": len(non_responder_values),
            "responder_median": responder_median,
            "non_responder_median": non_responder_median,
            "median_difference": median_difference,
            "u_statistic": float(test.statistic),
            "p_value": float(test.pvalue),
            "adjusted_p_value": float(adjusted_p_value),
            "significant": bool(significant),
        }

        results.append(result)

    return results


# Summary: Display group summaries and statistical conclusions.
# Inputs: The list returned by compare_response_groups().
# Outputs: None; prints medians, test statistics, and p-values.
def display_statistical_results(results):
    print("\nResponder comparison using subject averages")
    print("Test: two-sided Mann–Whitney U")
    print("Multiple testing correction: Bonferroni")
    print(f"Significance threshold: {SIGNIFICANCE_LEVEL}")

    for result in results:
        if result["significant"]:
            conclusion = "Significant"
        else:
            conclusion = "Not significant"

        print(f"\n{result['population']}")

        print(
            f"  Responders: n={result['responder_count']}, "
            f"median={result['responder_median']:.2f}%"
        )

        print(
            f"  Non-responders: n={result['non_responder_count']}, "
            f"median={result['non_responder_median']:.2f}%"
        )

        # Subtracting percentages gives a difference in percentage points.
        print(
            f"  Median difference: "
            f"{result['median_difference']:.2f} percentage points"
        )

        print(f"  U statistic: {result['u_statistic']:.2f}")

        # General number formatting keeps very small p-values readable.
        print(f"  Raw p-value: {result['p_value']:.4g}")
        print(
            f"  Adjusted p-value: "
            f"{result['adjusted_p_value']:.4g}"
        )

        print(f"  Conclusion: {conclusion}")


# Summary: Build grouped population boxplots comparing response groups.
# Inputs: Records, the percentage column name, and a chart title.
# Outputs: A Plotly Figure.
def create_response_boxplot(records, value_column, title):
    figure = go.Figure()

    for response in (RESPONDER, NON_RESPONDER):
        populations = []
        percentages = []

        for record in records:
            if record["response"] != response:
                continue

            value = record[value_column]

            if value is None:
                continue

            populations.append(record["population"])
            percentages.append(value)

        # Each response group supplies one trace containing all populations.
        # Repeated x-axis categories produce a separate box for each population.
        figure.add_trace(
            go.Box(
                x=populations,
                y=percentages,
                name=RESPONSE_LABELS[response],
                boxpoints="outliers",
            )
        )

    figure.update_layout(
        title=title,
        xaxis_title="Cell population",
        yaxis_title="Relative frequency (%)",
        boxmode="group",
        template="plotly_white",
        legend_title_text="Response",
    )

    figure.update_xaxes(
        categoryorder="array",
        categoryarray=list(POPULATIONS),
    )

    return figure


# Summary: Save sample and subject-average boxplots as interactive HTML files.
# Inputs: Sample-population rows and subject-population average dictionaries.
# Outputs: None; writes two HTML files and prints their paths.
def save_response_boxplots(rows, subject_averages):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    cohort_title = (
        f"{TARGET_CONDITION} / "
        f"{TARGET_TREATMENT} / "
        f"{TARGET_SAMPLE_TYPE}"
    )

    sample_figure = create_response_boxplot(
        rows,
        "percentage",
        f"{cohort_title} — individual samples, all visits",
    )

    subject_figure = create_response_boxplot(
        subject_averages,
        "average_percentage",
        f"{cohort_title} — subject averages across visits",
    )

    # Embed Plotly's JavaScript so the charts can open without internet access.
    sample_figure.write_html(
        str(SAMPLE_BOXPLOT_PATH),
        include_plotlyjs=True,
    )

    subject_figure.write_html(
        str(SUBJECT_BOXPLOT_PATH),
        include_plotlyjs=True,
    )

    print(f"\nSample boxplots saved to: {SAMPLE_BOXPLOT_PATH}")
    print(f"Subject boxplots saved to: {SUBJECT_BOXPLOT_PATH}")


# Summary: Retrieve baseline samples matching the Part 4 cohort filters.
# Inputs: An open SQLite connection configured to return sqlite3.Row objects.
# Outputs: A list containing one row per eligible baseline sample.
def get_baseline_samples(connection):
    parameters = (
        TARGET_CONDITION,
        TARGET_TREATMENT,
        TARGET_SAMPLE_TYPE,
        BASELINE_TIME,
    )

    # No response filter is applied because Part 4 includes unknown responses.
    rows = connection.execute(
        query.SELECT_BASELINE_SAMPLES,
        parameters,
    ).fetchall()

    return rows


# Summary: Display baseline sample and subject totals with a limited preview.
# Inputs: The rows returned by get_baseline_samples().
# Outputs: None; prints baseline counts and sample metadata.
def display_baseline_samples(rows):
    subject_ids = set()

    for row in rows:
        # A subject could contribute more than one eligible baseline sample.
        subject_ids.add(row["subject_id"])

    print(
        f"\nBaseline {TARGET_CONDITION} / "
        f"{TARGET_TREATMENT} / "
        f"{TARGET_SAMPLE_TYPE} subset"
    )
    print(f"Samples: {len(rows)}")
    print(f"Unique subjects: {len(subject_ids)}")

    print(
        f"\nFirst {ANALYSIS_PREVIEW_LIMIT} baseline samples:"
    )

    for row in rows[:ANALYSIS_PREVIEW_LIMIT]:
        print(
            f"{row['sample_id']} | "
            f"{row['subject_id']} | "
            f"{row['project_id']} | "
            f"response={row['response']} | "
            f"sex={row['sex']}"
        )


# Summary: Query baseline sample counts by project and subject counts by response/sex.
# Inputs: An open SQLite connection configured to return sqlite3.Row objects.
# Outputs: A dictionary containing the three sets of summary rows.
def get_baseline_counts(connection):
    parameters = (
        TARGET_CONDITION,
        TARGET_TREATMENT,
        TARGET_SAMPLE_TYPE,
        BASELINE_TIME,
    )

    # Each query reuses the baseline filters and their four placeholders.
    project_counts = connection.execute(
        query.COUNT_BASELINE_SAMPLES_BY_PROJECT,
        parameters,
    ).fetchall()

    response_counts = connection.execute(
        query.COUNT_BASELINE_SUBJECTS_BY_RESPONSE,
        parameters,
    ).fetchall()

    sex_counts = connection.execute(
        query.COUNT_BASELINE_SUBJECTS_BY_SEX,
        parameters,
    ).fetchall()

    return {
        "projects": project_counts,
        "responses": response_counts,
        "sexes": sex_counts,
    }


# Summary: Display the three baseline subset summaries.
# Inputs: The dictionary returned by get_baseline_counts().
# Outputs: None; prints sample counts and distinct subject counts.
def display_baseline_counts(counts):
    print("\nBaseline samples by project:")

    for row in counts["projects"]:
        print(f"  {row['project_id']}: {row['sample_count']} samples")

    print("\nBaseline subjects by response:")

    for row in counts["responses"]:
        response = row["response"]

        # Retain missing responses as a separate group rather than dropping them.
        if response is None:
            label = "Unknown"
        else:
            label = RESPONSE_LABELS[response]

        print(f"  {label}: {row['subject_count']} subjects")

    print("\nBaseline subjects by sex:")

    for row in counts["sexes"]:
        print(f"  {row['sex']}: {row['subject_count']} subjects")


# Summary: Calculate the baseline B-cell average for male melanoma responders.
# Inputs: An open SQLite connection configured to return sqlite3.Row objects.
# Outputs: One row containing sample count, subject count, and average B-cell count.
def get_baseline_male_responder_b_cells(connection):
    parameters = (
        TARGET_CONDITION,
        MALE_SEX,
        RESPONDER,
        BASELINE_TIME,
        B_CELL_POPULATION,
    )

    result = connection.execute(
        query.SELECT_BASELINE_MALE_RESPONDER_B_CELLS,
        parameters,
    ).fetchone()

    return result


# Summary: Display the baseline male-responder B-cell average.
# Inputs: The row returned by get_baseline_male_responder_b_cells().
# Outputs: None; prints cohort counts and the average to two decimal places.
def display_baseline_male_responder_b_cells(result):
    print("\nBaseline B cells in male melanoma responders")
    print("Includes all treatments and sample types.")
    print(f"Samples: {result['sample_count']}")
    print(f"Unique subjects: {result['subject_count']}")

    # SQL AVG returns NULL when no records match the filters.
    average_count = result["average_b_cell_count"]

    if average_count is None:
        print("Average B-cell count: unavailable; no matching samples.")
    else:
        print(f"Average B-cell count: {average_count:.2f}")


# Summary: Run response comparisons, export plots, and preview baseline samples.
# Inputs: None; uses the existing database and settings from constants.py.
# Outputs: None; prints analysis results and saves interactive HTML charts.
def main():
    # sqlite3.connect() would otherwise create an empty database if missing.
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            "Database not found. Run python load_data.py first."
        )

    connection = sqlite3.connect(DB_PATH)

    try:
        # Allow query results to be accessed by column name.
        connection.row_factory = sqlite3.Row

        rows = get_response_cohort(connection)

        if len(rows) == 0:
            raise ValueError(
                "No samples match the response analysis filters."
            )

        display_cohort_summary(rows)

        subject_averages = calculate_subject_averages(rows)
        display_subject_averages(subject_averages)

        results = compare_response_groups(subject_averages)
        display_statistical_results(results)

        save_response_boxplots(rows, subject_averages)

        baseline_samples = get_baseline_samples(connection)
        display_baseline_samples(baseline_samples)

        baseline_counts = get_baseline_counts(connection)
        display_baseline_counts(baseline_counts)

        b_cell_summary = get_baseline_male_responder_b_cells(connection)
        display_baseline_male_responder_b_cells(b_cell_summary)

    finally:
        # Release the connection even if a calculation or file export fails.
        connection.close()


if __name__ == "__main__":
    main()
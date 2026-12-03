import sqlite3
from statistics import median
import plotly.graph_objects as go
from scipy.stats import mannwhitneyu

from constants import (
    DB_PATH,
    POPULATIONS,
    TARGET_CONDITION,
    TARGET_TREATMENT,
    TARGET_SAMPLE_TYPE,
    RESPONDER,
    NON_RESPONDER,
    SIGNIFICANCE_LEVEL,
    OUTPUT_DIR,
    SAMPLE_BOXPLOT_PATH,
    SUBJECT_BOXPLOT_PATH,
    RESPONSE_LABELS,
)


# Retrieve population frequencies for melanoma patients receiving
# miraclib, using only PBMC samples with a known response.
def get_response_cohort(connection):
    query = """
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

    parameters = (
        TARGET_CONDITION,
        TARGET_TREATMENT,
        TARGET_SAMPLE_TYPE,
        RESPONDER,
        NON_RESPONDER,
    )

    rows = connection.execute(query, parameters).fetchall()

    return rows


# Count unique subjects and samples in each response group.
# Each sample contributes five population records, so population
# row counts must not be interpreted as sample or subject counts.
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

        groups[response]["subjects"].add(row["subject_id"])
        groups[response]["samples"].add(row["sample_id"])

    print("Melanoma / miraclib / PBMC cohort")
    print(f"Population records: {len(rows)}")

    for response, group in groups.items():
        subject_count = len(group["subjects"])
        sample_count = len(group["samples"])

        print(
            f"Response '{response}': "
            f"{subject_count} subjects, "
            f"{sample_count} samples"
        )


# Average each population's relative frequency across a subject's visits.
# Return one record per subject and population for statistical analysis.
# Exclude undefined percentages from zero-total samples.
def calculate_subject_averages(rows):
    groups = {}
    excluded_records = 0

    for row in rows:
        percentage = row["percentage"]

        if percentage is None:
            excluded_records += 1
            continue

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


# Display the number of subject-population averages and a short preview.
# Round percentages only for display.
def display_subject_averages(subject_averages):
    print(
        "Subject-population averages:",
        len(subject_averages),
    )

    print("\nFirst five subject averages:")

    for record in subject_averages[:5]:
        print(
            f"{record['subject_id']} | "
            f"{record['population']} | "
            f"response={record['response']} | "
            f"mean={record['average_percentage']:.2f}% | "
            f"samples={record['sample_count']}"
        )


# Compare responder and non-responder subject averages for each population.
# Apply Bonferroni correction across all population tests.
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

        test = mannwhitneyu(
            responder_values,
            non_responder_values,
            alternative="two-sided",
            method="asymptotic",
        )

        adjusted_p_value = test.pvalue * number_of_tests

        if adjusted_p_value > 1.0:
            adjusted_p_value = 1.0

        responder_median = median(responder_values)
        non_responder_median = median(non_responder_values)

        result = {
            "population": population,
            "responder_count": len(responder_values),
            "non_responder_count": len(non_responder_values),
            "responder_median": responder_median,
            "non_responder_median": non_responder_median,
            "median_difference": (
                responder_median - non_responder_median
            ),
            "u_statistic": float(test.statistic),
            "p_value": float(test.pvalue),
            "adjusted_p_value": float(adjusted_p_value),
            "significant": bool(
                adjusted_p_value < SIGNIFICANCE_LEVEL
            ),
        }

        results.append(result)

    return results


# Display group medians, their difference, and statistical test results.
# Median differences are expressed in percentage points.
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

        print(
            f"  Median difference: "
            f"{result['median_difference']:.2f} percentage points"
        )

        print(f"  U statistic: {result['u_statistic']:.2f}")
        print(f"  Raw p-value: {result['p_value']:.4g}")

        print(
            f"  Adjusted p-value: "
            f"{result['adjusted_p_value']:.4g}"
        )

        print(f"  Conclusion: {conclusion}")

# Build grouped boxplots comparing response groups for every population.
# Accept either sample percentages or subject-average percentages.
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


# Save interactive sample and subject-average boxplots as HTML files.
# Embed Plotly so the exported charts can open without internet access.
def save_response_boxplots(rows, subject_averages):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    sample_figure = create_response_boxplot(
        rows,
        "percentage",
        "Melanoma / miraclib / PBMC — individual samples, all visits",
    )

    subject_figure = create_response_boxplot(
        subject_averages,
        "average_percentage",
        "Melanoma / miraclib / PBMC — subject averages across visits",
    )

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


# Open the existing database, retrieve the cohort, calculate subject
# averages, and compare response groups. Always close the connection.
def main():
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            "Database not found. Run python load_data.py first."
        )

    connection = sqlite3.connect(DB_PATH)

    try:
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


    finally:
        connection.close()
    


if __name__ == "__main__":
    main()
# Immune Cell Atlas — Teiko Teiknical Project

This project was developed for the Teiko Teiknical assessment.

In the assignment’s scenario, Bob Loblaw, a drug developer at Loblaw Bio, needs help analyzing immune cell populations in a clinical trial. This project provides a Python and SQLite analysis pipeline and an interactive Streamlit dashboard to explore cell frequencies, treatment-response associations, and baseline subsets.

## Dashboard

[Open the interactive dashboard](https://expert-memory-x576469p5x5vh4p5-8501.app.github.dev/)

The dashboard is served through GitHub Codespaces and is available while the hosting Codespace and Streamlit server are running. To reproduce it independently, follow the instructions below.

## Run in GitHub Codespaces

1. Open this repository on GitHub.
2. Select **Code → Codespaces → Create codespace on main**.
3. Run the following commands individually from the repository root:

```bash
make setup
make pipeline
make dashboard
```

4. Open the **Ports** panel and select **Open in Browser** for port **8501**. If the port is not listed, forward port `8501` manually.

| Command | Purpose |
|---|---|
| `make setup` | Install dependencies from `requirements.txt` |
| `make pipeline` | Load and validate the database, run the analyses, and export boxplots |
| `make dashboard` | Start the interactive dashboard on port 8501 |

The pipeline runs sequentially without manual intervention. If a step fails, execution stops.

## Run locally

Python and GNU Make must be available. From the repository root, create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Then run:

```bash
make setup
make pipeline
make dashboard
```

Open http://localhost:8501.

The loader also runs directly without arguments:

```bash
python load_data.py
```

It creates `cell_counts.db` in the repository root.

## Project structure

| File | Purpose |
|---|---|
| `cell-count.csv` | Input dataset |
| `constants.py` | Shared paths, population names, and analysis settings |
| `query.py` | Database schema, views, and reusable SQL queries |
| `load_data.py` | CSV extraction, transformation, database loading, and validation |
| `analyze.py` | Treatment-response statistics, boxplot exports, and baseline analyses |
| `dashboard.py` | Interactive presentation of Parts 2–4 |
| `requirements.txt` | Python dependencies |
| `Makefile` | Setup, pipeline, and dashboard commands |
| `outputs/` | Generated interactive boxplots |

## Database design

The SQLite database contains four related tables:

| Table | Grain | Key and relationships |
|---|---|---|
| `projects` | One row per project | Primary key: `project_id` |
| `subjects` | One row per subject | Primary key: `subject_id`; references `projects` |
| `samples` | One row per sample | Primary key: `sample_id`; references `subjects` |
| `cell_counts` | One row per sample and cell population | Composite primary key: `(sample_id, population)`; references `samples` |

Subject metadata are stored separately from sample metadata to avoid repeating demographic and clinical attributes for each visit.

Cell counts use a long format, making per-population filtering and aggregation straightforward. The current schema validates the five expected population names; supporting additional populations would require updating that constraint and the population configuration.

The `population_frequencies` view calculates sample totals and percentages from the stored counts. Percentages are not stored as a second copy of the measurements.

The loader checks that repeated subject records have consistent metadata. It assumes subject IDs are globally unique across projects.

## Analyses and dashboard sections

### 1. Population overview

For each sample, the total cell count is the sum of:

- B cells
- CD8 T cells
- CD4 T cells
- NK cells
- Monocytes

Each population’s relative frequency is:

```text
percentage = 100 × population count / total sample count
```

The summary table contains the required columns:

```text
sample, total_count, population, count, percentage
```

The dashboard includes cohort filters, distinct sample and subject counts, categorical bar charts, population boxplots and histograms, mean composition charts, an age histogram, and CSV downloads.

Selecting fewer cell populations changes the display without recalculating the denominator. Mean composition charts average sample percentages rather than pooling raw counts.

### 2. Treatment response

The comparison includes only:

- Melanoma patients
- Miraclib treatment
- PBMC samples
- Known response: `yes` or `no`

All available visits are included.

The cohort contains:

| Response | Subjects | Samples |
|---|---:|---:|
| Responders | 331 | 993 |
| Non-responders | 325 | 975 |

Both individual-sample and subject-average boxplots are available.

#### Statistical approach

Each subject contributes one mean relative frequency per cell population, averaged across available visits. This avoids treating repeated visits from the same subject as independent observations.

For each population, a two-sided Mann–Whitney U test compares the distributions of subject averages. Reported median differences are descriptive; the test is not specifically a test of median equality without additional distributional assumptions.

Bonferroni correction accounts for the five population comparisons:

```text
adjusted p-value = min(raw p-value × 5, 1)
```

A population is considered statistically significant when its adjusted p-value is below `0.05`. Bonferroni controls the family-wise error rate and remains valid under dependence between tests, provided the individual tests are valid.

#### Findings

No population showed a statistically significant difference after correction.

CD4 T cells had the smallest raw p-value:

| Measure | Result |
|---|---:|
| Responder median of subject averages | 30.21% |
| Non-responder median of subject averages | 29.82% |
| Raw p-value | 0.01242 |
| Bonferroni-adjusted p-value | 0.06211 |

These group comparisons do not establish predictive performance or a causal treatment effect.

### 3. Baseline subset

This analysis queries melanoma patients receiving miraclib, restricted to PBMC samples at `time_from_treatment_start = 0`.

| Result | Count |
|---|---:|
| Qualifying samples | 656 |
| Unique subjects | 656 |
| Samples from prj1 | 384 |
| Samples from prj2 | 0 |
| Samples from prj3 | 272 |
| Responder subjects | 331 |
| Non-responder subjects | 325 |
| Male subjects | 344 |
| Female subjects | 312 |

prj2 contributes no qualifying samples because it contains only whole-blood samples, while this analysis requires PBMC samples.

Project breakdowns count distinct samples. Response and sex breakdowns count distinct subjects. No response filter is applied to the baseline cohort.

### 4. Baseline B-cell count

The final question uses a separate cohort:

- Melanoma
- Male
- Responder
- Time from treatment start: 0
- All treatments
- All sample types

The mean raw B-cell count is:

```text
4,949,983 B cells / 485 samples = 10,206.15 B cells per sample
```

These 485 samples represent 485 unique subjects.

**Answer: 10206.15**

The dashboard includes the count distribution, treatment/sample-type breakdowns, and contributing records.

## Generated outputs

`make pipeline` creates or refreshes:

| Output | Description |
|---|---|
| `cell_counts.db` | SQLite database and frequency view |
| `outputs/sample_boxplots.html` | Response comparison using individual samples |
| `outputs/subject_boxplots.html` | Response comparison using subject averages |

The HTML plots embed Plotly’s JavaScript and can be opened independently without an internet connection.

The pipeline prints frequency previews, statistical results, baseline summaries, and the final B-cell average. Full tables and CSV downloads are available through the dashboard.

## Validation

Validation performed during development included:

- Python syntax checks
- Expected database row counts
- SQLite integrity and foreign-key checks
- Five population records per sample
- Percentages summing to approximately 100% for nonzero samples
- Repeated loader execution without duplicate records
- Agreement of cohort counts and the final B-cell mean with the source CSV
- Local dashboard interaction checks
- Execution of all three Makefile targets in GitHub Codespaces

Expected database sizes:

| Table | Rows |
|---|---:|
| `projects` | 3 |
| `subjects` | 3,500 |
| `samples` | 10,500 |
| `cell_counts` | 52,500 |

Reloading replaces existing table contents with the supplied CSV data.

## Interpretation and limitations

- Cell frequencies are compositional: the five percentages sum to 100%, so changes in one population affect the relative representation of others.
- Averaging across visits addresses repeated observations but does not model treatment trajectories or visit-specific effects.
- The response comparison pools eligible projects and does not adjust for age, sex, project, or other potential confounders.
- The analysis describes response associations using all visits. Predicting response prospectively would require a defined prediction time and evaluation on held-out subjects.
- A non-significant result does not demonstrate equivalence between response groups.
- Zero-total samples would have undefined percentages and are excluded from the statistical comparison. None occur in the supplied dataset.
- Population overview filters affect that section only. The response, baseline, and final B-cell sections retain their assignment-defined cohorts.
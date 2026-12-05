from pathlib import Path


# Project paths
ROOT = Path(__file__).resolve().parent

CSV_PATH = ROOT / "cell-count.csv"
DB_PATH = ROOT / "cell_counts.db"

OUTPUT_DIR = ROOT / "outputs"
SAMPLE_BOXPLOT_PATH = OUTPUT_DIR / "sample_boxplots.html"
SUBJECT_BOXPLOT_PATH = OUTPUT_DIR / "subject_boxplots.html"


# Immune cell populations
POPULATIONS = (
    "b_cell",
    "cd8_t_cell",
    "cd4_t_cell",
    "nk_cell",
    "monocyte",
)


# Analysis cohort
TARGET_CONDITION = "melanoma"
TARGET_TREATMENT = "miraclib"
TARGET_SAMPLE_TYPE = "PBMC"

BASELINE_TIME = 0

RESPONDER = "yes"
NON_RESPONDER = "no"

MALE_SEX = "M"
FEMALE_SEX = "F"
B_CELL_POPULATION = "b_cell"


RESPONSE_LABELS = {
    RESPONDER: "Responders",
    NON_RESPONDER: "Non-responders",
}


# Validation and statistical settings
PERCENTAGE_TOTAL = 100.0
PERCENTAGE_TOLERANCE = 0.000001
SIGNIFICANCE_LEVEL = 0.05


# Console previews
SUMMARY_PREVIEW_LIMIT = 10
ANALYSIS_PREVIEW_LIMIT = 5
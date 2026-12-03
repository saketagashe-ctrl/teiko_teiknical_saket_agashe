from pathlib import Path


ROOT = Path(__file__).resolve().parent

CSV_PATH = ROOT / "cell-count.csv"
DB_PATH = ROOT / "cell_counts.db"

OUTPUT_DIR = ROOT / "outputs"

SAMPLE_BOXPLOT_PATH = OUTPUT_DIR / "sample_boxplots.html"
SUBJECT_BOXPLOT_PATH = OUTPUT_DIR / "subject_boxplots.html"

POPULATIONS = (
    "b_cell",
    "cd8_t_cell",
    "cd4_t_cell",
    "nk_cell",
    "monocyte",
)

PERCENTAGE_TOTAL = 100.0
PERCENTAGE_TOLERANCE = 0.000001

TARGET_CONDITION = "melanoma"
TARGET_TREATMENT = "miraclib"
TARGET_SAMPLE_TYPE = "PBMC"

RESPONDER = "yes"
NON_RESPONDER = "no"

RESPONSE_LABELS = {
    RESPONDER: "Responders",
    NON_RESPONDER: "Non-responders",
}

SIGNIFICANCE_LEVEL = 0.05
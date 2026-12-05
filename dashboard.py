import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st
import analyze

import query
from constants import DB_PATH, POPULATIONS


SUMMARY_COLUMNS = [
    "sample",
    "total_count",
    "population",
    "count",
    "percentage",
]

GROUP_LABELS = {
    "Project": "project_id",
    "Condition": "condition",
    "Age bucket": "age_bucket",
    "Sex": "sex",
    "Treatment": "treatment",
    "Response": "response",
    "Sample type": "sample_type",
    "Visit day": "time_from_treatment_start",
}

POPULATION_LABELS = {
    "b_cell": "B cells",
    "cd8_t_cell": "CD8 T cells",
    "cd4_t_cell": "CD4 T cells",
    "nk_cell": "NK cells",
    "monocyte": "Monocytes",
}

COLORS = {
    "sage": "#87977B",
    "clay": "#B7836B",
    "ochre": "#BAA16A",
    "blue": "#81969E",
    "taupe": "#A4978A",
    "ink": "#302E29",
    "muted": "#77746D",
    "rule": "#DEDAD1",
    "grid": "#E8E4DC",
}

POPULATION_COLORS = dict(
    zip(
        POPULATION_LABELS.values(),
        [
            COLORS["sage"],
            COLORS["clay"],
            COLORS["ochre"],
            COLORS["blue"],
            COLORS["taupe"],
        ],
    )
)

SERIF_FONT = "Georgia, 'Times New Roman', serif"
CHART_FONT = "Arial, Helvetica, sans-serif"

CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
}


# Summary: Apply the dashboard's typography and visual styling.
# Inputs: None.
# Outputs: None; adds CSS to the page.
def apply_page_style():
    st.markdown(
        """
        <style>
            :root {
                color-scheme: light;
            }

            .stApp,
            [data-testid="stAppViewContainer"] {
                background-color: #FCFBF8;
                color: #34332F;
            }

            [data-testid="stHeader"] {
                background-color: #FCFBF8;
            }

            .block-container {
                max-width: 1500px;
                padding-top: 2.5rem;
                padding-bottom: 3rem;
            }

            h1, h2, h3, h4 {
                font-family: Georgia, "Times New Roman", serif !important;
                color: #34332F !important;
                font-weight: 400 !important;
                letter-spacing: -0.025em;
            }

            h1 {
                font-size: 3rem !important;
                line-height: 1.15 !important;
            }

            h2 {
                font-size: 1.8rem !important;
            }

            h3 {
                font-size: 1.45rem !important;
            }

            p,
            label,
            [data-testid="stCaptionContainer"] {
                color: #55534D;
            }

            [data-testid="stCaptionContainer"] {
                font-size: 0.85rem;
                line-height: 1.5;
            }

            .atlas-header {
                padding: 0.4rem 0 1.3rem 0;
                margin-bottom: 1rem;
                border-bottom: 1px solid #D2CDC2;
            }

            .atlas-eyebrow {
                font-family: Arial, Helvetica, sans-serif;
                color: #77746D;
                font-size: 0.72rem;
                letter-spacing: 0.12em;
                text-transform: uppercase;
                margin-bottom: 0.55rem;
            }

            .atlas-title {
                font-family: Georgia, "Times New Roman", serif;
                font-size: 3.1rem;
                line-height: 1.12;
                letter-spacing: -0.035em;
                color: #34332F;
                margin: 0;
            }

            .atlas-subtitle {
                font-family: Georgia, "Times New Roman", serif;
                color: #77746D;
                font-size: 1.15rem;
                margin-top: 0.45rem;
            }

            .section-navigation {
                font-family: Georgia, "Times New Roman", serif;
                font-size: 1.1rem;
                color: #34332F;
                border-bottom: 1px solid #DEDAD1;
                padding-bottom: 0.65rem;
                margin-bottom: 1rem;
            }

            .section-navigation span {
                display: inline-block;
                border-bottom: 3px solid #87977B;
                padding-bottom: 0.35rem;
            }

            [data-testid="stMetricLabel"] p {
                color: #666259 !important;
                font-size: 0.85rem !important;
            }

            [data-testid="stMetricValue"] {
                font-family: Georgia, "Times New Roman", serif;
                font-size: 2.4rem;
                color: #34332F;
                font-weight: 400;
            }

            [data-testid="stMetric"] {
                padding: 0.65rem 0 0.8rem 0;
            }

            [data-testid="stVerticalBlockBorderWrapper"] > div {
                border-color: #DEDAD1 !important;
                border-radius: 0 !important;
                box-shadow: none !important;
            }

            [data-testid="stExpander"] {
                border-color: #DEDAD1 !important;
                border-radius: 0 !important;
                background-color: #FFFFFF;
            }

            div[data-baseweb="select"] > div {
                background-color: #FFFFFF !important;
                color: #34332F !important;
                border-color: #D7D2C8 !important;
                border-radius: 2px !important;
                box-shadow: none !important;
            }

            div[data-baseweb="tag"] {
                background-color: #EBEEE7 !important;
                color: #3F4A39 !important;
                border-radius: 2px !important;
            }

            div[data-baseweb="input"],
            div[data-baseweb="input"] input {
                background-color: #FFFFFF !important;
                color: #34332F !important;
                border-radius: 2px !important;
            }

            .stButton > button,
            .stDownloadButton > button {
                background-color: #FFFFFF;
                color: #4C5145;
                border: 1px solid #C9C5BA;
                border-radius: 2px;
                box-shadow: none;
                font-weight: 400;
            }

            .stButton > button:hover,
            .stDownloadButton > button:hover {
                background-color: #F0F2EC;
                color: #34332F;
                border-color: #87977B;
            }

            [data-testid="stDataFrame"] {
                border: 1px solid #E5E1D8;
            }

            .atlas-footer {
                display: flex;
                justify-content: space-between;
                gap: 1rem;
                border-top: 1px solid #D2CDC2;
                margin-top: 1.5rem;
                padding-top: 0.8rem;
                font-family: Arial, Helvetica, sans-serif;
                color: #77746D;
                font-size: 0.75rem;
            }

            @media (max-width: 700px) {
                .atlas-title {
                    font-size: 2.3rem;
                }

                .block-container {
                    padding-top: 1.5rem;
                }
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


# Summary: Apply consistent, readable styling to Plotly figures.
# Inputs: A Plotly Figure and its desired height.
# Outputs: The styled Figure.
def style_figure(figure, height=430):
    text_color = COLORS["ink"]

    figure.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font={
            "family": CHART_FONT,
            "size": 15,
            "color": text_color,
        },
        title_font={
            "family": SERIF_FONT,
            "size": 22,
            "color": text_color,
        },
        margin={
            "l": 25,
            "r": 25,
            "t": 45,
            "b": 35,
        },
        legend_title_text="",
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "font": {
                "size": 14,
                "color": text_color,
            },
        },
        hoverlabel={
            "bgcolor": "#FFFFFF",
            "font_family": CHART_FONT,
            "font_size": 15,
            "font_color": text_color,
        },
    )

    figure.update_xaxes(
        tickfont={
            "family": CHART_FONT,
            "size": 15,
            "color": text_color,
        },
        title_font={
            "family": CHART_FONT,
            "size": 16,
            "color": text_color,
        },
        title_standoff=18,
        showgrid=False,
        zeroline=False,
        showline=True,
        linecolor="#A9A397",
        linewidth=1,
        ticks="outside",
        tickcolor="#A9A397",
        ticklen=5,
        automargin=True,
    )

    figure.update_yaxes(
        tickfont={
            "family": CHART_FONT,
            "size": 15,
            "color": text_color,
        },
        title_font={
            "family": CHART_FONT,
            "size": 16,
            "color": text_color,
        },
        title_standoff=18,
        showgrid=True,
        gridcolor=COLORS["grid"],
        gridwidth=1,
        zeroline=False,
        showline=False,
        automargin=True,
    )

    figure.update_annotations(
        font={
            "family": CHART_FONT,
            "size": 16,
            "color": text_color,
        }
    )

    return figure


# Summary: Display a figure without Streamlit overriding its theme.
# Inputs: A Plotly Figure.
# Outputs: None.
def display_chart(figure):
    st.plotly_chart(
        figure,
        use_container_width=True,
        theme=None,
        config=CHART_CONFIG,
    )


# Summary: Read frequencies and metadata from SQLite.
# Inputs: Database path and modification timestamp for cache invalidation.
# Outputs: A DataFrame containing frequencies and cohort metadata.
@st.cache_data(show_spinner=False)
def get_population_frequencies(database_path, database_modified):
    connection = sqlite3.connect(database_path)

    try:
        data = pd.read_sql_query(
            query.SELECT_POPULATION_OVERVIEW,
            connection,
        )
    finally:
        connection.close()

    data["response"] = data["response"].fillna("Unknown")

    lower_age = (data["age"] // 10) * 10

    data["age_bucket"] = (
        lower_age.astype(str)
        + "–"
        + (lower_age + 9).astype(str)
    )

    return data


# Summary: Reset overview controls to their defaults.
# Inputs: None; accesses Streamlit session state.
# Outputs: None.
def reset_overview_filters():
    for key in list(st.session_state):
        if key.startswith("overview_"):
            del st.session_state[key]


# Summary: Render one categorical filter.
# Inputs: Complete dataset, display label, and column name.
# Outputs: Selected category values.
def categorical_filter(data, label, column):
    options = sorted(data[column].unique().tolist())

    return st.multiselect(
        label,
        options=options,
        default=options,
        key=f"overview_{column}",
    )


# Summary: Display cohort filters and population selection.
# Inputs: Complete population-frequency DataFrame.
# Outputs: Selected cohort and selected cell populations.
def select_cohort(data):
    selections = {}

    with st.container(border=True):
        filter_columns = st.columns(
            [1, 1, 1, 1, 1, 0.55]
        )

        primary_filters = [
            ("Project", "project_id"),
            ("Condition", "condition"),
            ("Treatment", "treatment"),
            ("Sample type", "sample_type"),
            ("Visit day", "time_from_treatment_start"),
        ]

        for container, (label, column) in zip(
            filter_columns[:5],
            primary_filters,
        ):
            with container:
                selections[column] = categorical_filter(
                    data,
                    label,
                    column,
                )

        with filter_columns[5]:
            st.caption("Selections")

            st.button(
                "Reset",
                on_click=reset_overview_filters,
                use_container_width=True,
            )

    with st.expander("More filters"):
        first_row = st.columns(3)

        additional_filters = [
            ("Sex", "sex"),
            ("Response", "response"),
            ("Age bucket", "age_bucket"),
        ]

        for container, (label, column) in zip(
            first_row,
            additional_filters,
        ):
            with container:
                selections[column] = categorical_filter(
                    data,
                    label,
                    column,
                )

        second_row = st.columns(3)

        youngest = int(data["age"].min())
        oldest = int(data["age"].max())
        age_range = (youngest, oldest)

        with second_row[0]:
            if youngest < oldest:
                age_range = st.slider(
                    "Age range (years)",
                    min_value=youngest,
                    max_value=oldest,
                    value=(youngest, oldest),
                    key="overview_age_range",
                )
            else:
                st.caption(f"Age: {youngest} years")

        with second_row[1]:
            subject_search = st.text_input(
                "Search subject ID",
                placeholder="Enter part of an ID",
                key="overview_subject_search",
            )

        with second_row[2]:
            sample_search = st.text_input(
                "Search sample ID",
                placeholder="Enter part of an ID",
                key="overview_sample_search",
            )

        selected_populations = st.multiselect(
            "Cell populations",
            options=list(POPULATIONS),
            default=list(POPULATIONS),
            format_func=lambda value: POPULATION_LABELS[value],
            key="overview_populations",
        )

        st.caption(
            "Clearing a selector selects no records. "
            "Age range and age bucket filters apply together. "
            "Cell population selection changes the frequency "
            "charts and table, while retaining the full denominator."
        )

    cohort = data

    for column, values in selections.items():
        cohort = cohort.loc[
            cohort[column].isin(values)
        ]

    cohort = cohort.loc[
        cohort["age"].between(*age_range)
    ]

    searches = [
        ("subject_id", subject_search),
        ("sample", sample_search),
    ]

    for column, search in searches:
        if search.strip():
            cohort = cohort.loc[
                cohort[column].str.contains(
                    search.strip(),
                    case=False,
                    regex=False,
                    na=False,
                )
            ]

    return cohort, selected_populations


# Summary: Show cohort counts without counting population rows repeatedly.
# Inputs: Selected cohort and displayed population records.
# Outputs: None.
def display_cohort_counts(cohort, displayed):
    columns = st.columns(4)

    metrics = [
        ("Samples", cohort["sample"].nunique()),
        ("Subjects", cohort["subject_id"].nunique()),
        ("Projects", cohort["project_id"].nunique()),
        ("Population records shown", len(displayed)),
    ]

    for column, (label, value) in zip(columns, metrics):
        column.metric(label, f"{value:,}")


# Summary: Build a categorical count chart.
# Inputs: One row per sample, grouping label, and counting unit.
# Outputs: A styled Plotly Figure.
def create_count_chart(samples, group_label, unit):
    group = GROUP_LABELS[group_label]

    identifier = (
        "sample"
        if unit == "Samples"
        else "subject_id"
    )

    counts = (
        samples.groupby(group, observed=True)[identifier]
        .nunique()
        .reset_index(name="Count")
        .sort_values(group)
    )

    counts[group] = counts[group].astype(str)

    figure = px.bar(
        counts,
        x="Count",
        y=group,
        orientation="h",
        text="Count",
        labels={
            group: group_label,
            "Count": f"Number of {unit.lower()}",
        },
    )

    colors = [
        COLORS["sage"],
        COLORS["clay"],
        COLORS["taupe"],
        COLORS["ochre"],
        COLORS["blue"],
    ]

    figure.update_traces(
        marker_color=[
            colors[index % len(colors)]
            for index in range(len(counts))
        ],
        marker_line_width=0,
        texttemplate="%{x:,}",
        textposition="outside",
        textfont={
            "size": 15,
            "color": COLORS["ink"],
        },
        cliponaxis=False,
        hovertemplate="%{y}: %{x:,}<extra></extra>",
    )

    figure = style_figure(figure)

    figure.update_layout(
        showlegend=False,
        margin={
            "l": 10,
            "r": 65,
            "t": 20,
            "b": 35,
        },
    )

    figure.update_yaxes(
        title_text=None,
        type="category",
        autorange="reversed",
        showgrid=False,
    )

    figure.update_xaxes(
        rangemode="tozero",
        showgrid=True,
        gridcolor=COLORS["grid"],
    )

    return figure


# Summary: Build population boxplots, histograms, or composition bars.
# Inputs: Displayed records, chart type, and composition grouping.
# Outputs: A styled Plotly Figure.
def create_frequency_chart(
    displayed,
    chart_type,
    composition_group,
):
    chart_data = displayed.assign(
        cell_type=displayed["population"].map(
            POPULATION_LABELS
        )
    )

    common = {
        "color": "cell_type",
        "color_discrete_map": POPULATION_COLORS,
        "category_orders": {
            "cell_type": list(POPULATION_LABELS.values()),
        },
        "labels": {
            "cell_type": "Cell population",
            "percentage": "Relative frequency (%)",
        },
    }

    if chart_type == "Boxplots":
        figure = px.box(
            chart_data,
            x="cell_type",
            y="percentage",
            points="outliers",
            **common,
        )

        figure.update_traces(
            line_width=1.3,
            marker={
                "size": 3,
                "opacity": 0.45,
            },
            whiskerwidth=0.5,
        )

        figure = style_figure(figure)

        figure.update_layout(showlegend=False)

        figure.update_xaxes(title_text=None)

        figure.update_yaxes(
            rangemode="tozero",
        )

    elif chart_type == "Histograms":
        # Drop undefined values before building the facet layout.
        histogram_data = chart_data.dropna(
            subset=["percentage"]
        )

        if histogram_data.empty:
            figure = px.histogram(
                x=[],
                labels={"x": "Relative frequency (%)"},
            )

            figure = style_figure(figure)

            figure.add_annotation(
                text="No defined percentages in this selection.",
                x=0.5,
                y=0.5,
                xref="paper",
                yref="paper",
                showarrow=False,
            )

            return figure

        # Limit category ordering to the selected populations.
        present_populations = [
            label
            for label in POPULATION_LABELS.values()
            if label in histogram_data["cell_type"].unique()
        ]

        population_count = len(present_populations)
        column_count = min(2, population_count)
        row_count = (
            population_count + column_count - 1
        ) // column_count

        histogram_options = {
            **common,
            "category_orders": {
                "cell_type": present_populations,
            },
        }

        figure = px.histogram(
            histogram_data,
            x="percentage",
            facet_col="cell_type",
            facet_col_wrap=column_count,
            facet_row_spacing=0.14,
            facet_col_spacing=0.10,
            nbins=25,
            **histogram_options,
        )

        figure.update_traces(
            marker_line_width=0,
            opacity=0.9,
        )

        figure = style_figure(
            figure,
            height=max(350, row_count * 320),
        )

        figure.update_layout(
            showlegend=False,
            margin={
                "l": 65,
                "r": 25,
                "t": 55,
                "b": 65,
            },
        )

        figure.for_each_annotation(
            lambda annotation: annotation.update(
                text=annotation.text.split("=")[-1],
                font={
                    "family": SERIF_FONT,
                    "size": 18,
                    "color": COLORS["ink"],
                },
            )
        )

        # Override Plotly's default hiding of repeated facet labels.
        # Shared axis ranges are retained for comparison.
        figure.update_xaxes(
            showticklabels=True,
            tickmode="linear",
            tick0=0,
            dtick=10,
            tickformat=".0f",
            ticks="outside",
            ticklen=5,
            tickcolor="#8C867B",
            tickfont={
                "size": 14,
                "color": COLORS["ink"],
            },
            title_text="Relative frequency (%)",
            title_font={
                "size": 14,
                "color": COLORS["ink"],
            },
            title_standoff=10,
            automargin=True,
        )

        figure.update_yaxes(
            showticklabels=True,
            ticks="outside",
            ticklen=4,
            tickcolor="#8C867B",
            tickfont={
                "size": 14,
                "color": COLORS["ink"],
            },
            title_text="Samples",
            title_font={
                "size": 14,
                "color": COLORS["ink"],
            },
            title_standoff=10,
            automargin=True,
        )

    else:
        group = GROUP_LABELS[composition_group]

        means = (
            chart_data.groupby(
                [group, "cell_type"],
                observed=True,
            )["percentage"]
            .mean()
            .reset_index()
        )

        means[group] = means[group].astype(str)

        figure = px.bar(
            means,
            x=group,
            y="percentage",
            barmode="stack",
            **common,
        )

        figure.update_traces(marker_line_width=0)

        figure = style_figure(figure)

        figure.update_xaxes(
            title_text=composition_group,
            type="category",
        )

        figure.update_yaxes(
            title_text="Mean relative frequency (%)",
            rangemode="tozero",
        )

    return figure


# Summary: Display an age histogram with one observation per subject.
# Inputs: One row per selected sample.
# Outputs: None.
def display_age_distribution(samples):
    with st.expander("Age distribution"):
        subjects = samples.drop_duplicates("subject_id")

        figure = px.histogram(
            subjects,
            x="age",
            nbins=15,
            labels={"age": "Age (years)"},
            color_discrete_sequence=[COLORS["sage"]],
        )

        figure.update_traces(
            marker_line_width=0,
        )

        figure = style_figure(
            figure,
            height=320,
        )

        figure.update_xaxes(
            showticklabels=True,
            tickmode="linear",
            tick0=0,
            dtick=5,
            tickformat=".0f",
            title_text="Age (years)",
        )

        figure.update_yaxes(
            title_text="Unique subjects",
            showticklabels=True,
        )

        display_chart(figure)

        st.caption(
            "Each selected subject contributes once, "
            "regardless of the number of samples."
        )


# Summary: Display the required Part 2 table and download control.
# Inputs: Selected population records and sample metadata.
# Outputs: None.
def display_frequency_table(displayed, samples):
    summary = displayed[SUMMARY_COLUMNS]

    with st.container(border=True):
        heading, download = st.columns([4, 1])

        with heading:
            st.subheader("Sample population frequencies")

        with download:
            st.download_button(
                "Download CSV",
                data=summary.to_csv(index=False).encode("utf-8"),
                file_name="population_frequencies.csv",
                mime="text/csv",
                use_container_width=True,
            )

        st.caption(
            "One row per sample and cell population. "
            "Percentages use all five populations in each sample; "
            "display filters do not change the denominator."
        )

        st.dataframe(
            summary,
            hide_index=True,
            use_container_width=True,
            height=300,
            column_config={
                "total_count": st.column_config.NumberColumn(
                    "total_count",
                    format="%d",
                ),
                "count": st.column_config.NumberColumn(
                    "count",
                    format="%d",
                ),
                "percentage": st.column_config.NumberColumn(
                    "percentage",
                    format="%.2f",
                ),
            },
        )

    with st.expander("Selected sample metadata"):
        metadata_columns = [
            "sample",
            "subject_id",
            "project_id",
            "condition",
            "age",
            "sex",
            "treatment",
            "response",
            "sample_type",
            "time_from_treatment_start",
        ]

        st.dataframe(
            samples[metadata_columns],
            hide_index=True,
            use_container_width=True,
        )


# Summary: Render the population overview.
# Inputs: Complete population-frequency DataFrame.
# Outputs: None.
def display_population_overview(data):
    cohort, selected_populations = select_cohort(data)

    displayed = cohort.loc[
        cohort["population"].isin(selected_populations)
    ]

    display_cohort_counts(cohort, displayed)

    st.divider()

    if cohort.empty:
        st.info(
            "No samples match these filters. "
            "Adjust the selections or select Reset."
        )
        return

    samples = cohort.drop_duplicates("sample")

    left, right = st.columns(
        [1, 2],
        gap="medium",
    )

    with left:
        with st.container(border=True):
            st.subheader("The selected cohort")

            sample_count = samples["sample"].nunique()
            subject_count = samples["subject_id"].nunique()
            project_count = samples["project_id"].nunique()

            visit_count = samples[
                "time_from_treatment_start"
            ].nunique()

            st.write(
                f"The current selection contains "
                f"**{sample_count:,} samples** from "
                f"**{subject_count:,} subjects**, spanning "
                f"**{project_count:,} projects** and "
                f"**{visit_count:,} visit days**."
            )

            group_label = st.selectbox(
                "Group by",
                options=list(GROUP_LABELS),
                index=list(GROUP_LABELS).index("Condition"),
                key="overview_count_group",
            )

            unit = st.radio(
                "Count",
                options=["Samples", "Subjects"],
                horizontal=True,
                key="overview_count_unit",
            )

            st.markdown(
                f"**{unit} by {group_label.lower()}**"
            )

            figure = create_count_chart(
                samples,
                group_label,
                unit,
            )

            display_chart(figure)

            st.caption(
                "IDs are counted once within each group. "
                "A subject can appear in several visit groups."
            )

    with right:
        with st.container(border=True):
            st.subheader("Cell population frequencies")

            st.caption(
                "Relative abundance across selected samples."
            )

            chart_type = st.radio(
                "View",
                options=[
                    "Boxplots",
                    "Histograms",
                    "Mean composition",
                ],
                horizontal=True,
                key="overview_frequency_chart",
            )

            composition_group = "Condition"

            if chart_type == "Mean composition":
                composition_group = st.selectbox(
                    "Compare composition by",
                    options=list(GROUP_LABELS),
                    index=list(GROUP_LABELS).index("Condition"),
                    key="overview_composition_group",
                )

            if displayed.empty:
                st.info(
                    "Select at least one cell population "
                    "under More filters."
                )

            else:
                figure = create_frequency_chart(
                    displayed,
                    chart_type,
                    composition_group,
                )

                display_chart(figure)

                if chart_type == "Mean composition":
                    st.caption(
                        "Bars show the mean of sample percentages. "
                        "Each sample has equal weight; subjects with "
                        "more samples contribute more observations. "
                        "Selecting fewer populations does not "
                        "rescale the bars to 100%."
                    )

                else:
                    st.caption(
                        "Each observation represents one sample. "
                        "Repeated visits from the same subject "
                        "are included."
                    )

                undefined = int(
                    displayed["percentage"].isna().sum()
                )

                if undefined:
                    st.caption(
                        f"{undefined:,} population records have "
                        "undefined percentages and are excluded "
                        "from the chart."
                    )

    display_age_distribution(samples)
    display_frequency_table(displayed, samples)


# Summary: Retrieve and analyze the required treatment-response cohort.
# Inputs: Database path and modification timestamp for cache invalidation.
# Outputs: Sample frequencies, subject averages, and statistical results.
@st.cache_data(show_spinner=False)
def get_treatment_response_data(database_path, database_modified):
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row

    try:
        rows = analyze.get_response_cohort(connection)
    finally:
        connection.close()

    if not rows:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()

    subject_averages = analyze.calculate_subject_averages(rows)

    if not subject_averages:
        return (
            pd.DataFrame([dict(row) for row in rows]),
            pd.DataFrame(),
            pd.DataFrame(),
        )

    results = analyze.compare_response_groups(subject_averages)

    return (
        pd.DataFrame([dict(row) for row in rows]),
        pd.DataFrame(subject_averages),
        pd.DataFrame(results),
    )


# Summary: Build responder versus non-responder population boxplots.
# Inputs: Sample or subject records, value column, and y-axis label.
# Outputs: A styled Plotly Figure.
def create_treatment_response_boxplot(
    records,
    value_column,
    value_label,
):
    chart_data = records.copy()

    chart_data["cell_type"] = chart_data["population"].map(
        POPULATION_LABELS
    )

    chart_data["response_group"] = chart_data["response"].map(
        {
            "yes": "Responders",
            "no": "Non-responders",
        }
    )

    figure = px.box(
        chart_data,
        x="cell_type",
        y=value_column,
        color="response_group",
        points="outliers",
        color_discrete_map={
            "Responders": COLORS["sage"],
            "Non-responders": COLORS["clay"],
        },
        category_orders={
            "cell_type": list(POPULATION_LABELS.values()),
            "response_group": [
                "Responders",
                "Non-responders",
            ],
        },
        labels={
            "cell_type": "Cell population",
            value_column: value_label,
            "response_group": "Response",
        },
    )

    figure.update_traces(
        line_width=1.3,
        marker={
            "size": 3,
            "opacity": 0.4,
        },
        whiskerwidth=0.5,
    )

    figure = style_figure(
        figure,
        height=470,
    )

    figure.update_layout(boxmode="group")
    figure.update_xaxes(title_text=None)
    figure.update_yaxes(rangemode="tozero")

    return figure


# Summary: Plot the descriptive difference in group medians.
# Inputs: Statistical results based on subject averages.
# Outputs: A styled Plotly Figure.
def create_response_difference_chart(results):
    chart_data = results.copy()

    chart_data["cell_type"] = chart_data["population"].map(
        POPULATION_LABELS
    )

    figure = px.scatter(
        chart_data,
        x="median_difference",
        y="cell_type",
        labels={
            "median_difference": (
                "Median difference "
                "(responders − non-responders, percentage points)"
            ),
            "cell_type": "Cell population",
        },
        category_orders={
            "cell_type": list(POPULATION_LABELS.values()),
        },
    )

    figure.update_traces(
        marker={
            "size": 12,
            "color": COLORS["sage"],
            "line": {
                "width": 1,
                "color": "#526147",
            },
        },
        hovertemplate=(
            "%{y}<br>"
            "Median difference: %{x:.3f} percentage points"
            "<extra></extra>"
        ),
    )

    figure = style_figure(
        figure,
        height=360,
    )

    figure.add_vline(
        x=0,
        line_width=1,
        line_dash="dash",
        line_color="#8C867B",
    )

    # Use a symmetric scale so direction and magnitude are clear.
    largest_difference = chart_data[
        "median_difference"
    ].abs().max()

    axis_limit = max(
        float(largest_difference) * 1.35,
        0.1,
    )

    figure.update_xaxes(
        range=[-axis_limit, axis_limit],
        showgrid=True,
        gridcolor=COLORS["grid"],
    )

    figure.update_yaxes(
        title_text=None,
        autorange="reversed",
        showgrid=False,
    )

    return figure


# Summary: Render the treatment-response analysis.
# Inputs: Sample records, subject averages, and statistical results.
# Outputs: None.
def display_treatment_response(
    sample_data,
    subject_data,
    results,
):

    st.write(
        "Compare immune cell relative frequencies between "
        "patients who responded to miraclib and those who did not."
    )

    st.caption(
        "Analysis cohort: melanoma · miraclib · PBMC · all visits. "
        "Response is recorded as yes or no. "
        "Population overview filters do not change this analysis."
    )

    if sample_data.empty:
        st.info(
            "No samples match the treatment-response cohort."
        )
        return

    if subject_data.empty or results.empty:
        st.info(
            "No defined population percentages are available "
            "for the statistical comparison."
        )
        return

    responders = sample_data.loc[
        sample_data["response"].eq("yes")
    ]

    non_responders = sample_data.loc[
        sample_data["response"].eq("no")
    ]

    cards = st.columns(4)

    cards[0].metric(
        "Responder subjects",
        f"{responders['subject_id'].nunique():,}",
    )

    cards[1].metric(
        "Non-responder subjects",
        f"{non_responders['subject_id'].nunique():,}",
    )

    cards[2].metric(
        "Responder samples",
        f"{responders['sample_id'].nunique():,}",
    )

    cards[3].metric(
        "Non-responder samples",
        f"{non_responders['sample_id'].nunique():,}",
    )

    st.divider()

    with st.container(border=True):
        st.subheader("Population distributions")

        observation_unit = st.radio(
            "Display observations as",
            options=[
                "Individual samples",
                "Subject averages",
            ],
            horizontal=True,
            key="response_observation_unit",
        )

        if observation_unit == "Individual samples":
            figure = create_treatment_response_boxplot(
                sample_data,
                "percentage",
                "Relative frequency (%)",
            )

            caption = (
                "Each observation is one sample. "
                "Repeated visits from the same subject are included. "
                "Statistical tests below use one average per subject."
            )

        else:
            figure = create_treatment_response_boxplot(
                subject_data,
                "average_percentage",
                "Subject mean relative frequency (%)",
            )

            caption = (
                "Each observation is one subject's mean population "
                "percentage across their available visits. "
                "This is the analysis unit used in the tests below."
            )

        display_chart(figure)
        st.caption(caption)

    left, right = st.columns(
        [1, 1.6],
        gap="medium",
    )

    with left:
        with st.container(border=True):
            st.subheader("Statistical findings")

            significant = results.loc[
                results["significant"]
            ]

            st.metric(
                "Significant populations",
                f"{len(significant)} / {len(results)}",
            )

            if significant.empty:
                st.write(
                    "No cell population shows a statistically "
                    "significant difference after Bonferroni "
                    "correction at the 0.05 threshold."
                )

            else:
                names = [
                    POPULATION_LABELS[population]
                    for population in significant["population"]
                ]

                st.write(
                    "Populations with statistically significant "
                    "differences after correction: "
                    + ", ".join(names)
                    + "."
                )

            st.caption(
                "A non-significant result does not establish "
                "that the groups are equivalent. "
                "A significant group difference alone does not "
                "establish useful predictive performance."
            )

    with right:
        with st.container(border=True):
            st.subheader("Direction and size of differences")

            figure = create_response_difference_chart(
                results
            )

            display_chart(figure)

            st.caption(
                "Positive values indicate a higher median among "
                "responders. Medians are calculated from subject "
                "averages. These points describe differences in "
                "medians; the Mann–Whitney test compares the "
                "group distributions."
            )

    with st.container(border=True):
        heading, download = st.columns([4, 1])

        with heading:
            st.subheader("Statistical results")

        table = results.copy()

        table["population"] = table["population"].map(
            POPULATION_LABELS
        )

        table["conclusion"] = table["significant"].map(
            {
                True: "Significant",
                False: "Not significant",
            }
        )

        table = table[
            [
                "population",
                "responder_count",
                "non_responder_count",
                "responder_median",
                "non_responder_median",
                "median_difference",
                "u_statistic",
                "p_value",
                "adjusted_p_value",
                "conclusion",
            ]
        ]

        with download:
            st.download_button(
                "Download CSV",
                data=table.to_csv(index=False).encode("utf-8"),
                file_name="treatment_response_statistics.csv",
                mime="text/csv",
                use_container_width=True,
                key="response_statistics_download",
            )

        st.caption(
            "Two-sided Mann–Whitney U tests on subject-average "
            "percentages. Bonferroni correction across five "
            "populations; significant when adjusted p < 0.05."
        )

        st.dataframe(
            table,
            hide_index=True,
            use_container_width=True,
            column_config={
                "population": "Population",
                "responder_count": "Responders (subjects)",
                "non_responder_count": (
                    "Non-responders (subjects)"
                ),
                "responder_median": (
                    st.column_config.NumberColumn(
                        "Responder median (%)",
                        format="%.3f",
                    )
                ),
                "non_responder_median": (
                    st.column_config.NumberColumn(
                        "Non-responder median (%)",
                        format="%.3f",
                    )
                ),
                "median_difference": (
                    st.column_config.NumberColumn(
                        "Median difference (pp)",
                        format="%.3f",
                    )
                ),
                "u_statistic": st.column_config.NumberColumn(
                    "U statistic",
                    format="%.1f",
                ),
                "p_value": st.column_config.NumberColumn(
                    "Raw p-value",
                    format="%.4g",
                ),
                "adjusted_p_value": (
                    st.column_config.NumberColumn(
                        "Adjusted p-value",
                        format="%.4g",
                    )
                ),
                "conclusion": "Conclusion",
            },
        )

    with st.expander("Methods and interpretation"):
        st.markdown(
            """
            **Cohort.** Melanoma patients receiving miraclib,
            restricted to PBMC samples with response recorded
            as yes or no. All available visits are included.

            **Repeated visits.** Each subject contributes one
            average percentage per cell population. This avoids
            treating repeated samples from the same subject as
            independent observations. Visit-specific changes are
            not evaluated by this comparison.

            **Statistical test.** A two-sided Mann–Whitney U test
            compares the distributions of subject averages.
            It does not require normally distributed values.
            Interpreting it specifically as a test of medians
            requires additional distributional assumptions.

            **Multiple comparisons.** Five populations are tested.
            Bonferroni-adjusted p-values are calculated as
            `min(raw p-value × 5, 1)`. The significance threshold
            is an adjusted p-value below 0.05.

            **Interpretation.** Frequencies are compositional:
            the five percentages sum to 100% within each sample.
            A change in one population can affect the relative
            percentages of the others.

            **Prediction.** These comparisons describe associations
            with response. They do not measure predictive accuracy.
            A prediction analysis would need a defined prediction
            time and evaluation on held-out subjects.
            """
        )


# Summary: Retrieve baseline samples and all project IDs from SQLite.
# Inputs: Database path and modification timestamp for cache invalidation.
# Outputs: Baseline sample DataFrame and a list of project IDs.
@st.cache_data(show_spinner=False)
def get_baseline_subset_data(database_path, database_modified):
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row

    try:
        rows = analyze.get_baseline_samples(connection)

        # Include projects with zero qualifying samples in the chart.
        project_rows = connection.execute(
            """
            SELECT project_id
            FROM projects
            ORDER BY project_id
            """
        ).fetchall()

    finally:
        connection.close()

    columns = [
        "sample_id",
        "subject_id",
        "project_id",
        "condition",
        "treatment",
        "response",
        "sex",
        "sample_type",
        "time_from_treatment_start",
    ]

    baseline_data = pd.DataFrame(
        [dict(row) for row in rows],
        columns=columns,
    )

    project_ids = [
        row["project_id"]
        for row in project_rows
    ]

    return baseline_data, project_ids


# Summary: Build a baseline count bar chart.
# Inputs: Category counts, category axis label, and counting unit.
# Outputs: A styled Plotly Figure.
def create_baseline_count_chart(
    counts,
    category_label,
    unit,
):
    figure = px.bar(
        counts,
        x="category",
        y="count",
        text="count",
        labels={
            "category": category_label,
            "count": unit,
        },
    )

    palette = [
        COLORS["sage"],
        COLORS["clay"],
        COLORS["taupe"],
        COLORS["ochre"],
        COLORS["blue"],
    ]

    figure.update_traces(
        marker_color=[
            palette[index % len(palette)]
            for index in range(len(counts))
        ],
        marker_line_width=0,
        texttemplate="%{y:,}",
        textposition="outside",
        textfont={
            "size": 15,
            "color": COLORS["ink"],
        },
        cliponaxis=False,
        hovertemplate=(
            "%{x}<br>"
            + unit
            + ": %{y:,}<extra></extra>"
        ),
    )

    figure = style_figure(
        figure,
        height=340,
    )

    figure.update_layout(
        showlegend=False,
        margin={
            "l": 15,
            "r": 15,
            "t": 35,
            "b": 25,
        },
    )

    figure.update_xaxes(
        type="category",
        title_text=None,
    )

    highest_count = int(counts["count"].max())

    figure.update_yaxes(
        range=[
            0,
            max(highest_count * 1.2, 1),
        ],
        tickformat=",d",
        title_text=unit,
    )

    return figure


# Summary: Render baseline samples and their required breakdowns.
# Inputs: Baseline sample DataFrame and complete project ID list.
# Outputs: None.
def display_baseline_subset(baseline_data, project_ids):
    st.write(
        "Identify baseline samples and describe the projects "
        "and subjects represented in this subset."
    )

    st.caption(
        "Analysis cohort: melanoma · miraclib · PBMC · day 0. "
        "Population overview filters do not change this analysis."
    )

    sample_count = baseline_data["sample_id"].nunique()
    subject_count = baseline_data["subject_id"].nunique()

    represented_projects = baseline_data[
        "project_id"
    ].nunique()

    cards = st.columns(3)

    cards[0].metric(
        "Baseline samples",
        f"{sample_count:,}",
    )

    cards[1].metric(
        "Unique subjects",
        f"{subject_count:,}",
    )

    cards[2].metric(
        "Projects represented",
        f"{represented_projects:,}",
    )

    if baseline_data.empty:
        st.info(
            "No samples match the baseline subset criteria."
        )
        return

    # Sample counts use distinct sample IDs.
    project_counts = (
        baseline_data.groupby("project_id")["sample_id"]
        .nunique()
        .reindex(project_ids, fill_value=0)
        .rename_axis("category")
        .reset_index(name="count")
    )

    # Each subject contributes once to demographic counts.
    subjects = baseline_data.drop_duplicates("subject_id").copy()

    subjects["response"] = subjects["response"].fillna(
        "Unknown"
    )

    response_order = [
        "yes",
        "no",
        "Unknown",
    ]

    response_counts = (
        subjects.groupby("response")["subject_id"]
        .nunique()
        .reindex(response_order, fill_value=0)
        .rename_axis("category")
        .reset_index(name="count")
    )

    # Show unknown response only when it occurs.
    response_counts = response_counts.loc[
        response_counts["category"].ne("Unknown")
        | response_counts["count"].gt(0)
    ].copy()

    response_counts["category"] = (
        response_counts["category"].map(
            {
                "yes": "Responders",
                "no": "Non-responders",
                "Unknown": "Unknown",
            }
        )
    )

    sex_counts = (
        subjects.groupby("sex")["subject_id"]
        .nunique()
        .reindex(["M", "F"], fill_value=0)
        .rename_axis("category")
        .reset_index(name="count")
    )

    sex_counts["category"] = sex_counts["category"].map(
        {
            "M": "Male",
            "F": "Female",
        }
    )

    st.divider()

    project_panel, response_panel, sex_panel = st.columns(
        3,
        gap="medium",
    )

    with project_panel:
        with st.container(border=True):
            st.subheader("Samples by project")

            display_chart(
                create_baseline_count_chart(
                    project_counts,
                    "Project",
                    "Samples",
                )
            )

            st.caption(
                "Distinct baseline sample IDs. "
                "prj2 contributes no qualifying samples because "
                "it contains only whole-blood samples, "
                "while this analysis requires PBMC samples."
            )

    with response_panel:
        with st.container(border=True):
            st.subheader("Subjects by response")

            display_chart(
                create_baseline_count_chart(
                    response_counts,
                    "Response",
                    "Unique subjects",
                )
            )

            st.caption(
                "Each subject is counted once. "
                "No response filter is applied to this subset."
            )

    with sex_panel:
        with st.container(border=True):
            st.subheader("Subjects by sex")

            display_chart(
                create_baseline_count_chart(
                    sex_counts,
                    "Sex",
                    "Unique subjects",
                )
            )

            st.caption(
                "Each subject is counted once, "
                "regardless of their number of baseline samples."
            )

    with st.container(border=True):
        heading, download = st.columns([4, 1])

        with heading:
            st.subheader("Qualifying baseline samples")

        with download:
            st.download_button(
                "Download CSV",
                data=baseline_data.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="baseline_subset.csv",
                mime="text/csv",
                use_container_width=True,
                key="baseline_subset_download",
            )

        st.caption(
            "All samples satisfying the four baseline cohort "
            "criteria, with their subject and project metadata."
        )

        st.dataframe(
            baseline_data,
            hide_index=True,
            use_container_width=True,
            height=300,
        )


# Summary: Retrieve the final B-cell answer and contributing samples.
# Inputs: Database path and modification timestamp for cache invalidation.
# Outputs: Summary dictionary and matching sample DataFrame.
@st.cache_data(show_spinner=False)
def get_final_b_cell_data(database_path, database_modified):
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row

    try:
        summary = dict(
            analyze.get_baseline_male_responder_b_cells(
                connection
            )
        )

        samples = pd.read_sql_query(
            query.SELECT_BASELINE_MALE_RESPONDER_B_CELL_SAMPLES,
            connection,
            params=(
                "melanoma",
                "M",
                "yes",
                0,
                "b_cell",
            ),
        )

    finally:
        connection.close()

    return summary, samples


# Summary: Plot B-cell counts with a reference line for the mean.
# Inputs: Matching samples and their mean B-cell count.
# Outputs: A styled Plotly Figure.
def create_final_b_cell_histogram(samples, average_count):
    figure = px.histogram(
        samples,
        x="b_cell_count",
        nbins=25,
        labels={
            "b_cell_count": "B-cell count per sample",
        },
        color_discrete_sequence=[COLORS["sage"]],
    )

    figure.update_traces(
        marker_line_width=0,
        opacity=0.9,
        hovertemplate=(
            "B-cell count: %{x}<br>"
            "Samples: %{y}<extra></extra>"
        ),
    )

    figure = style_figure(
        figure,
        height=410,
    )

    figure.add_vline(
        x=average_count,
        line_color="#725542",
        line_width=2,
        line_dash="dash",
    )

    # Position the label above the plotting area to avoid covering bars.
    figure.add_annotation(
        x=average_count,
        y=1.04,
        xref="x",
        yref="paper",
        text=f"Mean: {average_count:,.2f}",
        showarrow=False,
        font={
            "family": CHART_FONT,
            "size": 15,
            "color": COLORS["ink"],
        },
    )

    figure.update_layout(
        showlegend=False,
        margin={
            "l": 25,
            "r": 25,
            "t": 65,
            "b": 35,
        },
    )

    figure.update_xaxes(
        title_text="B-cell count per sample",
        showticklabels=True,
        tickformat=",d",
        nticks=6,
        rangemode="tozero",
    )

    figure.update_yaxes(
        title_text="Samples",
        showticklabels=True,
        rangemode="tozero",
        tickformat=",d",
    )

    return figure


# Summary: Display the final B-cell answer and supporting records.
# Inputs: Database summary and matching sample DataFrame.
# Outputs: None.
def display_final_b_cell_analysis(summary, samples):
    st.write(
        "Among male melanoma responders at baseline, "
        "what is the average number of B cells?"
    )

    st.caption(
        "Analysis cohort: melanoma · male · response yes · day 0. "
        "Includes all treatments and all sample types. "
        "Population overview filters do not change this analysis."
    )

    average_count = summary["average_b_cell_count"]

    if average_count is None or samples.empty:
        st.info(
            "No samples match the final B-cell question."
        )
        return

    cards = st.columns([2, 1, 1])

    cards[0].metric(
        "Mean B-cell count per sample",
        f"{average_count:,.2f}",
    )

    cards[1].metric(
        "Matching samples",
        f"{summary['sample_count']:,}",
    )

    cards[2].metric(
        "Unique subjects",
        f"{summary['subject_count']:,}",
    )

    total_b_cells = int(samples["b_cell_count"].sum())
    sample_count = int(summary["sample_count"])

    st.write(
        f"The **{sample_count:,} qualifying samples** contain "
        f"**{total_b_cells:,} B cells** in total. "
        f"Dividing the total by the number of samples gives "
        f"**{average_count:,.2f} B cells per sample**."
    )

    st.divider()

    left, right = st.columns(
        [1.6, 1],
        gap="medium",
    )

    with left:
        with st.container(border=True):
            st.subheader("Distribution of B-cell counts")

            display_chart(
                create_final_b_cell_histogram(
                    samples,
                    average_count,
                )
            )

            st.caption(
                "Each observation is one qualifying sample. "
                "The dashed line marks the arithmetic mean. "
                "Values are raw cell counts, not percentages."
            )

    with right:
        with st.container(border=True):
            st.subheader("Contributing sample groups")

            breakdown = (
                samples.groupby(
                    ["treatment", "sample_type"],
                    observed=True,
                )
                .agg(
                    samples=("sample_id", "nunique"),
                    subjects=("subject_id", "nunique"),
                    mean_b_cell_count=("b_cell_count", "mean"),
                )
                .reset_index()
            )

            st.dataframe(
                breakdown,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "treatment": "Treatment",
                    "sample_type": "Sample type",
                    "samples": "Samples",
                    "subjects": "Subjects",
                    "mean_b_cell_count": (
                        st.column_config.NumberColumn(
                            "Mean B-cell count",
                            format="%.2f",
                        )
                    ),
                },
            )

            st.caption(
                "The overall mean is calculated across individual "
                "samples. Subgroup means are not averaged equally "
                "because the groups contain different numbers "
                "of samples."
            )

    with st.container(border=True):
        heading, download = st.columns([4, 1])

        with heading:
            st.subheader("Samples contributing to the answer")

        with download:
            st.download_button(
                "Download CSV",
                data=samples.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="baseline_male_responder_b_cells.csv",
                mime="text/csv",
                use_container_width=True,
                key="final_b_cell_download",
            )

        st.dataframe(
            samples,
            hide_index=True,
            use_container_width=True,
            height=300,
            column_config={
                "b_cell_count": st.column_config.NumberColumn(
                    "B-cell count",
                    format="%d",
                ),
            },
        )

# Summary: Initialize the dashboard and render the two analysis tabs.
# Inputs: None; reads the database created by load_data.py.
# Outputs: None.
def main():
    st.set_page_config(
        page_title="Immune Cell Atlas",
        layout="wide",
    )

    apply_page_style()

    st.markdown(
        """
        <div class="atlas-header">
            <div class="atlas-eyebrow">
                Loblaw Bio · Clinical trial explorer
            </div>
            <div class="atlas-title">
                Immune cell atlas
            </div>
            <div class="atlas-subtitle">
                Sample composition and treatment response
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if not DB_PATH.is_file():
        st.error(
            "Database not found. Run python load_data.py "
            "before starting the dashboard."
        )
        st.stop()

    database_path = str(DB_PATH)
    database_modified = DB_PATH.stat().st_mtime_ns

    data = get_population_frequencies(
        database_path,
        database_modified,
    )

    if data.empty:
        st.info(
            "No population records are available. "
            "Load the CSV before exploring the data."
        )
        st.stop()

    st.header("1. Population overview")

    display_population_overview(data)

    st.divider()

    st.header("2. Treatment response")

    sample_data, subject_data, results = (
        get_treatment_response_data(
            database_path,
            database_modified,
        )
    )

    display_treatment_response(
        sample_data,
        subject_data,
        results,
    )

    st.divider()

    st.header("3. Baseline subset")

    baseline_data, project_ids = get_baseline_subset_data(
        database_path,
        database_modified,
    )

    display_baseline_subset(
        baseline_data,
        project_ids,
    )

    st.divider()

    st.header("4. Baseline B-cell count")

    b_cell_summary, b_cell_samples = get_final_b_cell_data(
        database_path,
        database_modified,
    )

    display_final_b_cell_analysis(
        b_cell_summary,
        b_cell_samples,
    )

    st.markdown(
        """
        <div class="atlas-footer">
            <span>
                SQLite source · Percentages calculated within each sample
            </span>
            <span>
                Loblaw Bio · Clinical trial explorer
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
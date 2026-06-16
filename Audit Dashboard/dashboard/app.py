import pandas as pd
from pathlib import Path

from dash import Dash, dcc, html, dash_table, Input, Output
import dash_bootstrap_components as dbc
import plotly.express as px


# =====================================================
# PROJECT PATHS
# =====================================================

BASE_DIR = Path(__file__).resolve().parent          # dashboard/
PROJECT_DIR = BASE_DIR.parent                      # Audit Dashboard/
DATA_VERSIONS_DIR = PROJECT_DIR / "data_versions"

available_versions = []

for version_dir in sorted(DATA_VERSIONS_DIR.iterdir()):
    if not version_dir.is_dir():
        continue

    master_file = (
        version_dir
        / "cleaned_data"
        / "01_master_clean_dataset_final.csv"
    )

    query_file = (
        version_dir
        / "reports"
        / "participant_id_query_log.csv"
    )

    # Only show dataset versions that are ready for dashboard use
    if master_file.exists():
        available_versions.append(version_dir.name)
    else:
        print(f"Skipping incomplete version: {version_dir.name}")
        print(f"Missing: {master_file}")

if not available_versions:
    raise FileNotFoundError(
        "No complete dataset versions found.\n"
        "Each version must contain:\n"
        "cleaned_data/01_master_clean_dataset_final.csv"
    )

DEFAULT_VERSION = available_versions[-1]

if not available_versions:
    raise FileNotFoundError(f"No dataset versions found in {DATA_VERSIONS_DIR}")

DEFAULT_VERSION = available_versions[-1]


# Local development
# TRACKER_BASE_URL = "http://127.0.0.1:8053"

# Production (Render)
TRACKER_BASE_URL = "https://primo-data-consolidated-tracker-1.onrender.com"

# =====================================================
# EVENT ORDERS AND LABELS
# =====================================================

daily_event_order = [
    "baseline_arm_1",
    "day_4_arm_1",
    "day_8_arm_1",
    "day_14_arm_1",
    "day_21_arm_1",
    "day_60_arm_1",
    "day_180_arm_1",
    "admission_to_icu_o_arm_1",
]

prenatal_event_order = [
    "prenatal_1_arm_1",
    "prenatal_2_arm_1",
    "prenatal_3_arm_1",
    "prenatal_4_arm_1",
]

neonatal_event_order = [
    "neonatal_1_m0_arm_2",
    "neonatal_2_m1_arm_2",
    "neonatal_3_m2_arm_2",
    "neonatal_4_m3_arm_2",
    "neonatal_5_m4_arm_2",
    "neonatal_6_m5_arm_2",
    "neonatal_7_m6_arm_2",
    "neonatal_8_m7_arm_2",
    "neonatal_9_m8_arm_2",
    "neonatal_10_m9_arm_2",
    "neonatal_11_m10_arm_2",
    "neonatal_12_m11_arm_2",
]

labels = {
    "baseline_arm_1": "Day 1",
    "day_4_arm_1": "Day 4",
    "day_8_arm_1": "Day 8",
    "day_14_arm_1": "Day 14",
    "day_21_arm_1": "Day 21",
    "day_60_arm_1": "Day 60",
    "day_180_arm_1": "Day 180",
    "admission_to_icu_o_arm_1": "ICU/CC",
    "prenatal_1_arm_1": "P1",
    "prenatal_2_arm_1": "P2",
    "prenatal_3_arm_1": "P3",
    "prenatal_4_arm_1": "P4",
    "neonatal_1_m0_arm_2": "M0",
    "neonatal_2_m1_arm_2": "M1",
    "neonatal_3_m2_arm_2": "M2",
    "neonatal_4_m3_arm_2": "M3",
    "neonatal_5_m4_arm_2": "M4",
    "neonatal_6_m5_arm_2": "M5",
    "neonatal_7_m6_arm_2": "M6",
    "neonatal_8_m7_arm_2": "M7",
    "neonatal_9_m8_arm_2": "M8",
    "neonatal_10_m9_arm_2": "M9",
    "neonatal_11_m10_arm_2": "M10",
    "neonatal_12_m11_arm_2": "M11",
}


# =====================================================
# DATA LOADING
# =====================================================

def load_version_data(version):
    version_dir = DATA_VERSIONS_DIR / version

    master_file = version_dir / "cleaned_data" / "01_master_clean_dataset_final.csv"
    query_file = version_dir / "reports" / "participant_id_query_log.csv"

    if not master_file.exists():
        raise FileNotFoundError(f"Missing master dataset: {master_file}")

    data = pd.read_csv(master_file, low_memory=False).copy()

    if query_file.exists():
        query_log = pd.read_csv(query_file, low_memory=False).copy()
    else:
        query_log = pd.DataFrame(columns=["Status"])

    data["site"] = data["family_id"].astype(str).str.extract(r"^([A-Z]+)")
    data["form"] = data["redcap_repeat_instrument"].fillna("Event / Non-repeating")

    data["form_dashboard"] = data["form"].replace({
        "formulaire_quotidien_daily_form": "Daily Form",
        "formulaire_rsum_des_tests_cliniques_des_pathognes": "Maternal Clinical Pathogen",
        "outcome_form": "Outcome Form",
        "formulaire_de_grossesse_et_de_suivi_pregnancy_and": "Prenatal Form",
        "formulaire_de_rsultat_de_grossesse_pregnancy_outco": "Postpartum Form",
        "formulaire_de_registration_nonatal_neonatal_regist": "Neonatal Registration",
        "formulaire_de_suivi_nonatal_neonatal_follow_up_for": "Neonatal Follow-up",
    })

    presentation_mask = (
        (data["participant_type"] == "Mother")
        & (data["redcap_event_name"] == "baseline_arm_1")
        & (data["redcap_repeat_instrument"].isna())
    )
    data.loc[presentation_mask, "form_dashboard"] = "Presentation Form"

    cp_vars = [
        "clinical_pathogen_samples",
        "collection_date_1",
        "biospecimen_type_1",
        "lab_test_method_1",
        "ltm_result_1",
        "pathogen_tested_detected_1",
        "ct_value_1",
        "specify_reason_for_no",
    ]

    cp_vars_present = [c for c in cp_vars if c in data.columns]

    if cp_vars_present:
        neonatal_cp_mask = (
            (data["participant_type"] == "Baby")
            & (data["redcap_repeat_instrument"].isna())
            & (data[cp_vars_present].notna().any(axis=1))
        )
        data.loc[neonatal_cp_mask, "form_dashboard"] = "Neonatal Clinical Pathogen"

    return data, query_log


def get_filter_values(version):
    data, query_log = load_version_data(version)

    site_options = sorted(data["site"].dropna().unique())
    form_options = sorted(data["form_dashboard"].dropna().unique())
    ptype_options = sorted(data["participant_type"].dropna().unique())

    if "Status" in query_log.columns:
        status_options = sorted(query_log["Status"].dropna().unique())
    else:
        status_options = []

    return site_options, form_options, ptype_options, status_options


# =====================================================
# DASH APP
# =====================================================

app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
server = app.server


def kpi(title, value):
    return dbc.Card(
        dbc.CardBody([
            html.Div(title, className="kpi-title"),
            html.Div(f"{value:,}", className="kpi-value"),
        ]),
        className="kpi-card",
    )


def style_bar_chart(fig):
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(
        height=280,
        margin=dict(l=20, r=25, t=45, b=35),
        font=dict(size=11),
        title_font=dict(size=15),
        uniformtext_minsize=10,
        uniformtext_mode="show",
    )
    fig.update_xaxes(title="")
    fig.update_yaxes(title="")
    return fig


app.layout = dbc.Container(
    [
        dbc.Row(
            [
                dbc.Col(
                    [
                        html.Div("PRIMO", className="sidebar-logo"),
                        html.Div("Mpox Study", className="sidebar-sublogo"),
                        html.Hr(),

                        html.H5("FILTERS", className="filter-title"),

                        html.Label("Dataset Version", className="filter-label"),
                        dcc.Dropdown(
                            id="dataset-version-filter",
                            options=[
                                {"label": v, "value": v}
                                for v in available_versions
                            ],
                            value=DEFAULT_VERSION,
                            clearable=False,
                        ),

                        html.Label("Site", className="filter-label"),
                        dcc.Checklist(
                            id="site-filter",
                            className="filter-checklist",
                        ),

                        html.Label("Form", className="filter-label"),
                        dcc.Checklist(
                            id="form-filter",
                            className="filter-checklist",
                        ),

                        html.Label("Participant Type", className="filter-label"),
                        dcc.RadioItems(
                            id="ptype-filter",
                            className="filter-checklist",
                        ),

                        html.Label("Query Status", className="filter-label"),
                        dcc.Checklist(
                            id="status-filter",
                            className="filter-checklist",
                        ),
                    ],
                    width=2,
                    className="sidebar",
                ),

                dbc.Col(
                    [
                        html.Div(
                            [
                                html.H2(
                                    "PRIMO Clinical Data Management Quality Dashboard",
                                    className="dashboard-title",
                                ),
                                html.Div(
                                    id="dataset-subtitle",
                                    className="dashboard-subtitle",
                                ),
                                html.Br(),
                                dbc.ButtonGroup(
                                    [
                                        

                                        dbc.Button(
                                            "📋 Open Form & Follow-up Tracker",
                                            id="open-tracker-btn",
                                            href=f"{TRACKER_BASE_URL}/?version={DEFAULT_VERSION}",
                                            target="_blank",
                                            color="success",
                                            className="me-2",
                                        ),

                                        # dbc.Button(
                                        #     "🔍 Open Participant Review Dashboard",
                                        #     href="#",
                                        #     target="_blank",
                                        #     color="light",
                                        #     className="me-2",
                                        # ),

                                        dbc.Button(
                                            "🏠 Clinical Dashboard Home",
                                            href="#",
                                            color="secondary",
                                        ),
                                        # dbc.Button("📋 Open Form & Follow-up Tracker", id="open-tracker-btn", href=f"http://127.0.0.1:8053/?version={DEFAULT_VERSION}", target="_blank", color="success", className="me-2"),
                                        # #dbc.Button("🔍 Open Participant Review Dashboard", href="#", target="_blank", color="light", className="me-2"),
                                        # dbc.Button("🏠 Clinical Dashboard Home", href="#", target="light", color="secondary"),
                                        # dbc.Button(
                                        #     "🔍 Open Participant Review Dashboard",
                                        #     href="#",
                                        #     target="_blank",
                                        #     color="light",
                                        #     className="me-2",
                                        # ),
                                        # dbc.Button(
                                        #     "🏠 Clinical Dashboard Home",
                                        #     href="#",
                                        #     target="_blank",
                                        #     color="secondary",
                                        # ),

                                        # dbc.Button(
                                        #     "🔍 Open Participant Review Dashboard",
                                        #     href="http://127.0.0.1:8051",
                                        #     target="_blank",
                                        #     color="light",
                                        # ),

                                        
                                    ]
                                ),
                            ],
                            className="header",
                        ),

                        dbc.Row(id="kpi-row", className="mb-2"),

                        dbc.Row(
                            [
                                dbc.Col(dcc.Graph(id="participant-chart"), md=4),
                                dbc.Col(dcc.Graph(id="site-chart"), md=4),
                                dbc.Col(dcc.Graph(id="form-chart"), md=4),
                            ],
                            className="mb-2",
                        ),

                        dbc.Row(
                            [
                                dbc.Col(dcc.Graph(id="daily-chart"), md=3),
                                dbc.Col(dcc.Graph(id="prenatal-chart"), md=3),
                                dbc.Col(dcc.Graph(id="neonatal-chart"), md=3),
                                dbc.Col(dcc.Graph(id="neonatal-cp-chart"), md=3),
                            ],
                            className="mb-2",
                        ),

                        dbc.Row(
                            [
                                dbc.Col(dcc.Graph(id="query-chart"), md=4),

                                dbc.Col(
                                    [
                                        html.H5("Participant ID Query Log"),
                                        dash_table.DataTable(
                                            id="query-table",
                                            page_size=10,
                                            filter_action="native",
                                            sort_action="native",
                                            export_format="csv",
                                            style_table={
                                                "overflowX": "auto",
                                                "height": "350px",
                                            },
                                            style_cell={
                                                "fontSize": "12px",
                                                "textAlign": "left",
                                                "padding": "5px",
                                            },
                                            style_header={
                                                "backgroundColor": "#0B2545",
                                                "color": "white",
                                                "fontWeight": "bold",
                                            },
                                        ),
                                    ],
                                    md=8,
                                ),
                            ],
                            className="mb-2",
                        ),

                        html.Div(
                            "PRIMO Mpox Study | Clinical Data Management Team",
                            className="footer",
                        ),
                    ],
                    width=10,
                    className="main-content",
                ),
            ]
        )
    ],
    fluid=True,
)


# =====================================================
# UPDATE FILTER OPTIONS WHEN VERSION CHANGES
# =====================================================

@app.callback(
    Output("site-filter", "options"),
    Output("site-filter", "value"),
    Output("form-filter", "options"),
    Output("form-filter", "value"),
    Output("ptype-filter", "options"),
    Output("ptype-filter", "value"),
    Output("status-filter", "options"),
    Output("status-filter", "value"),
    Input("dataset-version-filter", "value"),
)
def update_filter_options(selected_version):
    site_values, form_values, ptype_values, status_values = get_filter_values(selected_version)

    site_options = [{"label": s, "value": s} for s in site_values]
    form_options = [{"label": f, "value": f} for f in form_values]

    ptype_options = [{"label": "All", "value": "All"}] + [
        {"label": p, "value": p}
        for p in ptype_values
    ]

    status_options = [{"label": s, "value": s} for s in status_values]

    return (
        site_options,
        site_values,
        form_options,
        form_values,
        ptype_options,
        "All",
        status_options,
        status_values,
    )


# =====================================================
# MAIN DASHBOARD CALLBACK
# =====================================================

@app.callback(
    Output("dataset-subtitle", "children"),
    Output("kpi-row", "children"),
    Output("participant-chart", "figure"),
    Output("site-chart", "figure"),
    Output("form-chart", "figure"),
    Output("daily-chart", "figure"),
    Output("prenatal-chart", "figure"),
    Output("neonatal-chart", "figure"),
    Output("neonatal-cp-chart", "figure"),
    Output("query-chart", "figure"),
    Output("query-table", "data"),
    Output("query-table", "columns"),
    Input("dataset-version-filter", "value"),
    Input("site-filter", "value"),
    Input("form-filter", "value"),
    Input("ptype-filter", "value"),
    Input("status-filter", "value"),
)
def update_dashboard(
    selected_version,
    selected_sites,
    selected_forms,
    selected_ptype,
    selected_status,
):
    data, query_log = load_version_data(selected_version)

    selected_sites = selected_sites or []
    selected_forms = selected_forms or []
    selected_status = selected_status or []

    dff = data[
        data["site"].isin(selected_sites)
        & data["form_dashboard"].isin(selected_forms)
    ].copy()

    if selected_ptype != "All":
        dff = dff[dff["participant_type"] == selected_ptype]

    if "Status" in query_log.columns and selected_status:
        qff = query_log[query_log["Status"].isin(selected_status)].copy()
    else:
        qff = query_log.copy()

    total_records = len(dff)
    total_participants = dff["participant_id"].nunique()
    mothers = dff.loc[dff["participant_type"] == "Mother", "participant_id"].nunique()
    babies = dff.loc[dff["participant_type"] == "Baby", "participant_id"].nunique()
    sites = dff["site"].nunique()
    open_queries = qff["Status"].eq("Open").sum() if "Status" in qff.columns else 0

    kpis = [
        dbc.Col(kpi("Total Records", total_records), md=2),
        dbc.Col(kpi("Participants", total_participants), md=2),
        dbc.Col(kpi("Mothers", mothers), md=2),
        dbc.Col(kpi("Babies", babies), md=2),
        dbc.Col(kpi("Sites", sites), md=2),
        dbc.Col(kpi("Open Queries", open_queries), md=2),
    ]

    participant_fig = px.pie(
        dff.drop_duplicates("participant_id"),
        names="participant_type",
        hole=0.55,
        title="Participants by Type",
    )
    participant_fig.update_layout(height=280)

    site_df = (
        dff.drop_duplicates("participant_id")
        .groupby("site")
        .size()
        .reset_index(name="Participants")
        .sort_values("Participants")
    )
    site_fig = px.bar(
        site_df,
        x="Participants",
        y="site",
        orientation="h",
        text="Participants",
        title="Participants by Site",
    )
    site_fig = style_bar_chart(site_fig)

    form_df = (
        dff.groupby("form_dashboard")
        .size()
        .reset_index(name="Records")
        .sort_values("Records")
    )
    form_fig = px.bar(
        form_df,
        x="Records",
        y="form_dashboard",
        orientation="h",
        text="Records",
        title="Form Inventory",
    )
    form_fig = style_bar_chart(form_fig)

    daily_data = dff[dff["redcap_repeat_instrument"] == "formulaire_quotidien_daily_form"]
    daily_cov = (
        daily_data.groupby("redcap_event_name")["participant_id"]
        .nunique()
        .reindex(daily_event_order)
        .dropna()
        .reset_index()
    )
    daily_cov.columns = ["event", "Participants"]
    daily_cov["Visit"] = daily_cov["event"].map(labels)
    daily_fig = px.bar(
        daily_cov,
        x="Visit",
        y="Participants",
        text="Participants",
        title="Maternal Daily Coverage",
    )
    daily_fig = style_bar_chart(daily_fig)

    prenatal_data = dff[dff["form_dashboard"] == "Prenatal Form"]
    prenatal_cov = (
        prenatal_data.groupby("redcap_event_name")["participant_id"]
        .nunique()
        .reindex(prenatal_event_order)
        .dropna()
        .reset_index()
    )
    prenatal_cov.columns = ["event", "Participants"]
    prenatal_cov["Visit"] = prenatal_cov["event"].map(labels)
    prenatal_fig = px.bar(
        prenatal_cov,
        x="Visit",
        y="Participants",
        text="Participants",
        title="Prenatal Coverage",
    )
    prenatal_fig = style_bar_chart(prenatal_fig)

    neonatal_data = dff[
        dff["redcap_repeat_instrument"]
        == "formulaire_de_suivi_nonatal_neonatal_follow_up_for"
    ]
    neo_cov = (
        neonatal_data.groupby("redcap_event_name")["participant_id"]
        .nunique()
        .reindex(neonatal_event_order)
        .dropna()
        .reset_index()
    )
    neo_cov.columns = ["event", "Babies"]
    neo_cov["Visit"] = neo_cov["event"].map(labels)
    neonatal_fig = px.bar(
        neo_cov,
        x="Visit",
        y="Babies",
        text="Babies",
        title="Neonatal Follow-up",
    )
    neonatal_fig = style_bar_chart(neonatal_fig)

    neonatal_cp_data = dff[dff["form_dashboard"] == "Neonatal Clinical Pathogen"]
    neonatal_cp_cov = (
        neonatal_cp_data.groupby("redcap_event_name")["participant_id"]
        .nunique()
        .reindex(neonatal_event_order)
        .dropna()
        .reset_index()
    )
    neonatal_cp_cov.columns = ["event", "Babies"]
    neonatal_cp_cov["Visit"] = neonatal_cp_cov["event"].map(labels)
    neonatal_cp_fig = px.bar(
        neonatal_cp_cov,
        x="Visit",
        y="Babies",
        text="Babies",
        title="Neonatal Clinical Pathogen",
    )
    neonatal_cp_fig = style_bar_chart(neonatal_cp_fig)

    if "Status" in qff.columns and not qff.empty:
        query_counts = qff.groupby("Status").size().reset_index(name="Count")
    else:
        query_counts = pd.DataFrame({"Status": [], "Count": []})

    query_fig = px.bar(
        query_counts,
        x="Status",
        y="Count",
        text="Count",
        title="Query Status",
    )
    query_fig = style_bar_chart(query_fig)

    columns = [{"name": c, "id": c} for c in qff.columns]

    subtitle = (
        f"Dataset version: {selected_version} | "
        "Data quality, completeness and query status"
    )

    return (
        subtitle,
        kpis,
        participant_fig,
        site_fig,
        form_fig,
        daily_fig,
        prenatal_fig,
        neonatal_fig,
        neonatal_cp_fig,
        query_fig,
        qff.to_dict("records"),
        columns,
    )


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8050)
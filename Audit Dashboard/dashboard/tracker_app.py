import pandas as pd
from pathlib import Path
from urllib.parse import parse_qs

from dash import Dash, dcc, html, dash_table, Input, Output
import dash_bootstrap_components as dbc
import plotly.express as px


# =====================================================
# PROJECT PATHS
# =====================================================

BASE_DIR = Path(__file__).resolve().parent      # dashboard/
PROJECT_DIR = BASE_DIR.parent                  # Audit Dashboard/
DATA_VERSIONS_DIR = PROJECT_DIR / "data_versions"

available_versions = []

for version_dir in sorted(DATA_VERSIONS_DIR.iterdir()):
    if not version_dir.is_dir():
        continue

    master_file = version_dir / "cleaned_data" / "01_master_clean_dataset_final.csv"
    roster_file = version_dir / "cleaned_data" / "02_participant_roster.csv"

    if master_file.exists() and roster_file.exists():
        available_versions.append(version_dir.name)

if not available_versions:
    raise FileNotFoundError(
        "No complete dataset versions found. Each version must contain:\n"
        "cleaned_data/01_master_clean_dataset_final.csv\n"
        "cleaned_data/02_participant_roster.csv"
    )

DEFAULT_VERSION = available_versions[-1]


# =====================================================
# CONSTANTS
# =====================================================

TODAY = pd.Timestamp.today().normalize()
WINDOW_DAYS = 14

DAILY_FORM = "formulaire_quotidien_daily_form"
PRENATAL_FORM = "formulaire_de_grossesse_et_de_suivi_pregnancy_and"

VISITS = {
    "Day 1": ("baseline_arm_1", 0),
    "Day 4": ("day_4_arm_1", 4),
    "Day 8": ("day_8_arm_1", 8),
    "Day 14": ("day_14_arm_1", 14),
    "Day 21": ("day_21_arm_1", 21),
    "Day 60": ("day_60_arm_1", 60),
    "Day 180": ("day_180_arm_1", 180),
}

PRENATAL_EVENTS = {
    "Prenatal 1": "prenatal_1_arm_1",
    "Prenatal 2": "prenatal_2_arm_1",
    "Prenatal 3": "prenatal_3_arm_1",
    "Prenatal 4": "prenatal_4_arm_1",
}

STATUS_ORDER = [
    "Late",
    # "Missing",
    "Pending",
    "Upcoming",
    "Completed",
    "Not expected after delivery",
    "No enrollment date",
]

PRIORITY_ORDER = ["High", "Medium", "Low"]


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def parse_date(df, possible_cols):
    for col in possible_cols:
        if col in df.columns:
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().any():
                return parsed
    return pd.Series(pd.NaT, index=df.index)


def assign_priority(status):
    if status in ["Late", "Missing"]:
        return "High"
    if status == "Pending":
        return "Medium"
    return "Low"


def load_version_data(version):
    version_dir = DATA_VERSIONS_DIR / version

    master_file = version_dir / "cleaned_data" / "01_master_clean_dataset_final.csv"
    roster_file = version_dir / "cleaned_data" / "02_participant_roster.csv"

    data = pd.read_csv(master_file, low_memory=False).copy()
    roster = pd.read_csv(roster_file, low_memory=False).copy()

    data["site"] = data["family_id"].astype(str).str.extract(r"^([A-Z]+)")
    roster["site"] = roster["family_id"].astype(str).str.extract(r"^([A-Z]+)")

    return data, roster


def build_tracker(version):
    data, roster = load_version_data(version)

    mothers = roster[roster["participant_type"] == "Mother"].copy()
    mothers = mothers[
        ["participant_id", "family_id", "site", "participant_type", "study_arm"]
    ].drop_duplicates()

    presentation = data[
        (data["participant_type"] == "Mother")
        & (data["redcap_event_name"] == "baseline_arm_1")
        & (data["redcap_repeat_instrument"].isna())
    ].copy()

    presentation["enrollment_date"] = parse_date(
        presentation,
        ["date_enrolment", "date_enrollment", "date_consent_recruitment"],
    )

    enrollment_dates = (
        presentation[["participant_id", "enrollment_date"]]
        .dropna(subset=["participant_id"])
        .drop_duplicates("participant_id")
    )

    postpartum = data[data["redcap_event_name"] == "postpartum_arm_1"].copy()

    postpartum["delivery_date"] = parse_date(
        postpartum,
        [
            "date_dmy",
            "date_accouchement",
            "date_daccouchement",
            "delivery_date",
            "post_partum_yes",
        ],
    )

    postpartum_dates = (
        postpartum[["participant_id", "delivery_date"]]
        .dropna(subset=["participant_id"])
        .sort_values("delivery_date")
        .drop_duplicates("participant_id", keep="first")
    )

    postpartum_completed_ids = set(postpartum["participant_id"].dropna().unique())

    neonatal = data[data["redcap_event_name"] == "neonatal_1_m0_arm_2"].copy()

    neonatal["infant_dob"] = parse_date(
        neonatal,
        ["infant_dob", "date_of_birth", "baby_dob"],
    )

    baby_dob = (
        neonatal[["family_id", "infant_dob"]]
        .dropna(subset=["family_id"])
        .sort_values("infant_dob")
        .drop_duplicates("family_id", keep="first")
    )

    neonatal_registration_family_ids = set(neonatal["family_id"].dropna().unique())

    daily_completed = (
        data[data["redcap_repeat_instrument"] == DAILY_FORM]
        [["participant_id", "redcap_event_name"]]
        .dropna()
        .drop_duplicates()
    )

    prenatal_completed = (
        data[data["redcap_repeat_instrument"] == PRENATAL_FORM]
        [["participant_id", "redcap_event_name"]]
        .dropna()
        .drop_duplicates()
    )

    base = mothers.merge(enrollment_dates, on="participant_id", how="left")
    base = base.merge(postpartum_dates, on="participant_id", how="left")
    base = base.merge(baby_dob, on="family_id", how="left")

    base["delivery_reference_date"] = base["delivery_date"].fillna(base["infant_dob"])

    tracker_rows = []

    for _, row in base.iterrows():
        participant_id = row["participant_id"]
        family_id = row["family_id"]
        enrollment_date = row["enrollment_date"]
        delivery_ref = row["delivery_reference_date"]

        # Daily follow-up
        for visit_label, (event_name, offset_days) in VISITS.items():
            expected_date = (
                enrollment_date + pd.Timedelta(days=offset_days)
                if pd.notna(enrollment_date)
                else pd.NaT
            )

            deadline_date = (
                expected_date + pd.Timedelta(days=WINDOW_DAYS)
                if pd.notna(expected_date)
                else pd.NaT
            )

            completed = (
                (
                    (daily_completed["participant_id"] == participant_id)
                    & (daily_completed["redcap_event_name"] == event_name)
                )
                .any()
            )

            if completed:
                status = "Completed"
                reason = "Daily form exists"
            elif pd.isna(enrollment_date):
                status = "No enrollment date"
                reason = "Cannot calculate expected visit date"
            elif pd.notna(delivery_ref) and expected_date >= delivery_ref:
                status = "Not expected after delivery"
                reason = "Expected visit date is on or after delivery/baby DOB"
            elif expected_date > TODAY:
                status = "Upcoming"
                reason = "Expected visit date is in the future"
            elif expected_date <= TODAY <= deadline_date:
                status = "Pending"
                reason = "Expected visit date has arrived; still within follow-up window"
            else:
                status = "Late"
                reason = "Expected visit date passed and daily form is missing"

            tracker_rows.append({
                "participant_id": participant_id,
                "family_id": family_id,
                "site": row["site"],
                "form_type": "Daily Follow-up",
                "item": visit_label,
                "event_name": event_name,
                "enrollment_date": enrollment_date,
                "expected_date": expected_date,
                "deadline_date": deadline_date,
                "delivery_date": row["delivery_date"],
                "infant_dob": row["infant_dob"],
                "status": status,
                "priority": assign_priority(status),
                "reason": reason,
            })

        # Prenatal
        for prenatal_label, prenatal_event in PRENATAL_EVENTS.items():
            completed = (
                (
                    (prenatal_completed["participant_id"] == participant_id)
                    & (prenatal_completed["redcap_event_name"] == prenatal_event)
                )
                .any()
            )

            if completed:
                status = "Completed"
                reason = "Prenatal form exists"
            else:
                status = "Late"
                reason = "Prenatal form not found"

            tracker_rows.append({
                "participant_id": participant_id,
                "family_id": family_id,
                "site": row["site"],
                "form_type": "Prenatal",
                "item": prenatal_label,
                "event_name": prenatal_event,
                "enrollment_date": enrollment_date,
                "expected_date": pd.NaT,
                "deadline_date": pd.NaT,
                "delivery_date": row["delivery_date"],
                "infant_dob": row["infant_dob"],
                "status": status,
                "priority": assign_priority(status),
                "reason": reason,
            })

        # Postpartum
        postpartum_completed = participant_id in postpartum_completed_ids

        if postpartum_completed:
            status = "Completed"
            reason = "Postpartum form exists"
            expected_date = delivery_ref
            deadline_date = pd.NaT
        elif pd.notna(delivery_ref):
            expected_date = delivery_ref
            deadline_date = delivery_ref + pd.Timedelta(days=WINDOW_DAYS)

            if TODAY <= deadline_date:
                status = "Pending"
                reason = "Delivery/baby DOB exists but postpartum form is not yet submitted"
            else:
                status = "Late"
                reason = "Delivery/baby DOB exists and postpartum form is missing"
        else:
            expected_date = pd.NaT
            deadline_date = pd.NaT
            status = "Upcoming"
            reason = "No delivery date or baby DOB yet"

        tracker_rows.append({
            "participant_id": participant_id,
            "family_id": family_id,
            "site": row["site"],
            "form_type": "Postpartum",
            "item": "Postpartum Form",
            "event_name": "postpartum_arm_1",
            "enrollment_date": enrollment_date,
            "expected_date": expected_date,
            "deadline_date": deadline_date,
            "delivery_date": row["delivery_date"],
            "infant_dob": row["infant_dob"],
            "status": status,
            "priority": assign_priority(status),
            "reason": reason,
        })

        # Neonatal registration
        neonatal_completed = family_id in neonatal_registration_family_ids

        if neonatal_completed:
            status = "Completed"
            reason = "Neonatal registration form exists"
            expected_date = delivery_ref
            deadline_date = pd.NaT
        elif pd.notna(delivery_ref):
            expected_date = delivery_ref
            deadline_date = delivery_ref + pd.Timedelta(days=WINDOW_DAYS)

            if TODAY <= deadline_date:
                status = "Pending"
                reason = "Delivery/baby DOB exists but neonatal registration is not yet submitted"
            else:
                status = "Late"
                reason = "Delivery/baby DOB exists and neonatal registration is missing"
        else:
            expected_date = pd.NaT
            deadline_date = pd.NaT
            status = "Upcoming"
            reason = "No delivery date or baby DOB yet"

        tracker_rows.append({
            "participant_id": participant_id,
            "family_id": family_id,
            "site": row["site"],
            "form_type": "Neonatal Registration",
            "item": "M0 Registration",
            "event_name": "neonatal_1_m0_arm_2",
            "enrollment_date": enrollment_date,
            "expected_date": expected_date,
            "deadline_date": deadline_date,
            "delivery_date": row["delivery_date"],
            "infant_dob": row["infant_dob"],
            "status": status,
            "priority": assign_priority(status),
            "reason": reason,
        })

    tracker = pd.DataFrame(tracker_rows)

    for col in [
        "enrollment_date",
        "expected_date",
        "deadline_date",
        "delivery_date",
        "infant_dob",
    ]:
        tracker[col] = pd.to_datetime(tracker[col], errors="coerce")

    return tracker


def get_filter_values(version):
    tracker = build_tracker(version)

    site_options = sorted(tracker["site"].dropna().unique())
    form_type_options = sorted(tracker["form_type"].dropna().unique())
    item_options = sorted(tracker["item"].dropna().unique())
    status_options = [s for s in STATUS_ORDER if s in tracker["status"].unique()]
    priority_options = PRIORITY_ORDER

    return site_options, form_type_options, item_options, status_options, priority_options


# =====================================================
# DASH APP
# =====================================================

app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])
server = app.server


def kpi_card(title, value):
    return dbc.Card(
        dbc.CardBody([
            html.Div(title, className="kpi-title"),
            html.H3(value, className="kpi-value"),
        ]),
        className="kpi-card",
    )


def horizontal_status_chart(df, group_col, title, y_title):
    if df.empty:
        fig = px.bar(
            pd.DataFrame({group_col: [], "status": [], "Count": []}),
            y=group_col,
            x="Count",
            color="status",
            orientation="h",
            title=title,
        )
        fig.update_layout(height=420)
        return fig

    summary = df.groupby([group_col, "status"]).size().reset_index(name="Count")

    fig = px.bar(
        summary,
        y=group_col,
        x="Count",
        color="status",
        text="Count",
        orientation="h",
        barmode="stack",
        title=title,
        category_orders={"status": STATUS_ORDER},
    )

    fig.update_traces(textposition="inside", insidetextanchor="middle")

    fig.update_layout(
        height=420,
        margin=dict(l=120, r=30, t=50, b=40),
        xaxis_title="Number of records",
        yaxis_title=y_title,
        legend_title_text="Status",
        font=dict(size=11),
        title_font=dict(size=15),
    )

    return fig


app.layout = dbc.Container(
    [
        dcc.Location(id="url", refresh=False),

        html.Div(
            [
                html.H2("PRIMO Form & Follow-up Tracker", className="dashboard-title"),
                html.Div(id="tracker-subtitle", className="dashboard-subtitle"),
                html.Div(
                    "Tracks daily follow-up, prenatal, postpartum and neonatal registration forms.",
                    className="dashboard-subtitle",
                ),
            ],
            className="header",
        ),

        dbc.Row(
            [
                dbc.Col(
                    [
                        html.Label("Dataset Version"),
                        dcc.Dropdown(
                            id="dataset-version-filter",
                            options=[
                                {"label": v, "value": v}
                                for v in available_versions
                            ],
                            value=DEFAULT_VERSION,
                            clearable=False,
                        ),
                    ],
                    md=3,
                ),
                dbc.Col([html.Label("Site"), dcc.Dropdown(id="site-filter", multi=True, clearable=False)], md=3),
                dbc.Col([html.Label("Form Type"), dcc.Dropdown(id="form-type-filter", multi=True, clearable=False)], md=3),
                dbc.Col([html.Label("Visit / Form"), dcc.Dropdown(id="item-filter", multi=True, clearable=False)], md=3),
            ],
            className="mb-3",
        ),

        dbc.Row(
            [
                dbc.Col([html.Label("Status"), dcc.Dropdown(id="status-filter", multi=True, clearable=False)], md=3),
                dbc.Col([html.Label("Priority"), dcc.Dropdown(id="priority-filter", multi=True, clearable=False)], md=3),
            ],
            className="mb-4",
        ),

        dbc.Row(id="kpi-row", className="mb-3"),

        dbc.Row(
            [
                dbc.Col(dcc.Graph(id="status-by-form-chart"), md=6),
                dbc.Col(dcc.Graph(id="status-by-site-chart"), md=6),
            ],
            className="mb-3",
        ),

        html.Div(
            [
                html.H5("Selected Participant Follow-up / Form List"),
                html.Div(id="selection-note", className="mb-2"),

                dash_table.DataTable(
                    id="tracker-table",
                    page_size=20,
                    filter_action="native",
                    sort_action="native",
                    export_format="csv",
                    export_headers="display",
                    fixed_rows={"headers": True},
                    style_table={
                        "overflowX": "auto",
                        "overflowY": "auto",
                        "height": "520px",
                        "width": "100%",
                        "border": "1px solid #e2e8f0",
                    },
                    style_header={
                        "backgroundColor": "#0B2545",
                        "color": "white",
                        "fontWeight": "bold",
                        "fontSize": "12px",
                        "textAlign": "left",
                    },
                    style_cell={
                        "fontSize": "12px",
                        "padding": "8px",
                        "textAlign": "left",
                        "minWidth": "130px",
                        "maxWidth": "320px",
                        "whiteSpace": "normal",
                        "color": "#1e293b",
                        "backgroundColor": "white",
                    },
                ),
            ],
            className="table-card",
        ),

        html.Div(
            "PRIMO Mpox Study | Form and Follow-up Tracking Dashboard",
            className="footer",
        ),
    ],
    fluid=True,
    className="main-content",
)


@app.callback(
    Output("dataset-version-filter", "value"),
    Input("url", "search"),
)
def set_version_from_url(search):
    if not search:
        return DEFAULT_VERSION

    query = parse_qs(search.lstrip("?"))
    version = query.get("version", [DEFAULT_VERSION])[0]

    if version in available_versions:
        return version

    return DEFAULT_VERSION


@app.callback(
    Output("site-filter", "options"),
    Output("site-filter", "value"),
    Output("form-type-filter", "options"),
    Output("form-type-filter", "value"),
    Output("item-filter", "options"),
    Output("item-filter", "value"),
    Output("status-filter", "options"),
    Output("status-filter", "value"),
    Output("priority-filter", "options"),
    Output("priority-filter", "value"),
    Input("dataset-version-filter", "value"),
)
def update_filter_options(selected_version):
    site_values, form_values, item_values, status_values, priority_values = get_filter_values(selected_version)

    return (
        [{"label": s, "value": s} for s in site_values],
        site_values,
        [{"label": f, "value": f} for f in form_values],
        form_values,
        [{"label": i, "value": i} for i in item_values],
        item_values,
        [{"label": s, "value": s} for s in status_values],
        status_values,
        [{"label": p, "value": p} for p in priority_values],
        priority_values,
    )


@app.callback(
    Output("tracker-subtitle", "children"),
    Output("kpi-row", "children"),
    Output("status-by-form-chart", "figure"),
    Output("status-by-site-chart", "figure"),
    Output("tracker-table", "data"),
    Output("tracker-table", "columns"),
    Output("selection-note", "children"),
    Input("dataset-version-filter", "value"),
    Input("site-filter", "value"),
    Input("form-type-filter", "value"),
    Input("item-filter", "value"),
    Input("status-filter", "value"),
    Input("priority-filter", "value"),
)
def update_tracker(
    selected_version,
    selected_sites,
    selected_form_types,
    selected_items,
    selected_statuses,
    selected_priorities,
):
    tracker = build_tracker(selected_version)

    selected_sites = selected_sites or []
    selected_form_types = selected_form_types or []
    selected_items = selected_items or []
    selected_statuses = selected_statuses or []
    selected_priorities = selected_priorities or []

    dff = tracker[
        tracker["site"].isin(selected_sites)
        & tracker["form_type"].isin(selected_form_types)
        & tracker["item"].isin(selected_items)
        & tracker["status"].isin(selected_statuses)
        & tracker["priority"].isin(selected_priorities)
    ].copy()

    unique_mothers = dff["participant_id"].nunique()

    kpis = [
        dbc.Col(kpi_card("Unique Mothers", f"{unique_mothers:,}"), md=2),
        dbc.Col(kpi_card("Total Rows", f"{len(dff):,}"), md=2),
        dbc.Col(kpi_card("Completed", f"{(dff['status'] == 'Completed').sum():,}"), md=2),
        dbc.Col(kpi_card("Missing / Late", f"{((dff['status'] == 'Missing') | (dff['status'] == 'Late')).sum():,}"), md=2),
        dbc.Col(kpi_card("Pending", f"{(dff['status'] == 'Pending').sum():,}"), md=2),
        dbc.Col(kpi_card("Not Expected", f"{(dff['status'] == 'Not expected after delivery').sum():,}"), md=2),
    ]

    fig_form = horizontal_status_chart(dff, "form_type", "Status by Form Type", "Form Type")
    fig_site = horizontal_status_chart(dff, "site", "Status by Site", "Site")

    display_cols = [
        "participant_id",
        "family_id",
        "site",
        "form_type",
        "item",
        "enrollment_date",
        "expected_date",
        "deadline_date",
        "delivery_date",
        "infant_dob",
        "status",
        "priority",
        "reason",
    ]

    table_df = dff[display_cols].copy()

    for col in [
        "enrollment_date",
        "expected_date",
        "deadline_date",
        "delivery_date",
        "infant_dob",
    ]:
        table_df[col] = pd.to_datetime(table_df[col], errors="coerce").dt.strftime("%Y-%m-%d")
        table_df[col] = table_df[col].fillna("")

    priority_order = {"High": 1, "Medium": 2, "Low": 3}
    table_df["priority_sort"] = table_df["priority"].map(priority_order)

    table_df = (
        table_df.sort_values(["priority_sort", "site", "participant_id", "form_type", "item"])
        .drop(columns=["priority_sort"])
    )

    columns = [{"name": c.replace("_", " ").title(), "id": c} for c in table_df.columns]

    note = (
        f"Showing {len(table_df):,} selected records for "
        f"{unique_mothers:,} unique mother(s). "
        "Click Export to download this exact filtered list as CSV."
    )

    subtitle = f"Dataset version: {selected_version} | Today: {TODAY.date()}"

    return (
        subtitle,
        kpis,
        fig_form,
        fig_site,
        table_df.to_dict("records"),
        columns,
        note,
    )


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8053)
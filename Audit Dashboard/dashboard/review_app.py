
import pandas as pd


from pathlib import Path

from dash import Dash, dcc, html, dash_table, Input, Output
import dash_bootstrap_components as dbc

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent.parent    

data = pd.read_csv(
    PROJECT_DIR / "data_versions" / "2026-06-10" / "cleaned_data" / "01_master_clean_dataset_final.csv",
    low_memory=False
).copy()

data["site"] = data["family_id"].astype(str).str.extract(r"^([A-Z]+)")
data["form_raw"] = data["redcap_repeat_instrument"].fillna("Event / Non-repeating")

data["form_dashboard"] = data["form_raw"].replace({
    "formulaire_quotidien_daily_form": "Daily Form",
    "formulaire_rsum_des_tests_cliniques_des_pathognes": "Maternal Clinical Pathogen",
    "outcome_form": "Outcome Form",
    "formulaire_de_grossesse_et_de_suivi_pregnancy_and": "Prenatal Form",
    "formulaire_de_rsultat_de_grossesse_pregnancy_outco": "Postpartum Form",
    "formulaire_de_registration_nonatal_neonatal_regist": "Neonatal Registration",
    "formulaire_de_suivi_nonatal_neonatal_follow_up_for": "Neonatal Follow-up",
    "Event / Non-repeating": "Event / Non-repeating",
})

presentation_mask = (
    (data["participant_type"] == "Mother")
    &
    (data["redcap_event_name"] == "baseline_arm_1")
    &
    (data["redcap_repeat_instrument"].isna())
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
        &
        (data["redcap_repeat_instrument"].isna())
        &
        (data[cp_vars_present].notna().any(axis=1))
    )

    data.loc[
        neonatal_cp_mask,
        "form_dashboard"
    ] = "Neonatal Clinical Pathogen"


# ==================================================
# FORM GROUPS
# ==================================================

mother_forms = [
    "Presentation Form",
    "Daily Form",
    "Maternal Clinical Pathogen",
    "Outcome Form",
    "Prenatal Form",
    "Postpartum Form",
]

baby_forms = [
    "Neonatal Registration",
    "Neonatal Follow-up",
    "Neonatal Clinical Pathogen",
]

form_allowed_participant_type = {
    **{form: "Mother" for form in mother_forms},
    **{form: "Baby" for form in baby_forms},
}

arm_allowed_forms = {
    "Femme": mother_forms,
    "Bebe": baby_forms,
    "All": mother_forms + baby_forms,
}


# ==================================================
# VISIT / EVENT OPTIONS BY FORM
# ==================================================

daily_event_order = [
    "baseline_arm_1",
    "day_4_arm_1",
    "day_8_arm_1",
    "day_14_arm_1",
    "day_21_arm_1",
    "day_60_arm_1",
    "admission_to_icu_o_arm_1",
    "day_180_arm_1",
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

event_labels = {
    "baseline_arm_1": "Day 1 / Baseline",
    "day_4_arm_1": "Day 4",
    "day_8_arm_1": "Day 8",
    "day_14_arm_1": "Day 14",
    "day_21_arm_1": "Day 21",
    "day_60_arm_1": "Day 60",
    "admission_to_icu_o_arm_1": "ICU/CC",
    "day_180_arm_1": "Day 180",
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

form_event_map = {
    "Presentation Form": ["baseline_arm_1"],
    "Daily Form": daily_event_order,
    "Maternal Clinical Pathogen": ["clinical_pathogen_event_arm_1"],
    "Outcome Form": ["outcome_arm_1"],
    "Prenatal Form": prenatal_event_order,
    "Postpartum Form": ["postpartum_arm_1"],
    "Neonatal Registration": ["neonatal_1_m0_arm_2"],
    "Neonatal Follow-up": neonatal_event_order,
    "Neonatal Clinical Pathogen": neonatal_event_order,
}

event_labels.update({
    "clinical_pathogen_event_arm_1": "Clinical Pathogen Event",
    "outcome_arm_1": "Outcome",
    "postpartum_arm_1": "Postpartum",
})


# ==================================================
# PARTICIPANT ROSTER + MOTHER-BABY LINKAGE
# ==================================================

participant_base = (
    data[
        [
            "participant_id",
            "family_id",
            "site",
            "participant_type",
            "study_arm",
        ]
    ]
    .drop_duplicates()
    .dropna(subset=["participant_id"])
)

mother_ids = set(
    participant_base.loc[
        participant_base["participant_type"] == "Mother",
        "participant_id"
    ]
)

baby_family_ids = set(
    participant_base.loc[
        participant_base["participant_type"] == "Baby",
        "family_id"
    ]
)

participant_base["baby_link_status"] = "Not applicable"

participant_base.loc[
    participant_base["participant_type"] == "Mother",
    "baby_link_status"
] = participant_base.loc[
    participant_base["participant_type"] == "Mother",
    "participant_id"
].apply(
    lambda x: "Mother with baby" if x in baby_family_ids else "Mother without baby"
)

participant_base.loc[
    participant_base["participant_type"] == "Baby",
    "baby_link_status"
] = participant_base.loc[
    participant_base["participant_type"] == "Baby",
    "family_id"
].apply(
    lambda x: "Baby linked to mother" if x in mother_ids else "Baby without mother link"
)


site_options = sorted(participant_base["site"].dropna().unique())
arm_options = ["All"] + sorted(participant_base["study_arm"].dropna().unique())
ptype_options = ["All"] + sorted(participant_base["participant_type"].dropna().unique())

baby_link_options = [
    "All",
    "Mother with baby",
    "Mother without baby",
    "Baby linked to mother",
    "Baby without mother link",
]


# ==================================================
# APP
# ==================================================

app = Dash(
    __name__,
    external_stylesheets=[dbc.themes.BOOTSTRAP]
)

server = app.server

app.layout = dbc.Container(
    [
        dbc.Row(
            [
                dbc.Col(
                    [
                        html.Div("PRIMO", className="sidebar-logo"),
                        html.Div("Participant Review", className="sidebar-sublogo"),
                        html.Hr(),

                        html.H5("FILTERS", className="filter-title"),

                        html.Label("Site", className="filter-label"),
                        dcc.Dropdown(
                            id="site-filter",
                            options=[
                                {"label": s, "value": s}
                                for s in site_options
                            ],
                            value=site_options,
                            multi=True,
                            clearable=False,
                        ),

                        html.Label("Study Arm", className="filter-label"),
                        dcc.Dropdown(
                            id="arm-filter",
                            options=[
                                {"label": a, "value": a}
                                for a in arm_options
                            ],
                            value="All",
                            clearable=False,
                        ),

                        html.Label("Participant Type", className="filter-label"),
                        dcc.Dropdown(
                            id="ptype-filter",
                            options=[
                                {"label": p, "value": p}
                                for p in ptype_options
                            ],
                            value="All",
                            clearable=False,
                        ),

                        html.Label("Form to Review", className="filter-label"),
                        dcc.Dropdown(
                            id="form-review-filter",
                            clearable=False,
                        ),

                        html.Label("Visit / Event", className="filter-label"),
                        dcc.Dropdown(
                            id="event-review-filter",
                            clearable=False,
                        ),

                        html.Label("Completion Status", className="filter-label"),
                        dcc.Dropdown(
                            id="completion-status-filter",
                            options=[
                                {"label": "All eligible participants", "value": "All"},
                                {"label": "Completed selected form / visit", "value": "Completed"},
                                {"label": "Missing selected form / visit", "value": "Missing"},
                            ],
                            value="Missing",
                            clearable=False,
                        ),

                        html.Label("Mother-Baby Linkage Status", className="filter-label"),
                        dcc.Dropdown(
                            id="baby-link-filter",
                            options=[
                                {"label": b, "value": b}
                                for b in baby_link_options
                            ],
                            value="All",
                            clearable=False,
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
                                    "PRIMO Participant Form Completion Review",
                                    className="dashboard-title"
                                ),

                                html.Div(
                                    "Identify eligible participants who completed or are missing selected forms by visit/event.",
                                    className="dashboard-subtitle"
                                ),

                                html.Br(),

                                dbc.ButtonGroup(
                                    [
                                        dbc.Button(
                                            "📊 Open Clinical Dashboard",
                                            href="https://primo-clinical-dashboard.onrender.com",
                                            target="_blank",
                                            color="light",
                                            className="me-2",
                                        ),

                                        dbc.Button(
                                            "🔍 Participant Review Home",
                                            href="https://primo-participant-review.onrender.com",
                                            target="_blank",
                                            color="secondary",
                                        ),
                                    ]
                                ),
                            ],
                            className="header"
                        ),

                        dbc.Row(
                            [
                                dbc.Col(
                                    dbc.Card(
                                        dbc.CardBody([
                                            html.Div("Eligible Participants", className="kpi-title"),
                                            html.Div(id="kpi-total", className="kpi-value"),
                                        ]),
                                        className="kpi-card",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    dbc.Card(
                                        dbc.CardBody([
                                            html.Div("Completed", className="kpi-title"),
                                            html.Div(id="kpi-completed", className="kpi-value"),
                                        ]),
                                        className="kpi-card",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    dbc.Card(
                                        dbc.CardBody([
                                            html.Div("Missing", className="kpi-title"),
                                            html.Div(id="kpi-missing", className="kpi-value"),
                                        ]),
                                        className="kpi-card",
                                    ),
                                    md=3,
                                ),
                                dbc.Col(
                                    dbc.Card(
                                        dbc.CardBody([
                                            html.Div("Completion %", className="kpi-title"),
                                            html.Div(id="kpi-percent", className="kpi-value"),
                                        ]),
                                        className="kpi-card",
                                    ),
                                    md=3,
                                ),
                            ],
                            className="mb-3",
                        ),

                        dbc.Alert(
                            id="eligibility-note",
                            color="info",
                            className="mb-3"
                        ),

                        html.H5("Participant Review List"),

                        dash_table.DataTable(
                            id="participant-review-table",
                            page_size=25,
                            filter_action="native",
                            sort_action="native",
                            export_format="csv",
                            style_table={
                                "overflowX": "auto",
                                "maxHeight": "650px",
                                "overflowY": "auto",
                            },
                            style_header={
                                "backgroundColor": "#0B2545",
                                "color": "white",
                                "fontWeight": "bold",
                            },
                            style_cell={
                                "fontSize": "12px",
                                "padding": "6px",
                                "textAlign": "left",
                            },
                            style_data_conditional=[
                                {
                                    "if": {
                                        "filter_query": "{form_status} = Missing",
                                        "column_id": "form_status",
                                    },
                                    "color": "#B91C1C",
                                    "fontWeight": "bold",
                                },
                                {
                                    "if": {
                                        "filter_query": "{form_status} = Completed",
                                        "column_id": "form_status",
                                    },
                                    "color": "#047857",
                                    "fontWeight": "bold",
                                },
                            ],
                        ),

                        html.Div(
                            "PRIMO Mpox Study | Participant Review App",
                            className="footer"
                        ),
                    ],
                    width=10,
                    className="main-content",
                ),
            ]
        )
    ],
    fluid=True,
    className="dashboard-container"
)


@app.callback(
    Output("form-review-filter", "options"),
    Output("form-review-filter", "value"),
    Input("arm-filter", "value"),
    Input("form-review-filter", "value"),
)
def update_form_options(selected_arm, current_form):

    allowed_forms = arm_allowed_forms.get(
        selected_arm,
        mother_forms + baby_forms
    )

    options = [
        {"label": f, "value": f}
        for f in allowed_forms
    ]

    if current_form not in allowed_forms:
        current_form = allowed_forms[0]

    return options, current_form


@app.callback(
    Output("event-review-filter", "options"),
    Output("event-review-filter", "value"),
    Input("form-review-filter", "value"),
    Input("event-review-filter", "value"),
)
def update_event_options(selected_form, current_event):

    allowed_events = form_event_map.get(selected_form, [])

    options = [
        {
            "label": event_labels.get(event, event),
            "value": event
        }
        for event in allowed_events
    ]

    if not allowed_events:
        return [], None

    if current_event not in allowed_events:
        current_event = allowed_events[0]

    return options, current_event


@app.callback(
    Output("participant-review-table", "data"),
    Output("participant-review-table", "columns"),
    Output("kpi-total", "children"),
    Output("kpi-completed", "children"),
    Output("kpi-missing", "children"),
    Output("kpi-percent", "children"),
    Output("eligibility-note", "children"),
    Input("site-filter", "value"),
    Input("arm-filter", "value"),
    Input("ptype-filter", "value"),
    Input("form-review-filter", "value"),
    Input("event-review-filter", "value"),
    Input("completion-status-filter", "value"),
    Input("baby-link-filter", "value"),
)
def update_review(
    selected_sites,
    selected_arm,
    selected_ptype,
    selected_form,
    selected_event,
    completion_status,
    baby_link_status,
):

    if selected_form is None or selected_event is None:
        return [], [], "0", "0", "0", "0%", "Please select a form and visit/event."

    required_type = form_allowed_participant_type[selected_form]

    review = participant_base[
        participant_base["site"].isin(selected_sites)
    ].copy()

    if selected_arm != "All":
        review = review[
            review["study_arm"] == selected_arm
        ]

    if selected_ptype != "All":
        review = review[
            review["participant_type"] == selected_ptype
        ]

    if baby_link_status != "All":
        review = review[
            review["baby_link_status"] == baby_link_status
        ]

    review = review[
        review["participant_type"] == required_type
    ]

    completed_ids = (
        data[
            (data["form_dashboard"] == selected_form)
            &
            (data["redcap_event_name"] == selected_event)
        ]["participant_id"]
        .dropna()
        .unique()
    )

    review["form_reviewed"] = selected_form
    review["visit_reviewed"] = event_labels.get(selected_event, selected_event)
    review["eligible_for_form"] = "Yes"

    review["form_status"] = review["participant_id"].isin(completed_ids)

    review["form_status"] = review["form_status"].map({
        True: "Completed",
        False: "Missing"
    })

    total_n = len(review)
    completed_n = (review["form_status"] == "Completed").sum()
    missing_n = (review["form_status"] == "Missing").sum()

    completion_pct = (
        round((completed_n / total_n) * 100, 1)
        if total_n > 0
        else 0
    )

    if completion_status != "All":
        review = review[
            review["form_status"] == completion_status
        ]

    review = review[
        [
            "participant_id",
            "family_id",
            "site",
            "study_arm",
            "participant_type",
            "baby_link_status",
            "form_reviewed",
            "visit_reviewed",
            "eligible_for_form",
            "form_status",
        ]
    ].sort_values(
        ["form_status", "site", "participant_id"]
    )

    columns = [
        {"name": c, "id": c}
        for c in review.columns
    ]

    eligibility_note = (
        f"{selected_form} at {event_labels.get(selected_event, selected_event)} "
        f"is expected only for {required_type} participants. "
        f"Participants outside this group are excluded from missing counts."
    )

    return (
        review.to_dict("records"),
        columns,
        f"{total_n:,}",
        f"{completed_n:,}",
        f"{missing_n:,}",
        f"{completion_pct}%",
        eligibility_note,
    )


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=8051)
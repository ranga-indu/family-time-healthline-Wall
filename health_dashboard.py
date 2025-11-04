# health_dashboard.py
import pandas as pd
import glob
import os
from dash import Dash, dcc, html, Input, Output
import plotly.express as px

# --- Config: adjust this path if your CSVs are somewhere else ---
# Original path in your snippet looked like: "/home/sindhu/bigdata/output/health.csv/*.csv"
# If your CSVs are directly inside a folder, point to that folder, e.g. "/home/sindhu/bigdata/output/health/*.csv"
CSV_GLOB_PATH = "/home/sindhu/bigdata/output/health.csv/*.csv"

# --- Load Data (robust handling) ---
all_files = glob.glob(CSV_GLOB_PATH)

if not all_files:
    # If no files found, create a small sample dataframe so the app still runs.
    # Replace this behaviour if you prefer an explicit FileNotFoundError instead.
    print(f"Warning: no CSV files found at {CSV_GLOB_PATH}. Using sample data.")
    sample = {
        "Family_ID": [1, 1, 2, 2, 3],
        "Member_ID": [101, 102, 201, 202, 301],
        "Risk_Level": ["Low", "High", "Medium", "Low", "High"],
        "Wellness_Score": [78, 55, 66, 88, 52],
        "Composite_Score": [0.78, 0.55, 0.66, 0.88, 0.52],
        "Timestamp": pd.date_range(end=pd.Timestamp.now(), periods=5).astype(str)
    }
    df = pd.DataFrame(sample)
else:
    # Read and concatenate CSV files
    df_list = []
    for f in all_files:
        try:
            df_list.append(pd.read_csv(f))
        except Exception as e:
            print(f"Skipped file {f} due to read error: {e}")
    if not df_list:
        raise FileNotFoundError(f"No readable CSV files found in {CSV_GLOB_PATH}")
    df = pd.concat(df_list, ignore_index=True)

# --- Ensure expected columns exist (create fallbacks if necessary) ---
if "Risk_Level" not in df.columns:
    df["Risk_Level"] = "Unknown"
if "Family_ID" not in df.columns:
    # try to infer from Member_ID if present
    if "Member_ID" in df.columns:
        df["Family_ID"] = df["Member_ID"].floordiv(100)  # naive grouping
    else:
        df["Family_ID"] = 0
if "Wellness_Score" not in df.columns:
    # create a dummy wellness score from numeric columns if possible
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    if numeric_cols:
        df["Wellness_Score"] = df[numeric_cols].iloc[:, 0]
    else:
        df["Wellness_Score"] = 50
if "Composite_Score" not in df.columns:
    df["Composite_Score"] = df["Wellness_Score"] / 100.0
if "Timestamp" in df.columns:
    # try to parse timestamps
    try:
        df["Timestamp"] = pd.to_datetime(df["Timestamp"])
    except Exception:
        # leave as-is if parse fails
        pass

# --- Initialize App ---
app = Dash(__name__, title="Family Health Super Dashboard")
server = app.server

# --- Dropdown Options ---
risk_options = [{"label": str(r), "value": r} for r in sorted(df["Risk_Level"].astype(str).unique())]
family_options = [{"label": f"Family {fid}", "value": fid} for fid in sorted(df["Family_ID"].unique())]

# --- Layout ---
app.layout = html.Div(
    style={
        "backgroundColor": "#0B0C10",
        "color": "#C5C6C7",
        "fontFamily": "Arial, sans-serif",
        "padding": "20px",
        "minHeight": "100vh"
    },
    children=[
        html.H1(
            "🏥 Family Health Analytics Dashboard",
            style={"textAlign": "center", "color": "#66FCF1", "marginBottom": "30px"}
        ),

        html.Div(
            style={"display": "flex", "gap": "20px", "flexWrap": "wrap", "marginBottom": "20px"},
            children=[
                html.Div(
                    style={"flex": "1 1 300px", "minWidth": "220px"},
                    children=[
                        html.Label("Select Risk Level:", style={"fontWeight": "bold"}),
                        dcc.Dropdown(
                            id="risk_filter",
                            options=risk_options,
                            placeholder="Filter by Risk Level",
                            multi=True,
                            value=[]
                        ),
                    ],
                ),

                html.Div(
                    style={"flex": "1 1 300px", "minWidth": "220px"},
                    children=[
                        html.Label("Select Family:", style={"fontWeight": "bold"}),
                        dcc.Dropdown(
                            id="family_filter",
                            options=family_options,
                            placeholder="Filter by Family",
                            multi=True,
                            value=[]
                        ),
                    ],
                ),

                html.Div(
                    style={"flex": "0 1 160px", "minWidth": "140px"},
                    children=[
                        html.Label("Show points on line:", style={"fontWeight": "bold"}),
                        dcc.Checklist(
                            id="show_points",
                            options=[{"label": "Show Points", "value": "show"}],
                            value=[]
                        ),
                    ],
                ),
            ]
        ),

        # Graph grid
        html.Div(
            style={"display": "grid", "gridTemplateColumns": "repeat(auto-fit, minmax(350px, 1fr))", "gap": "20px"},
            children=[
                html.Div(dcc.Graph(id="wellness_time"), style={"background": "#1F2833", "padding": "10px", "borderRadius": "8px"}),
                html.Div(dcc.Graph(id="risk_count"), style={"background": "#1F2833", "padding": "10px", "borderRadius": "8px"}),
                html.Div(dcc.Graph(id="composite_dist"), style={"background": "#1F2833", "padding": "10px", "borderRadius": "8px"}),
                html.Div(dcc.Graph(id="family_summary"), style={"background": "#1F2833", "padding": "10px", "borderRadius": "8px"}),
            ]
        ),

        html.Div(style={"height": "30px"}),  # spacer

        html.Div(
            children=[
                html.Small("Tip: If your CSVs are not detected, update CSV_GLOB_PATH at the top of this file.", style={"color": "#9AA2A6"})
            ],
            style={"textAlign": "center"}
        )
    ]
)


# --- Callback: update plots based on filters ---
@app.callback(
    Output("wellness_time", "figure"),
    Output("risk_count", "figure"),
    Output("composite_dist", "figure"),
    Output("family_summary", "figure"),
    Input("risk_filter", "value"),
    Input("family_filter", "value"),
    Input("show_points", "value"),
)
def update_charts(selected_risks, selected_families, show_points):
    # Start with full dataframe
    dff = df.copy()

    # Filter by risk if selected
    if selected_risks:
        dff = dff[dff["Risk_Level"].astype(str).isin(selected_risks)]

    # Filter by family if selected
    if selected_families:
        # family ids may be int or str; coerce to string compare if needed
        try:
            dff = dff[dff["Family_ID"].isin(selected_families)]
        except Exception:
            dff = dff[dff["Family_ID"].astype(str).isin([str(x) for x in selected_families])]

    # --- Wellness over time (if Timestamp exists) ---
    if "Timestamp" in dff.columns and pd.api.types.is_datetime64_any_dtype(dff["Timestamp"]):
        wellness_fig = px.line(
            dff.sort_values("Timestamp"),
            x="Timestamp",
            y="Wellness_Score",
            color="Family_ID",
            markers=("show" in show_points),
            title="Wellness Score Over Time"
        )
    else:
        # fallback: show distribution of wellness scores
        wellness_fig = px.histogram(
            dff,
            x="Wellness_Score",
            nbins=20,
            title="Wellness Score Distribution"
        )

    # --- Risk level counts ---
    risk_count = dff["Risk_Level"].astype(str).value_counts().reset_index()
    risk_count.columns = ["Risk_Level", "Count"]
    risk_fig = px.bar(risk_count, x="Risk_Level", y="Count", title="Count by Risk Level")

    # --- Composite score distribution ---
    composite_fig = px.histogram(
        dff,
        x="Composite_Score",
        nbins=25,
        title="Composite Score Distribution",
        marginal="box"  # show boxplot as marginal
    )

    # --- Family summary: average wellness per family (top 10) ---
    fam_summary = dff.groupby("Family_ID", as_index=False)["Wellness_Score"].mean().sort_values("Wellness_Score", ascending=False)
    fam_summary.columns = ["Family_ID", "Avg_Wellness"]
    # if too many families, show top 10
    if len(fam_summary) > 10:
        fam_summary = fam_summary.head(10)
    family_fig = px.bar(
        fam_summary,
        x="Family_ID",
        y="Avg_Wellness",
        title="Average Wellness Score by Family (top 10 if many)",
        text="Avg_Wellness"
    )

    # styling: set template & layout common properties (optional)
    for fig in (wellness_fig, risk_fig, composite_fig, family_fig):
        fig.update_layout(
            plot_bgcolor="#0B0C10",
            paper_bgcolor="#0B0C10",
            font_color="#C5C6C7",
            margin=dict(l=20, r=20, t=40, b=20)
        )

    return wellness_fig, risk_fig, composite_fig, family_fig


# --- Run App ---
if __name__ == "__main__":
    app.run(debug=True, port=8050)


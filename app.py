"""
app.py
-------
Phase 6. The frontend, tying every earlier phase into one page:

  - "Ask a question"  -> Phase 2-3 (NL to SQL, guardrailed, explained)
  - "Predict a rating" -> Phase 4 (classifier + a live, per-prediction SHAP explanation)
  - "Eval results"    -> Phase 5 (proof this actually works, not just a promise)

VISUAL DESIGN NOTE: this is styled with an original palette and type system
(charcoal / cream / vermillion / turmeric, Baloo 2 + Inter) inspired by
Bengaluru food culture and named after real ingredients (turmeric, curry
leaf) -- not a copy of any specific food-delivery app's logo or exact brand
colors. Trademarked logos/wordmarks are deliberately avoided; general
color/layout conventions in the food-app genre aren't ownable IP the way a
logo is.

Run:
    streamlit run app.py

The "Ask" tab needs ANTHROPIC_API_KEY set in your environment. The other two
tabs work with no API key at all -- they're pure local model/data, nothing
calls out to an LLM.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, "src")

import duckdb
import joblib
import numpy as np
import pandas as pd
import shap
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from model_utils import RareCategoryBucketer  # noqa: F401 -- needed so joblib can resolve the pickled bucketer

st.set_page_config(page_title="Namma Food Data", page_icon="🍛", layout="wide")

DB_PATH = "zomato.duckdb"
MODELS_DIR = Path("models")

# ============================================================================
# THEME
# ============================================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Baloo+2:wght@600;700;800&family=Inter:wght@400;500;600&display=swap');

:root {
    --charcoal: #241C1A;
    --cream: #FBF3E7;
    --cream-deep: #F3E4CE;
    --vermillion: #E1481C;
    --turmeric: #E8A93D;
    --ink-soft: #6B5A4F;
    --hairline: rgba(36,28,26,0.12);
}

html, body, [class*="css"] { font-family: 'Inter', sans-serif; color: var(--charcoal); }
.stApp { background-color: var(--cream); }

.namma-header {
    background: var(--charcoal);
    margin: -1rem -1rem 1.5rem -1rem;
    padding: 1.6rem 2rem;
    border-bottom: 4px solid var(--vermillion);
}
.namma-header h1 {
    font-family: 'Baloo 2', sans-serif;
    font-weight: 800;
    font-size: 2.1rem;
    color: var(--cream);
    margin: 0;
    letter-spacing: 0.01em;
}
.namma-header p {
    font-family: 'Inter', sans-serif;
    color: var(--turmeric);
    margin: 0.2rem 0 0 0;
    font-size: 0.95rem;
    font-weight: 500;
}

.stTabs [data-baseweb="tab-list"] {
    gap: 6px;
    background: var(--cream-deep);
    padding: 6px;
    border-radius: 999px;
    width: fit-content;
    overflow: hidden;
}
.stTabs [data-baseweb="tab"] {
    font-family: 'Baloo 2', sans-serif;
    font-weight: 700;
    border-radius: 999px;
    padding: 6px 20px;
    color: var(--ink-soft);
}
.stTabs [aria-selected="true"] {
    background: var(--vermillion) !important;
    color: var(--cream) !important;
}

.namma-card {
    background: white;
    border: 1px solid var(--hairline);
    border-radius: 14px;
    padding: 1.25rem 1.5rem;
    margin: 0.75rem 0;
}

.receipt-card {
    background: white;
    border: 1px dashed var(--ink-soft);
    border-radius: 4px;
    padding: 1.5rem;
    margin: 1rem 0;
    position: relative;
}
.receipt-card::before {
    content: "PREDICTION SLIP";
    font-family: 'Baloo 2', sans-serif;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.15em;
    color: var(--ink-soft);
}
.receipt-number {
    font-family: 'Baloo 2', sans-serif;
    font-weight: 800;
    font-size: 3rem;
    color: var(--vermillion);
    line-height: 1.1;
    margin: 0.3rem 0;
}
.receipt-verdict {
    font-family: 'Inter', sans-serif;
    font-weight: 600;
    font-size: 0.95rem;
    color: var(--charcoal);
    margin-bottom: 0.75rem;
}

.tag-chip {
    display: inline-block;
    font-family: 'Inter', sans-serif;
    font-weight: 600;
    font-size: 0.82rem;
    padding: 4px 12px;
    border-radius: 999px;
    margin: 3px 4px 3px 0;
}
.tag-chip.toward { background: rgba(225,72,28,0.12); color: var(--vermillion); }
.tag-chip.away { background: rgba(107,90,79,0.14); color: var(--ink-soft); }

.namma-eyebrow {
    font-family: 'Baloo 2', sans-serif;
    font-weight: 700;
    font-size: 0.78rem;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--turmeric);
    margin-bottom: 0.2rem;
}

/* markdown tables (used by the Eval results tab) */
table { border-collapse: collapse; width: 100%; }
th {
    background: var(--cream-deep);
    font-family: 'Baloo 2', sans-serif;
    text-align: left;
    padding: 8px 14px;
    border-bottom: 2px solid var(--vermillion);
}
td {
    padding: 8px 14px;
    border-bottom: 1px solid var(--hairline);
    font-family: 'Inter', sans-serif;
}

/* native Streamlit alert boxes, retheme to match the palette instead of stock yellow */
div[data-testid="stAlert"] {
    border-radius: 10px;
    font-family: 'Inter', sans-serif;
    border: 1px solid var(--hairline);
}
</style>

<div class="namma-header">
    <h1>&#127836; Namma Food Data</h1>
    <p>Bengaluru restaurants, asked in plain English</p>
</div>
""", unsafe_allow_html=True)

tab_dashboard, tab_ask, tab_predict, tab_eval = st.tabs(
    ["Dashboard", "Ask a question", "Predict a rating", "Eval results"]
)

# Shared Plotly theme so every chart matches the app's palette instead of
# Plotly's default blue -- this is set once and reused.
CHART_COLORS = ["#E1481C", "#E8A93D", "#6B5A4F", "#241C1A", "#B5602A"]


def style_fig(fig, height=360):
    fig.update_layout(
        paper_bgcolor="#FBF3E7", plot_bgcolor="#FBF3E7",
        font_family="Inter", font_color="#241C1A",
        margin=dict(l=10, r=10, t=30, b=10), height=height,
        showlegend=False,
    )
    fig.update_xaxes(gridcolor="rgba(36,28,26,0.08)")
    fig.update_yaxes(gridcolor="rgba(36,28,26,0.08)")
    return fig


# ==================== TAB 0: Dashboard (Plotly) ====================
with tab_dashboard:
    st.markdown('<div class="namma-eyebrow">Bengaluru restaurants at a glance</div>', unsafe_allow_html=True)

    con = duckdb.connect(DB_PATH, read_only=True)

    kpis = con.execute("""
        SELECT COUNT(*) AS n, ROUND(AVG(rating),2) AS avg_rating,
               ROUND(AVG(cost_for_two),0) AS avg_cost,
               ROUND(100.0*SUM(CASE WHEN online_order THEN 1 ELSE 0 END)/COUNT(*),1) AS pct_online
        FROM restaurants
    """).fetchdf().iloc[0]

    k1, k2, k3, k4 = st.columns(4)
    for col, label, value in zip(
        [k1, k2, k3, k4],
        ["Restaurants", "Avg rating", "Avg cost for two", "Accept online orders"],
        [f"{int(kpis['n']):,}", f"{kpis['avg_rating']:.2f}", f"₹{int(kpis['avg_cost']):,}", f"{kpis['pct_online']:.0f}%"],
    ):
        col.markdown(f"""
        <div class="namma-card" style="text-align:center; padding:1rem;">
            <div style="font-family:'Baloo 2',sans-serif; font-weight:800; font-size:1.6rem; color:var(--vermillion);">{value}</div>
            <div style="font-size:0.78rem; color:var(--ink-soft); text-transform:uppercase; letter-spacing:0.05em;">{label}</div>
        </div>
        """, unsafe_allow_html=True)

    st.write("")
    c1, c2 = st.columns(2)

    with c1:
        st.markdown("**Rating distribution**")
        rating_dist = con.execute("SELECT rating FROM restaurants WHERE rating IS NOT NULL").fetchdf()
        fig = px.histogram(rating_dist, x="rating", nbins=30, color_discrete_sequence=[CHART_COLORS[0]])
        st.plotly_chart(style_fig(fig), use_container_width=True)

        st.markdown("**Top 10 locations by restaurant count**")
        top_locations = con.execute(
            "SELECT location, COUNT(*) AS n FROM restaurants GROUP BY location ORDER BY n DESC LIMIT 10"
        ).fetchdf().sort_values("n")
        fig = px.bar(top_locations, x="n", y="location", orientation="h", color_discrete_sequence=[CHART_COLORS[0]])
        st.plotly_chart(style_fig(fig), use_container_width=True)

    with c2:
        st.markdown("**Top locations by average rating** (min. 50 restaurants)")
        avg_rating_by_loc = con.execute("""
            SELECT location, ROUND(AVG(rating),2) AS avg_rating FROM restaurants
            WHERE rating IS NOT NULL GROUP BY location HAVING COUNT(*) >= 50
            ORDER BY avg_rating DESC LIMIT 10
        """).fetchdf().sort_values("avg_rating")
        fig = px.bar(avg_rating_by_loc, x="avg_rating", y="location", orientation="h",
                     color_discrete_sequence=[CHART_COLORS[1]])
        st.plotly_chart(style_fig(fig), use_container_width=True)

        st.markdown("**Top 10 cuisines by restaurant count**")
        top_cuisines = con.execute(
            "SELECT cuisine, COUNT(*) AS n FROM restaurant_cuisines GROUP BY cuisine ORDER BY n DESC LIMIT 10"
        ).fetchdf().sort_values("n")
        fig = px.bar(top_cuisines, x="n", y="cuisine", orientation="h", color_discrete_sequence=[CHART_COLORS[2]])
        st.plotly_chart(style_fig(fig), use_container_width=True)

    st.markdown("**Cost vs. rating**")
    scatter = con.execute("""
        SELECT cost_for_two, rating, book_table FROM restaurants
        WHERE cost_for_two IS NOT NULL AND rating IS NOT NULL
    """).fetchdf()
    scatter["Table booking"] = scatter["book_table"].map({True: "Yes", False: "No"})
    fig = px.scatter(scatter, x="cost_for_two", y="rating", color="Table booking",
                      color_discrete_sequence=[CHART_COLORS[1], CHART_COLORS[3]], opacity=0.35)
    fig = style_fig(fig, height=420)
    fig.update_layout(showlegend=True)
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Each point is one restaurant. Table-booking restaurants (turmeric) skew toward higher cost and rating — "
               "matches what the Phase 4 classifier's SHAP explanation found independently.")

    con.close()

# ==================== TAB 1: Ask a question (NL -> SQL) ====================
with tab_ask:
    st.markdown('<div class="namma-eyebrow">Natural language, real SQL</div>', unsafe_allow_html=True)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        st.warning(
            "Set ANTHROPIC_API_KEY in your environment to use this tab "
            "(e.g. `$env:ANTHROPIC_API_KEY=\"sk-ant-...\"` in PowerShell, then restart `streamlit run app.py`). "
            "The other two tabs work without it."
        )
    else:
        question = st.text_input("Your question", placeholder="top rated restaurants in Indiranagar")
        if st.button("Ask", type="primary") and question:
            with st.spinner("Thinking..."):
                try:
                    from nl_to_sql import ask
                    result = ask(question)
                except Exception as e:
                    st.error(f"Something went wrong calling the model: {e}")
                    result = None

            if result is not None:
                if not result["answerable"]:
                    st.info("This isn't something the data can answer — try asking about "
                            "restaurant ratings, cost, location, or cuisine in Bengaluru.")
                elif result["blocked"]:
                    st.error(f"Blocked by the safety guardrail: {result['block_reason']}")
                else:
                    with st.container(border=True):
                        with st.expander("Generated SQL"):
                            st.code(result["safe_sql"], language="sql")
                        st.dataframe(result["result"], use_container_width=True)
                        st.markdown(f"**{result['explanation']}**")

# ==================== TAB 2: Predict a rating (classifier) ====================
with tab_predict:
    st.markdown('<div class="namma-eyebrow">Phase 4 classifier, live</div>', unsafe_allow_html=True)
    st.caption("Predicts rating > 4.0, using the RandomForest classifier trained in Phase 4.")

    model_path = MODELS_DIR / "classifier_pipeline.joblib"
    bucketer_path = MODELS_DIR / "category_bucketer.joblib"

    if not model_path.exists() or not bucketer_path.exists():
        st.warning("Model files not found in `models/` — run `python src/train_classifier.py` first.")
    else:
        pipe = joblib.load(model_path)
        bucketer = joblib.load(bucketer_path)

        con = duckdb.connect(DB_PATH, read_only=True)
        locations = con.execute("SELECT DISTINCT location FROM restaurants ORDER BY location").fetchdf()["location"].tolist()
        rest_types = con.execute(
            "SELECT rest_type, COUNT(*) n FROM restaurants WHERE rest_type IS NOT NULL "
            "GROUP BY rest_type ORDER BY n DESC LIMIT 25"
        ).fetchdf()["rest_type"].tolist()
        listed_types = con.execute(
            "SELECT listed_in_type, COUNT(*) n FROM restaurants WHERE listed_in_type IS NOT NULL "
            "GROUP BY listed_in_type ORDER BY n DESC LIMIT 15"
        ).fetchdf()["listed_in_type"].tolist()
        con.close()

        col1, col2 = st.columns(2)
        with col1:
            location = st.selectbox("Location", locations, index=locations.index("Indiranagar") if "Indiranagar" in locations else 0)
            rest_type = st.selectbox("Restaurant type", rest_types)
            listed_in_type = st.selectbox("Listed as", listed_types)
            cost_for_two = st.slider("Cost for two (INR)", 100, 3000, 600, step=50)
        with col2:
            votes = st.slider("Expected votes", 0, 2000, 100, step=10)
            cuisine_count = st.slider("Number of cuisines offered", 1, 8, 2)
            online_order = st.checkbox("Accepts online orders", value=True)
            book_table = st.checkbox("Accepts table bookings", value=False)

        if st.button("Predict", type="primary"):
            row = pd.DataFrame([{
                "cost_for_two": cost_for_two, "votes": votes, "cuisine_count": cuisine_count,
                "online_order": float(online_order), "book_table": float(book_table),
                "location": location, "rest_type": rest_type, "listed_in_type": listed_in_type,
            }])
            row_b = bucketer.transform(row)
            feature_cols = ["cost_for_two", "votes", "cuisine_count", "online_order", "book_table",
                             "location_b", "rest_type_b", "listed_in_type_b"]
            row_b = row_b[feature_cols]

            proba = pipe.predict_proba(row_b)[0][1]

            rf = pipe.named_steps["clf"]
            prep = pipe.named_steps["prep"]
            feat_names = [f.replace("num__", "").replace("cat__", "") for f in prep.get_feature_names_out()]
            transformed = prep.transform(row_b)
            explainer = shap.TreeExplainer(rf)
            sv = np.array(explainer.shap_values(transformed))
            sv_pos = sv[..., 1][0] if sv.ndim == 3 else sv[1][0]
            top_idx = np.argsort(np.abs(sv_pos))[::-1][:5]

            verdict = "Likely to be highly rated" if proba >= 0.5 else "Not likely to be highly rated"
            chips_html = ""
            for i in top_idx:
                cls = "toward" if sv_pos[i] > 0 else "away"
                arrow = "&uarr;" if sv_pos[i] > 0 else "&darr;"
                chips_html += f'<span class="tag-chip {cls}">{arrow} {feat_names[i]}</span>'

            st.markdown(f"""
            <div class="receipt-card">
                <div class="receipt-number">{proba:.0%}</div>
                <div class="receipt-verdict">{verdict}</div>
                <div style="font-size:0.75rem; letter-spacing:0.08em; text-transform:uppercase; color:var(--ink-soft); margin-bottom:6px;">
                    Top factors behind this prediction
                </div>
                {chips_html}
            </div>
            """, unsafe_allow_html=True)

# ==================== TAB 3: Eval results ====================
with tab_eval:
    st.markdown('<div class="namma-eyebrow">Phase 5 proof, not a promise</div>', unsafe_allow_html=True)
    eval_report_path = Path("eval/eval_report.md")
    if eval_report_path.exists():
        with st.container(border=True):
            st.markdown(eval_report_path.read_text())
        st.caption(
            "This is from the harness self-test (a mock LLM with known injected mistakes, used to "
            "prove the scoring logic itself is correct). Run `python eval/eval_runner.py --live` with "
            "your own API key, then reload this tab, to see a real score against the live model."
        )
    else:
        st.warning("eval/eval_report.md not found — run `python eval/eval_runner.py` first.")

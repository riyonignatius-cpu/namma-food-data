"""
app.py
-------
Phase 6. The frontend, tying every earlier phase into one page:

  - "Ask a question"  -> Phase 2-3 (NL to SQL, guardrailed, explained)
  - "Predict a rating" -> Phase 4 (classifier + a live, per-prediction SHAP explanation)
  - "Eval results"    -> Phase 5 (proof this actually works, not just a promise)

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
from model_utils import RareCategoryBucketer  # noqa: F401 -- needed so joblib can resolve the pickled bucketer

st.set_page_config(page_title="Namma Food Data", page_icon="🍛", layout="wide")
st.title("🍛 Namma Food Data")
st.caption("Ask questions about Bengaluru restaurants in plain English, or predict whether one would be highly rated.")

DB_PATH = "zomato.duckdb"
MODELS_DIR = Path("models")

tab_ask, tab_predict, tab_eval = st.tabs(["Ask a question", "Predict a rating", "Eval results"])

# ==================== TAB 1: Ask a question (NL -> SQL) ====================
with tab_ask:
    st.subheader("Ask a question about Bengaluru restaurants")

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
                    with st.expander("Generated SQL"):
                        st.code(result["safe_sql"], language="sql")
                    st.dataframe(result["result"], use_container_width=True)
                    st.markdown(f"**{result['explanation']}**")

# ==================== TAB 2: Predict a rating (classifier) ====================
with tab_predict:
    st.subheader("Would a restaurant like this be highly rated?")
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

            c1, c2 = st.columns([1, 2])
            with c1:
                st.metric("Probability of being highly rated", f"{proba:.0%}")
                if proba >= 0.5:
                    st.success("Likely to be highly rated.")
                else:
                    st.info("Not likely to be highly rated based on these inputs.")

            with c2:
                # Live, per-prediction SHAP explanation -- not just the
                # static global plot from Phase 4, but WHY this specific
                # input got this specific prediction.
                rf = pipe.named_steps["clf"]
                prep = pipe.named_steps["prep"]
                feat_names = [f.replace("num__", "").replace("cat__", "") for f in prep.get_feature_names_out()]
                transformed = prep.transform(row_b)
                explainer = shap.TreeExplainer(rf)
                sv = np.array(explainer.shap_values(transformed))
                sv_pos = sv[..., 1][0] if sv.ndim == 3 else sv[1][0]

                top_idx = np.argsort(np.abs(sv_pos))[::-1][:5]
                explain_df = pd.DataFrame({
                    "Feature": [feat_names[i] for i in top_idx],
                    "Effect": [sv_pos[i] for i in top_idx],
                })
                explain_df["Direction"] = explain_df["Effect"].apply(
                    lambda v: "pushes toward highly rated" if v > 0 else "pushes away from highly rated"
                )
                st.write("**Top factors behind this specific prediction:**")
                st.dataframe(explain_df[["Feature", "Direction"]], hide_index=True, use_container_width=True)

# ==================== TAB 3: Eval results ====================
with tab_eval:
    st.subheader("How well does the pipeline actually perform?")
    eval_report_path = Path("eval/eval_report.md")
    if eval_report_path.exists():
        st.markdown(eval_report_path.read_text())
        st.caption(
            "This is from the harness self-test (a mock LLM with known injected mistakes, used to "
            "prove the scoring logic itself is correct). Run `python eval/eval_runner.py --live` with "
            "your own API key, then reload this tab, to see a real score against the live model."
        )
    else:
        st.warning("eval/eval_report.md not found — run `python eval/eval_runner.py` first.")

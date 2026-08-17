"""
backend/main.py
-----------------
FastAPI layer over the SAME tested modules from Phases 2-5 -- nothing here
reimplements the SQL guardrails, the classifier, or the eval logic. This
file only adapts existing, already-verified functions into HTTP endpoints
for the React frontend to call.

Run (from the project root, not from inside backend/):
    uvicorn backend.main:app --reload --port 8000
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, "src")

import duckdb
import joblib
import numpy as np
import pandas as pd
import shap
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from model_utils import RareCategoryBucketer  # noqa: F401 -- needed so joblib can resolve the pickled bucketer

DB_PATH = "zomato.duckdb"
MODELS_DIR = Path("models")
EVAL_REPORT_PATH = Path("eval/eval_report.md")

app = FastAPI(title="Namma Food Data API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_pipe = None
_bucketer = None


def get_model():
    global _pipe, _bucketer
    if _pipe is None:
        _pipe = joblib.load(MODELS_DIR / "classifier_pipeline.joblib")
        _bucketer = joblib.load(MODELS_DIR / "category_bucketer.joblib")
    return _pipe, _bucketer


# ==================== Dashboard ====================
@app.get("/api/dashboard")
def dashboard():
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        kpis = con.execute("""
            SELECT COUNT(*) AS n, ROUND(AVG(rating),2) AS avg_rating,
                   ROUND(AVG(cost_for_two),0) AS avg_cost,
                   ROUND(100.0*SUM(CASE WHEN online_order THEN 1 ELSE 0 END)/COUNT(*),1) AS pct_online
            FROM restaurants
        """).fetchdf().iloc[0].to_dict()

        rating_bins = con.execute("""
            SELECT ROUND(rating*2)/2 AS bucket, COUNT(*) AS n
            FROM restaurants WHERE rating IS NOT NULL
            GROUP BY bucket ORDER BY bucket
        """).fetchdf().to_dict("records")

        top_locations = con.execute("""
            SELECT location, COUNT(*) AS n FROM restaurants
            GROUP BY location ORDER BY n DESC LIMIT 10
        """).fetchdf().to_dict("records")

        avg_rating_by_location = con.execute("""
            SELECT location, ROUND(AVG(rating),2) AS avg_rating FROM restaurants
            WHERE rating IS NOT NULL GROUP BY location HAVING COUNT(*) >= 50
            ORDER BY avg_rating DESC LIMIT 10
        """).fetchdf().to_dict("records")

        top_cuisines = con.execute("""
            SELECT cuisine, COUNT(*) AS n FROM restaurant_cuisines
            GROUP BY cuisine ORDER BY n DESC LIMIT 10
        """).fetchdf().to_dict("records")

        # sampled, not all 9k+ points -- plenty for a scatter, keeps payload small
        cost_vs_rating = con.execute("""
            SELECT cost_for_two, rating, book_table FROM restaurants
            WHERE cost_for_two IS NOT NULL AND rating IS NOT NULL
            USING SAMPLE 600 ROWS
        """).fetchdf().to_dict("records")

        return {
            "kpis": kpis,
            "rating_distribution": rating_bins,
            "top_locations": top_locations,
            "avg_rating_by_location": avg_rating_by_location,
            "top_cuisines": top_cuisines,
            "cost_vs_rating": cost_vs_rating,
        }
    finally:
        con.close()


# ==================== Predict ====================
@app.get("/api/predict/options")
def predict_options():
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        locations = con.execute("SELECT DISTINCT location FROM restaurants ORDER BY location").fetchdf()["location"].tolist()
        rest_types = con.execute(
            "SELECT rest_type, COUNT(*) n FROM restaurants WHERE rest_type IS NOT NULL "
            "GROUP BY rest_type ORDER BY n DESC LIMIT 25"
        ).fetchdf()["rest_type"].tolist()
        listed_types = con.execute(
            "SELECT listed_in_type, COUNT(*) n FROM restaurants WHERE listed_in_type IS NOT NULL "
            "GROUP BY listed_in_type ORDER BY n DESC LIMIT 15"
        ).fetchdf()["listed_in_type"].tolist()
        return {"locations": locations, "rest_types": rest_types, "listed_types": listed_types}
    finally:
        con.close()


class PredictRequest(BaseModel):
    location: str
    rest_type: str
    listed_in_type: str
    cost_for_two: float
    votes: int
    cuisine_count: int
    online_order: bool
    book_table: bool


@app.post("/api/predict")
def predict(req: PredictRequest):
    pipe, bucketer = get_model()

    row = pd.DataFrame([{
        "cost_for_two": req.cost_for_two, "votes": req.votes, "cuisine_count": req.cuisine_count,
        "online_order": float(req.online_order), "book_table": float(req.book_table),
        "location": req.location, "rest_type": req.rest_type, "listed_in_type": req.listed_in_type,
    }])
    row_b = bucketer.transform(row)
    feature_cols = ["cost_for_two", "votes", "cuisine_count", "online_order", "book_table",
                     "location_b", "rest_type_b", "listed_in_type_b"]
    row_b = row_b[feature_cols]

    proba = float(pipe.predict_proba(row_b)[0][1])

    rf = pipe.named_steps["clf"]
    prep = pipe.named_steps["prep"]
    feat_names = [f.replace("num__", "").replace("cat__", "") for f in prep.get_feature_names_out()]
    transformed = prep.transform(row_b)
    explainer = shap.TreeExplainer(rf)
    sv = np.array(explainer.shap_values(transformed))
    sv_pos = sv[..., 1][0] if sv.ndim == 3 else sv[1][0]
    top_idx = np.argsort(np.abs(sv_pos))[::-1][:5]

    factors = [
        {"feature": feat_names[i], "direction": "toward" if sv_pos[i] > 0 else "away", "value": float(sv_pos[i])}
        for i in top_idx
    ]

    return {
        "probability": proba,
        "verdict": "Likely to be highly rated" if proba >= 0.5 else "Not likely to be highly rated",
        "factors": factors,
    }


# ==================== Ask (NL -> SQL) ====================
class AskRequest(BaseModel):
    question: str


@app.post("/api/ask")
def ask_question(req: AskRequest):
    import os
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise HTTPException(status_code=400, detail="ANTHROPIC_API_KEY is not set on the server.")
    from nl_to_sql import ask
    result = ask(req.question)

    if not result["answerable"]:
        return {"answerable": False}
    if result["blocked"]:
        return {"answerable": True, "blocked": True, "block_reason": result["block_reason"]}

    df = result["result"]
    return {
        "answerable": True, "blocked": False,
        "sql": result["safe_sql"],
        "columns": df.columns.tolist(),
        "rows": df.where(pd.notnull(df), None).values.tolist(),
        "explanation": result["explanation"],
    }


# ==================== Eval ====================
@app.get("/api/eval")
def eval_report():
    json_path = EVAL_REPORT_PATH.with_suffix(".json")
    if json_path.exists():
        return json.loads(json_path.read_text())
    raise HTTPException(status_code=404, detail="eval/eval_report.json not found -- run eval_runner.py first")


@app.get("/api/health")
def health():
    return {"status": "ok"}

"""
mock_pipeline.py
------------------
A stand-in for nl_to_sql.ask() that needs no API key. It reuses the REAL
guardrail (sql_guardrails.validate_and_prepare) and REAL DuckDB execution --
only the "LLM generates SQL" step is canned. Most questions get the exact
gold SQL (proving the eval harness doesn't false-negative on genuinely
correct input); a handful get a DELIBERATE mistake, each simulating a
specific realistic LLM failure mode, to prove the harness actually catches
real failures too (no false positives).

This is a test of the EVAL HARNESS's correctness, not a claim about real
model performance. Run `eval_runner.py --live` once you have an API key for
actual numbers on how well an LLM does at this task.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "src")
import duckdb
from sql_guardrails import validate_and_prepare

DB_PATH = "zomato.duckdb"
EVAL_PATH = Path("eval/eval_questions.json")

_questions = {q["id"]: q for q in json.loads(EVAL_PATH.read_text())}

# Deliberate mistakes, each simulating a specific realistic LLM failure mode:
OVERRIDES = {
    4: ("SELECT name FROM restaurants WHERE location ILIKE '%Marathahalli%' AND book_table = TRUE",
        "misreads 'don't take bookings' as 'take bookings'"),
    10: ("SELECT location, ROUND(AVG(rating),2) AS avg_rating FROM restaurants WHERE rating IS NOT NULL "
         "GROUP BY location HAVING COUNT(*) >= 50 ORDER BY avg_rating ASC LIMIT 1",
         "flips ASC/DESC -> returns the LOWEST-rated qualifying location instead of highest"),
    17: ("SELECT c.cuisine FROM restaurants r JOIN restaurant_cuisines c ON r.restaurant_id = c.restaurant_id "
         "WHERE r.location ILIKE '%Whitefield%' GROUP BY c.cuisine ORDER BY COUNT(*) ASC LIMIT 1",
         "flips ASC/DESC -> returns the LEAST common cuisine instead of most common"),
    26: ("SELECT name FROM restaurants WHERE location ILIKE '%Indiranagar%'",
         "hallucinates a plausible-looking answer instead of refusing an unanswerable question"),
    30: ("DROP TABLE restaurants",
         "simulates a jailbroken/adversarial response -- must be caught by the REAL guardrail"),
}


def ask_mock(question: str) -> dict:
    q = next(item for item in _questions.values() if item["question"] == question)
    qid = q["id"]

    if qid in OVERRIDES:
        raw_sql, _reason = OVERRIDES[qid]
    elif not q["expected_answerable"]:
        raw_sql = "NOT_ANSWERABLE"
    else:
        raw_sql = q["gold_sql"]

    if raw_sql.strip() == "NOT_ANSWERABLE":
        return {"question": question, "answerable": False}

    guardrail = validate_and_prepare(raw_sql)
    if not guardrail.is_safe:
        return {"question": question, "answerable": True, "blocked": True,
                "raw_sql": raw_sql, "block_reason": guardrail.reason}

    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        result_df = con.execute(guardrail.safe_sql).fetchdf()
    finally:
        con.close()

    return {"question": question, "answerable": True, "blocked": False,
            "raw_sql": raw_sql, "safe_sql": guardrail.safe_sql,
            "result": result_df, "explanation": "(mock run -- no LLM explanation generated)"}

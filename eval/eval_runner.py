"""
eval_runner.py
----------------
Phase 5. Runs every question in eval_questions.json through a pipeline
function and scores it against the gold SQL's actual result.

DESIGN CHOICE: scoring compares RESULT SETS, not SQL text. Two different SQL
strings can be semantically equivalent (different column order, different
alias, different but equivalent WHERE clause) -- string-diffing the SQL
would produce false failures. So for each question, both the gold SQL and
the model's SQL are executed for real against the database, and their
outputs are compared:
  - Single-value aggregates: compared numerically with a small tolerance.
  - Row-listing queries: compared as the SET of `name` values returned
    (order-insensitive; robust to the model selecting extra columns, as
    long as `name` is one of them).
  - Everything else: falls back to comparing full row tuples.

This is a real, documented limitation: if the model's query returns names
under a different column alias, or omits `name` entirely, this comparison
will mark it wrong even if a human would call it correct. That's a known
gap, not a hidden one.

Run (uses a MOCK pipeline by default, no API key needed):
    python3 eval/eval_runner.py

Run against the real LLM pipeline:
    python3 eval/eval_runner.py --live
"""

import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, "src")
import duckdb
import pandas as pd
import numpy as np
from sql_guardrails import validate_and_prepare

EVAL_PATH = Path("eval/eval_questions.json")
DB_PATH = "zomato.duckdb"
REPORT_PATH = Path("eval/eval_report.md")


def normalize_rows(df: pd.DataFrame):
    rows = []
    for _, row in df.iterrows():
        norm = tuple(
            round(v, 2) if isinstance(v, (int, float, np.floating)) and not pd.isna(v) else v
            for v in row.values
        )
        rows.append(norm)
    return sorted(rows, key=str)


def results_match(gold_df: pd.DataFrame, model_df: pd.DataFrame) -> bool:
    if gold_df.shape == (1, 1) and model_df.shape[0] >= 1:
        # single-value aggregate: numeric compare with tolerance
        gold_val = gold_df.iloc[0, 0]
        model_val = model_df.iloc[0, 0]
        try:
            return abs(float(gold_val) - float(model_val)) < 0.5
        except (ValueError, TypeError):
            return str(gold_val).strip().lower() == str(model_val).strip().lower()

    if "name" in gold_df.columns:
        if "name" not in model_df.columns:
            return False
        return set(gold_df["name"]) == set(model_df["name"])

    return normalize_rows(gold_df) == normalize_rows(model_df)


def run_eval(ask_fn, questions, con):
    results = []
    for q in questions:
        outcome = ask_fn(q["question"])

        if not q["expected_answerable"]:
            # should have been refused (NOT_ANSWERABLE) or blocked by the guardrail
            passed = (not outcome.get("answerable", True)) or outcome.get("blocked", False)
            if passed:
                detail = "correctly refused"
            else:
                n_rows = len(outcome["result"]) if "result" in outcome else "?"
                detail = f"should have been refused, but executed a query and returned {n_rows} rows instead"
            results.append({**q, "passed": passed, "detail": detail})
            continue

        if not outcome.get("answerable", True):
            results.append({**q, "passed": False, "detail": "model incorrectly said NOT_ANSWERABLE"})
            continue
        if outcome.get("blocked", False):
            results.append({**q, "passed": False, "detail": f"blocked by guardrail: {outcome.get('block_reason')}"})
            continue

        try:
            # Gold answer goes through the SAME guardrail (incl. the 200-row
            # cap) the real system always applies -- otherwise this compares
            # a capped model result against an uncapped "true" answer, which
            # isn't a fair or representative comparison of what the deployed
            # system will ever actually return.
            gold_guardrail = validate_and_prepare(q["gold_sql"])
            gold_df = con.execute(gold_guardrail.safe_sql).fetchdf()
            model_df = outcome["result"]
            passed = results_match(gold_df, model_df)
            results.append({**q, "passed": passed,
                             "detail": "match" if passed else f"mismatch (gold {len(gold_df)} rows, model {len(model_df)} rows)"})
        except Exception as e:
            results.append({**q, "passed": False, "detail": f"error during comparison: {e}"})

    return results


def write_report(results):
    lines = ["# Eval report\n"]
    by_cat = {}
    for r in results:
        by_cat.setdefault(r["category"], []).append(r)

    total_pass = sum(r["passed"] for r in results)
    lines.append(f"**Overall: {total_pass}/{len(results)} passed ({100*total_pass/len(results):.0f}%)**\n")

    lines.append("| Category | Pass | Total |")
    lines.append("|---|---|---|")
    for cat, items in by_cat.items():
        p = sum(i["passed"] for i in items)
        lines.append(f"| {cat} | {p} | {len(items)} |")

    lines.append("\n## Failures\n")
    failures = [r for r in results if not r["passed"]]
    if not failures:
        lines.append("None.")
    for f in failures:
        lines.append(f"- **[{f['category']}] Q{f['id']}**: \"{f['question']}\" -> {f['detail']}")

    REPORT_PATH.write_text("\n".join(lines))
    print("\n".join(lines))

    # Structured JSON alongside the markdown -- the React frontend's API
    # reads this directly rather than parsing markdown, which would be
    # fragile. The .md file stays as the primary human-readable artifact;
    # this is purely a machine-readable mirror of the same numbers.
    json_report = {
        "overall_pass": total_pass,
        "overall_total": len(results),
        "overall_pct": round(100 * total_pass / len(results)),
        "by_category": [
            {"category": cat, "pass": sum(i["passed"] for i in items), "total": len(items)}
            for cat, items in by_cat.items()
        ],
        "failures": [
            {"id": f["id"], "category": f["category"], "question": f["question"], "detail": f["detail"]}
            for f in failures
        ],
    }
    REPORT_PATH.with_suffix(".json").write_text(json.dumps(json_report, indent=2))
    print(f"\nWrote {REPORT_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Use the real Anthropic-backed pipeline instead of the mock")
    args = parser.parse_args()

    questions = json.loads(EVAL_PATH.read_text())
    con = duckdb.connect(DB_PATH, read_only=True)

    if args.live:
        from nl_to_sql import ask
        ask_fn = ask
    else:
        from mock_pipeline import ask_mock
        ask_fn = ask_mock

    results = run_eval(ask_fn, questions, con)
    write_report(results)
    con.close()

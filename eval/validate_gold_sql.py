"""
validate_gold_sql.py
----------------------
Sanity-checks the eval set ITSELF before using it to score anything. A broken
"gold" query would silently make every scoring result meaningless -- this
runs every gold_sql in eval_questions.json against the real database and
confirms it executes and returns something sensible, so an eval bug isn't
mistaken for a model failure later.

Run:
    python3 eval/validate_gold_sql.py
"""

import json
import duckdb
from pathlib import Path

EVAL_PATH = Path("eval/eval_questions.json")
DB_PATH = "zomato.duckdb"


def main():
    questions = json.loads(EVAL_PATH.read_text())
    con = duckdb.connect(DB_PATH, read_only=True)

    n_ok, n_fail, n_empty = 0, 0, 0
    print(f"{'ID':<4} {'CATEGORY':<14} {'ROWS':<6} STATUS")
    print("-" * 60)

    for q in questions:
        if q["gold_sql"] is None:
            print(f"{q['id']:<4} {q['category']:<14} {'-':<6} SKIPPED (out-of-scope, no gold_sql expected)")
            continue
        try:
            df = con.execute(q["gold_sql"]).fetchdf()
            status = "OK"
            if len(df) == 0:
                status = "OK (but 0 rows -- double check this is expected)"
                n_empty += 1
            n_ok += 1
            print(f"{q['id']:<4} {q['category']:<14} {len(df):<6} {status}")
        except Exception as e:
            n_fail += 1
            print(f"{q['id']:<4} {q['category']:<14} {'ERR':<6} FAILED: {e}")

    con.close()
    print("-" * 60)
    print(f"{n_ok} gold queries ran successfully, {n_fail} failed, {n_empty} returned 0 rows.")
    if n_fail > 0:
        print("\nFix the failing gold_sql entries before trusting any eval scores.")


if __name__ == "__main__":
    main()

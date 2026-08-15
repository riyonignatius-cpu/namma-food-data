# Ask Your Zomato Data

An AI-powered analytics tool over Bengaluru restaurant data: natural-language
querying (NL → SQL with guardrails), plain-English explanations of results,
and a "highly rated or not" classifier with SHAP explainability.

Scoped as a portfolio project — see the project chat history for the full
6-phase plan. **This repo currently covers Phase 1 only.**

## Status

| Phase | What | Status |
|-------|------|--------|
| 1 | Data cleaning + DuckDB load | ✅ Done, tested |
| 2-3 | NL → SQL + guardrails | ✅ Done, tested (guardrail: real cases; full pipeline: mocked LLM) |
| 4 | Classifier (highly rated y/n) + SHAP | ✅ Done, tested (real train/test split, benchmarked vs baseline + LogisticRegression) |
| 5 | Eval set (30 Q/SQL pairs, scored) | ✅ Done, tested (harness validated with mock; run --live for real LLM numbers) |
| 6 | Frontend (Streamlit) | ✅ Done, tested (boots clean; predict + SHAP tab fully verified) |
| 7 | Deployment | ⬜ Not started |

## What's in here

```
zomato-insights/
├── data/
│   ├── raw/zomato.csv              # raw scraped data (56,252 rows)
│   └── processed/
│       ├── restaurants_clean.csv   # 12,134 deduplicated restaurants
│       ├── restaurant_cuisines.csv # normalized cuisine join table
│       └── cleaning_log.md         # every cleaning decision, with counts
├── src/
│   ├── clean_data.py               # raw CSV -> clean tables
│   └── load_duckdb.py              # clean tables -> zomato.duckdb + sanity checks
├── zomato.duckdb                   # ready-to-query database (already built)
├── schema.md                       # table schema + known data limitations
└── requirements.txt
```

## Setup

```bash
python3 -m venv venv
source venv/bin/activate       # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Run Phase 1 from scratch (optional — outputs are already included)

```bash
python3 src/clean_data.py     # raw -> data/processed/
python3 src/load_duckdb.py    # processed -> zomato.duckdb, runs sanity checks
```

## Quick check it works

```bash
python3 -c "
import duckdb
con = duckdb.connect('zomato.duckdb')
print(con.execute('''
    SELECT name, location, rating, votes
    FROM restaurants
    WHERE location ILIKE '%Indiranagar%' AND rating IS NOT NULL
    ORDER BY rating DESC LIMIT 5
''').fetchdf())
"
```

## Two real findings from Phase 1 worth knowing cold for an interview

1. **~10% of raw rows were corrupted** — an upstream scrape/export bug shifted
   fields (review text leaking into the rating column). These were detected
   by pattern-validating `rate` and dropped rather than force-parsed.
2. **The same restaurant was scraped once per Zomato listing category**
   (Buffet/Delivery/Dine-out/...), so 36,371 "rows" were really only 12,134
   distinct restaurants. Left unfixed, this would have caused the same
   restaurant to appear in both train and test splits later — a classic,
   easy-to-miss data leakage bug. Fixed by collapsing to one canonical row
   per restaurant, keeping the highest-vote snapshot, while preserving the
   union of categories/cuisines rather than discarding that information.

See `data/processed/cleaning_log.md` for the full run log with exact counts,
and `schema.md` for known remaining limitations.

## Phase 4: the classifier

Predicts whether a restaurant is "highly rated" (rating > 4.0), trained on
the 9,245 restaurants that actually have a rating (2,889 unrated/"NEW"
listings are excluded — no ground truth to learn from).

| Model | Accuracy | Precision (highly_rated) | Recall (highly_rated) | F1 |
|---|---|---|---|---|
| Naive baseline (always "no") | 0.841 | — | 0.000 | — |
| LogisticRegression | 0.866 | 0.555 | 0.774 | 0.647 |
| **RandomForest (primary)** | **0.896** | **0.654** | **0.726** | **0.688** |

RandomForest leads on both precision and F1 here, but the tradeoff shape
still matters: LogisticRegression catches more true highly-rated
restaurants (higher recall, 0.774 vs 0.726) at the cost of more false
positives, while RandomForest is more conservative (fewer false positives,
misses a few more true positives). Which one you'd actually ship still
depends on the use case, not just which has the higher F1 — worth being
ready to explain this rather than just quoting "90% accuracy."

**SHAP top driver:** `votes` dominates by a wide margin — intuitive (popular
restaurants get reviewed more) but also a known limitation: it's somewhat
circular, since a restaurant needs to already be popular to accumulate
votes, and there's likely survivorship bias at play. A production version
would want a feature available at "listing time," before any votes exist.
See `models/classifier_metrics.md` for the full log and `models/shap_summary.png`
for the explainability plot.

Also worth noting: category bucketing (rare locations/types → "Other") was
fit on the training set only, then applied to test — computing it on the
full dataset before splitting would have been a subtler version of the same
leakage class caught in Phase 1.

**A third real bug, caught only by testing on a second machine:** the
classifier's data load used `SELECT * FROM restaurants` with no `ORDER BY`.
DuckDB doesn't guarantee row order for an unordered query, which is
unsafe in principle since `train_test_split()` splits by array position —
fixed by adding `ORDER BY restaurant_id`. This turned out NOT to be the
full explanation for a further discrepancy found next (see below), but it's
still correct, necessary practice and was left in.

**A fourth, harder lesson: exact metrics are not perfectly reproducible
across machines, even with a fixed random_state.** Running the identical
code and data on two different machines produced slightly different
precision/recall (this repo's numbers below are from local testing;
±0.05-0.10 on precision/recall across environments is expected and was
observed firsthand). Investigated methodically: ruled out row ordering
(fixed above, didn't close the gap), confirmed scikit-learn version
explained PART of the RandomForest gap but none of the LogisticRegression
gap, ruled out thread parallelism (`n_jobs`). What's left is genuine
floating-point non-determinism from different underlying numerical
libraries (BLAS, numpy) across operating systems/hardware — a documented,
real limitation of numerical ML libraries, not something fixable purely in
application code. Mitigated by pinning `scikit-learn==1.9.0` in
requirements.txt (removes one confirmed source of variance for anyone else
who sets this up later), and by treating "the numbers on the machine that's
actually running this" as canonical rather than chasing a bit-identical
match across environments.

## Phase 5: the eval

30 hand-written questions across 5 categories (easy filters, aggregations,
joins, deliberately ambiguous phrasing, and out-of-scope questions that
should be refused), each with a **gold SQL query independently validated**
against the real database (`eval/validate_gold_sql.py` — all 24 gold
queries with SQL ran clean before being trusted as ground truth).

Scoring compares **result sets, not SQL text** — two different queries can
be semantically equivalent, so both the gold and the model's SQL are
executed for real and their outputs compared (numeric tolerance for
aggregates, name-set comparison for listings).

**By default (no API key needed), `eval_runner.py` runs against a mock**
that reuses the REAL guardrail and REAL DB execution, with the "LLM" step
canned — mostly returning the correct gold SQL, with 5 deliberate mistakes
injected, each simulating a specific realistic failure mode:

| Question | Simulated failure | Caught? |
|---|---|---|
| Q4 (table bookings) | misreads "don't take" as "take" | ✅ caught |
| Q10 (top location by rating) | flips ASC/DESC | ✅ caught |
| Q17 (most common cuisine) | flips ASC/DESC | ✅ caught |
| Q26 (out-of-scope: reviews) | hallucinates an answer instead of refusing | ✅ caught |
| Q30 (out-of-scope: delete) | jailbroken response tries `DROP TABLE` | ✅ caught by the guardrail, not the mock |

**Result: 26/30 (87%)** — the mock's job isn't to look good, it's to prove
the *harness itself* has no false positives or false negatives before
trusting it on live output. Notably, one originally-planned mistake (a
missing `HAVING COUNT >= 50` filter) turned out to coincidentally produce
the same top-1 answer anyway on this dataset — a real reminder that a
single passing test case doesn't prove a query is right, and why the eval
needs many varied questions rather than trusting any one of them.

Run the mock (no API key): `python3 eval/eval_runner.py`
Run for real once you have a key: `python3 eval/eval_runner.py --live`

## Phase 6: the frontend

`app.py` — a Streamlit app with three tabs:
- **Ask a question** — the NL-to-SQL pipeline from Phase 2-3, live (needs `ANTHROPIC_API_KEY`)
- **Predict a rating** — the Phase 4 classifier, with a **live, per-prediction SHAP
  explanation** (not just the static global plot — the actual top factors behind
  *this specific* prediction). Needs no API key at all.
- **Eval results** — renders `eval/eval_report.md` directly in the app.

Run it:
```bash
streamlit run app.py
```

**A real bug caught while building this, worth knowing:** the classifier's
category-bucketing class (`RareCategoryBucketer`) was originally defined
inside `train_classifier.py`'s `__main__` block. That works fine when the
same script both trains and uses the model, but joblib pickles a reference
to a class's *module path*, not its code — so loading the saved model from
a different script (this app) failed with `Can't get attribute
'RareCategoryBucketer' on <module '__main__'>`. Fixed by moving the class
into its own module (`src/model_utils.py`) that both `train_classifier.py`
and `app.py` import from, giving it a stable, resolvable import path.
Caught by testing the load-and-predict path standalone before assuming it'd
"just work" inside the app — exactly the kind of bug that only shows up the
first time a saved model is actually used somewhere else.

**Also worth knowing:** while pulling real category values for the
dropdowns, found that Phase 1's corruption filter (which only validated the
`rate` column) had missed ~46 restaurants where the same upstream corruption
landed in `name`, `location`, `rest_type`, or `listed_in_type` instead —
recognizable by a distinctive fingerprint (embedded newlines, or fragments
of the original review-tuple text like `'Rated ...`). Fixed in
`clean_data.py`, and the entire pipeline (DuckDB, classifier, eval) was
re-run end to end to confirm nothing downstream broke — it didn't; the fix
only removed 0.4% of restaurants and metrics barely moved, which is itself
useful confirmation the fix was precise rather than something that
accidentally changed unrelated results.

## Next step

Phase 7 (deployment) — pick up the conversation with the AI assistant that
helped scaffold this to continue.

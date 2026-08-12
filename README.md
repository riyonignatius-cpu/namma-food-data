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
| 5 | Eval set (30-50 Q/SQL pairs, scored) | ⬜ Not started |
| 6 | Frontend (Streamlit/React) | ⬜ Not started |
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
| Naive baseline (always "no") | 0.842 | — | 0.000 | — |
| LogisticRegression | 0.865 | 0.554 | 0.754 | 0.639 |
| **RandomForest (primary)** | **0.896** | **0.710** | **0.577** | **0.637** |

Both models land at effectively the same F1 through very different
tradeoffs — LogisticRegression catches more true highly-rated restaurants
(higher recall) at the cost of more false positives; RandomForest is more
conservative (higher precision, more false negatives). Which one you'd
actually ship depends on the use case, not just the F1 number — worth being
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

## Next step

Phase 5 (eval set) or Phase 6-7 (frontend + deployment) — pick up the
conversation with the AI assistant that helped scaffold this to continue.

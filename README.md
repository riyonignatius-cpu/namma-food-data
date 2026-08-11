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
| 4 | Classifier (highly rated y/n) + SHAP | ⬜ Not started |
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

## Next step

Phase 4 (classifier) or Phase 2-3 (NL → SQL guardrails) — pick up the
conversation with the AI assistant that helped scaffold this to continue.

"""
clean_data.py
--------------
Phase 1 of the "Ask Your Zomato Data" project.

Loads the raw Zomato Bangalore restaurants CSV, validates and cleans it,
and writes two clean tables to data/processed/:

  - restaurants_clean.csv   (one row per restaurant, numeric rating/cost)
  - restaurant_cuisines.csv (restaurant_id, cuisine)  <- normalized join table

Every cleaning decision is logged to data/processed/cleaning_log.md so it can
be explained later (this file IS your "data lineage" talking point).

Run:
    python3 src/clean_data.py
"""

import re
import pandas as pd
from pathlib import Path

RAW_PATH = Path("data/raw/zomato.csv")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

log_lines = []


def log(msg: str):
    print(msg)
    log_lines.append(msg)


def parse_rate(value):
    """
    Raw 'rate' column looks like '4.1/5', '3.9 /5', 'NEW', '-', or NaN.
    Returns a float rating, or None if it can't be parsed / is a "NEW" listing.
    """
    if pd.isna(value):
        return None
    value = str(value).strip()
    if value in ("NEW", "-"):
        return None
    match = re.match(r"^(\d\.\d)\s*/\s*5$", value)
    if match:
        return float(match.group(1))
    return None  # anything else is treated as corrupted, not guessed at


def parse_cost(value):
    """Raw 'approx_cost(for two people)' looks like '800' or '1,200'."""
    if pd.isna(value):
        return None
    cleaned = str(value).replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def main():
    log("# Cleaning log\n")

    df = pd.read_csv(RAW_PATH)
    n_raw = len(df)
    log(f"- Raw rows loaded: {n_raw}")

    # 1. Drop exact duplicate rows (same restaurant scraped more than once)
    n_before = len(df)
    df = df.drop_duplicates()
    log(f"- Exact duplicate rows removed: {n_before - len(df)}")

    # 2. Parse rate -> rating (float). Rows where rate is present but doesn't
    #    match the expected pattern are flagged as CORRUPTED, not force-parsed.
    #    (Root cause: unescaped quotes in review text upstream shifted fields
    #    for a subset of rows -- verified by manual inspection.)
    df["rating"] = df["rate"].apply(parse_rate)
    is_new_or_missing = df["rate"].isna() | df["rate"].astype(str).str.strip().isin(["NEW", "-"])
    looks_corrupted = df["rating"].isna() & ~is_new_or_missing
    n_corrupted = looks_corrupted.sum()
    log(f"- Rows with corrupted 'rate' field (shifted columns, dropped entirely): {n_corrupted} "
        f"({100 * n_corrupted / len(df):.2f}%)")
    df = df[~looks_corrupted].copy()

    # 3. Parse cost
    df["cost_for_two"] = df["approx_cost(for two people)"].apply(parse_cost)
    log(f"- Rows with unparseable cost (set to null, kept): {df['cost_for_two'].isna().sum()}")

    # 3b. AMENDMENT (found while building Phase 6): the rate-based corruption
    # filter above only caught rows where the shift happened to land garbage
    # IN the rate column. A small number of rows have the corruption land in
    # OTHER columns instead (name/location/rest_type/listed_in_type), which
    # slipped through undetected until real category values were pulled for
    # a UI dropdown. Same root cause, different symptom -- caught late
    # because nothing before this point actually inspected those columns'
    # content, only their nullness. Fingerprint of this corruption: an
    # embedded newline, an unusually long value, or a fragment of the
    # original review-tuple text (`'Rated ...` / `('Rated ...`) -- all things
    # that never appear in a legitimate name/location/category string.
    def looks_corrupted(s, max_len):
        if pd.isna(s):
            return False
        s = str(s)
        if "\n" in s or len(s) > max_len:
            return True
        return bool(re.match(r"^\s*\(?'?\(?Rated", s, re.IGNORECASE))

    corruption_checks = {"name": 80, "location": 40, "rest_type": 60, "listed_in(type)": 80}
    still_corrupted = pd.Series(False, index=df.index)
    for col, max_len in corruption_checks.items():
        if col in df.columns:
            still_corrupted |= df[col].apply(lambda v: looks_corrupted(v, max_len))
    log(f"- Additional rows with corruption leaked into name/location/rest_type/listed_in_type "
        f"(missed by the rate-only check above): {still_corrupted.sum()}")
    df = df[~still_corrupted].copy()

    # 4. Normalize booleans
    df["online_order"] = df["online_order"].map({"Yes": True, "No": False})
    df["book_table"] = df["book_table"].map({"Yes": True, "No": False})

    # 5. Drop columns not needed downstream (PII / noisy free text)
    drop_cols = [c for c in ["address", "phone", "dish_liked", "rate", "approx_cost(for two people)"] if c in df.columns]
    df = df.drop(columns=drop_cols)
    log(f"- Columns dropped: {drop_cols}")

    # 6. Drop rows missing critical fields for our use case
    n_before = len(df)
    df = df.dropna(subset=["name", "location", "cuisines"])
    log(f"- Rows dropped for missing name/location/cuisines: {n_before - len(df)}")

    df = df.rename(columns={"listed_in(type)": "listed_in_type"})

    # 7. CRITICAL FIX: the same physical restaurant is scraped once PER
    #    Zomato listing category (Buffet / Delivery / Dine-out / Cafes / ...),
    #    so (name, location) is NOT unique in the raw data -- verified by
    #    inspection: ~9,000 (name, location) groups had 2+ rows, ~17% of
    #    those even had a different `rate` snapshot across duplicates.
    #    Left unfixed, this causes the same restaurant to land in both the
    #    train and test split later -> silent data leakage -> inflated
    #    classifier accuracy. Fix: collapse to one canonical row per
    #    (name, location), keeping the snapshot with the most votes (most
    #    complete/most recent), and preserve the multi-category info instead
    #    of discarding it.
    n_before_entities = df["name"].astype(str).str.cat(df["location"].astype(str), sep="||").nunique()
    n_rows_before_dedup = len(df)

    df["_key"] = df["name"].astype(str) + "||" + df["location"].astype(str)
    df["_cuisine_list"] = df["cuisines"].astype(str).apply(
        lambda s: {c.strip() for c in s.split(",") if c.strip()}
    )

    # listed_in_type: union of all categories this restaurant appears under
    listed_types_map = (
        df.groupby("_key")["listed_in_type"]
        .apply(lambda s: ", ".join(sorted(set(x for x in s.dropna().astype(str)))))
    )
    # cuisines: union across every duplicate snapshot
    cuisine_union_map = df.groupby("_key")["_cuisine_list"].apply(lambda lists: set().union(*lists))
    # inconsistent-rating diagnostic, logged as an explicit caveat
    n_inconsistent_rating = (
        df.groupby("_key")["rating"].nunique().gt(1).sum()
    )

    df = df.sort_values("votes", ascending=False).groupby("_key", as_index=False).first()
    df["listed_in_type"] = df["_key"].map(listed_types_map)
    df["cuisines"] = df["_key"].map(cuisine_union_map).apply(lambda s: ", ".join(sorted(s)))
    df = df.drop(columns=["_key", "_cuisine_list"])

    log(f"- Distinct (name, location) restaurant entities before dedup: {n_before_entities} "
        f"(raw rows at this point: {n_rows_before_dedup})")
    log(f"- Rows collapsed via multi-category dedup: {n_rows_before_dedup - len(df)}")
    log(f"- Of the duplicate groups, {n_inconsistent_rating} had a different rating across "
        f"snapshots (kept the max-votes snapshot's rating; flagged here as a known limitation)")

    # 8. Assign a surrogate restaurant_id (no natural unique id in source data)
    df = df.reset_index(drop=True)
    df.insert(0, "restaurant_id", df.index + 1)

    # 9. Build normalized cuisines join table, then drop the raw string column
    cuisine_rows = []
    for rid, cuisine_str in zip(df["restaurant_id"], df["cuisines"]):
        for c in str(cuisine_str).split(","):
            c = c.strip()
            if c:
                cuisine_rows.append((rid, c))
    cuisines_df = pd.DataFrame(cuisine_rows, columns=["restaurant_id", "cuisine"])
    log(f"- Normalized cuisines join table rows: {len(cuisines_df)} "
        f"({cuisines_df['cuisine'].nunique()} distinct cuisines)")

    df = df.drop(columns=["cuisines"])

    log(f"\n- Final restaurants_clean.csv rows: {len(df)}")
    log(f"- Final columns: {list(df.columns)}")

    df.to_csv(OUT_DIR / "restaurants_clean.csv", index=False)
    cuisines_df.to_csv(OUT_DIR / "restaurant_cuisines.csv", index=False)

    with open(OUT_DIR / "cleaning_log.md", "w") as f:
        f.write("\n".join(log_lines))

    log(f"\nWrote {OUT_DIR/'restaurants_clean.csv'}, {OUT_DIR/'restaurant_cuisines.csv'}, "
        f"{OUT_DIR/'cleaning_log.md'}")


if __name__ == "__main__":
    main()

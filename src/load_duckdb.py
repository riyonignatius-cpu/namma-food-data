"""
load_duckdb.py
---------------
Phase 1b. Loads the cleaned CSVs into a DuckDB file (zomato.duckdb) and runs
a few sanity-check queries so you know the data actually loaded correctly
before building the NL-to-SQL layer on top of it.

Run:
    python3 src/load_duckdb.py
"""

import duckdb
from pathlib import Path

DB_PATH = Path("zomato.duckdb")
PROCESSED = Path("data/processed")


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()  # rebuild fresh each time

    con = duckdb.connect(str(DB_PATH))

    con.execute(f"""
        CREATE TABLE restaurants AS
        SELECT * FROM read_csv_auto('{PROCESSED / "restaurants_clean.csv"}')
    """)
    con.execute(f"""
        CREATE TABLE restaurant_cuisines AS
        SELECT * FROM read_csv_auto('{PROCESSED / "restaurant_cuisines.csv"}')
    """)

    print("Tables created:", con.execute("SHOW TABLES").fetchall())
    print("\nrestaurants row count:", con.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0])
    print("restaurant_cuisines row count:", con.execute("SELECT COUNT(*) FROM restaurant_cuisines").fetchone()[0])

    print("\n--- Sanity check 1: top 5 rated restaurants in Koramangala 5th Block ---")
    print(con.execute("""
        SELECT name, rating, votes, cost_for_two
        FROM restaurants
        WHERE location ILIKE '%Koramangala 5th Block%' AND rating IS NOT NULL
        ORDER BY rating DESC, votes DESC
        LIMIT 5
    """).fetchdf())

    print("\n--- Sanity check 2: avg cost for two by location (top 10 by restaurant count) ---")
    print(con.execute("""
        SELECT location, COUNT(*) AS n, ROUND(AVG(cost_for_two), 0) AS avg_cost
        FROM restaurants
        WHERE cost_for_two IS NOT NULL
        GROUP BY location
        ORDER BY n DESC
        LIMIT 10
    """).fetchdf())

    print("\n--- Sanity check 3: join test - restaurants serving both Chinese and North Indian in Koramangala areas ---")
    print(con.execute("""
        SELECT r.name, r.location, r.rating
        FROM restaurants r
        WHERE r.location ILIKE '%Koramangala%'
          AND EXISTS (SELECT 1 FROM restaurant_cuisines c WHERE c.restaurant_id = r.restaurant_id AND c.cuisine = 'Chinese')
          AND EXISTS (SELECT 1 FROM restaurant_cuisines c WHERE c.restaurant_id = r.restaurant_id AND c.cuisine = 'North Indian')
        ORDER BY r.rating DESC
        LIMIT 5
    """).fetchdf())

    con.close()
    print(f"\nDuckDB file ready at {DB_PATH.resolve()}")


if __name__ == "__main__":
    main()

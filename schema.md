# Schema — cleaned Zomato Bengaluru data

## Table: restaurants
One row per **distinct physical restaurant** (deduplicated — see cleaning_log.md
for why this mattered).

| column          | type    | notes                                                        |
|-----------------|---------|---------------------------------------------------------------|
| restaurant_id   | int     | surrogate key, generated during cleaning                     |
| name            | string  | restaurant name                                               |
| online_order    | bool    | accepts online orders                                         |
| book_table      | bool    | supports table booking                                        |
| votes           | int     | number of Zomato votes (max snapshot across duplicates)       |
| location        | string  | neighborhood, e.g. "Koramangala 5th Block", "Whitefield"      |
| rest_type       | string  | e.g. "Casual Dining", "Quick Bites"                            |
| listed_in_type  | string  | comma-joined union of Zomato categories, e.g. "Buffet, Delivery" |
| rating          | float   | 0-5, null if unrated/"NEW"                                     |
| cost_for_two    | float   | approx cost in INR, null if unparseable                        |

## Table: restaurant_cuisines
Normalized join table (a restaurant can have multiple cuisines).

| column         | type   | notes                          |
|----------------|--------|---------------------------------|
| restaurant_id  | int    | foreign key -> restaurants      |
| cuisine        | string | e.g. "North Indian", "Chinese"  |

## Known limitations (be ready to explain these)
- 10.1% of raw rows had corrupted fields (shifted columns from an upstream
  scrape/export bug) and were dropped entirely rather than force-parsed.
- Of restaurants that appeared multiple times in the raw data (once per
  Zomato listing category), ~17% had a *different* rating value across
  those snapshots. The cleaning script keeps the highest-vote snapshot's
  rating as canonical — this is a judgment call, not a certainty.
- `rating` is null for "NEW" listings (no rating yet) — these are kept in
  the table but will need to be excluded from the classifier's training
  set (Phase 4).

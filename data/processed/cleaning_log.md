# Cleaning log

- Raw rows loaded: 56252
- Exact duplicate rows removed: 15703
- Rows with corrupted 'rate' field (shifted columns, dropped entirely): 4104 (10.12%)
- Rows with unparseable cost (set to null, kept): 262
- Additional rows with corruption leaked into name/location/rest_type/listed_in_type (missed by the rate-only check above): 107
- Columns dropped: ['address', 'phone', 'dish_liked', 'rate', 'approx_cost(for two people)']
- Rows dropped for missing name/location/cuisines: 72
- Distinct (name, location) restaurant entities before dedup: 12088 (raw rows at this point: 36266)
- Rows collapsed via multi-category dedup: 24178
- Of the duplicate groups, 1562 had a different rating across snapshots (kept the max-votes snapshot's rating; flagged here as a known limitation)
- Normalized cuisines join table rows: 28567 (107 distinct cuisines)

- Final restaurants_clean.csv rows: 12088
- Final columns: ['restaurant_id', 'name', 'online_order', 'book_table', 'votes', 'location', 'rest_type', 'listed_in_type', 'rating', 'cost_for_two']
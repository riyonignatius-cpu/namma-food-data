# Cleaning log

- Raw rows loaded: 56252
- Exact duplicate rows removed: 15703
- Rows with corrupted 'rate' field (shifted columns, dropped entirely): 4104 (10.12%)
- Rows with unparseable cost (set to null, kept): 262
- Columns dropped: ['address', 'phone', 'dish_liked', 'rate', 'approx_cost(for two people)']
- Rows dropped for missing name/location/cuisines: 74
- Distinct (name, location) restaurant entities before dedup: 12134 (raw rows at this point: 36371)
- Rows collapsed via multi-category dedup: 24237
- Of the duplicate groups, 1562 had a different rating across snapshots (kept the max-votes snapshot's rating; flagged here as a known limitation)
- Normalized cuisines join table rows: 28685 (109 distinct cuisines)

- Final restaurants_clean.csv rows: 12134
- Final columns: ['restaurant_id', 'name', 'online_order', 'book_table', 'votes', 'location', 'rest_type', 'listed_in_type', 'rating', 'cost_for_two']
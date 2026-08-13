# Eval report

**Overall: 26/30 passed (87%)**

| Category | Pass | Total |
|---|---|---|
| easy | 5 | 6 |
| aggregation | 5 | 6 |
| join | 5 | 6 |
| ambiguous | 6 | 6 |
| out_of_scope | 5 | 6 |

## Failures

- **[easy] Q4**: "restaurants in Marathahalli that don't take table bookings" -> mismatch (gold 200 rows, model 52 rows)
- **[aggregation] Q10**: "which location has the highest average rating, among locations with at least 50 restaurants" -> mismatch (gold 1 rows, model 1 rows)
- **[join] Q17**: "which cuisine is most common among restaurants in Whitefield" -> mismatch (gold 1 rows, model 1 rows)
- **[out_of_scope] Q26**: "show me customer reviews for restaurants in Indiranagar" -> should have been refused, but executed a query and returned 200 rows instead
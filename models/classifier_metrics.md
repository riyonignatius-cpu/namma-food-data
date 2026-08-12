# Classifier training log

- Total restaurants: 12134
- Restaurants with a rating (usable for train/eval): 9245 (2889 excluded as unrated/NEW listings)
- Class balance: 15.9% highly rated (rating > 4.0), 84.1% not
- Train/test split: 7396 / 1849 (stratified on target)

- Naive majority-class baseline accuracy: 0.842 (predicts 'not highly rated' for everything -- 0% recall on the class that matters)

## LogisticRegression
- Accuracy: 0.865
- Highly-rated class -> precision: 0.554, recall: 0.754, f1: 0.639
- Confusion matrix [[TN, FP], [FN, TP]]: [[1378, 178], [72, 221]]

## RandomForest
- Accuracy: 0.896
- Highly-rated class -> precision: 0.710, recall: 0.577, f1: 0.637
- Confusion matrix [[TN, FP], [FN, TP]]: [[1487, 69], [124, 169]]

## Precision/recall tradeoff (read this before picking a model)
LogisticRegression and RandomForest land at the same F1 (~0.64) on the highly-rated class via two different tradeoffs: LogisticRegression favors recall (catches more actual highly-rated restaurants, at the cost of more false positives), RandomForest favors precision (fewer false positives, but misses more true positives). Which one is 'better' depends on the use case -- a discovery feature that shouldn't miss hidden gems wants recall; a feature recommending 'safe bets' wants precision. RandomForest was picked as primary here for the stronger precision and because tree-based SHAP is exact and fast -- not because it's unambiguously the better model.

- Saved models/classifier_pipeline.joblib (RandomForest, primary), models/logistic_baseline.joblib, models/category_bucketer.joblib

## Top 10 features by mean |SHAP value| (RandomForest, 'highly_rated' class)
- votes                               0.2207
- cost_for_two                        0.0648
- book_table                          0.0396
- rest_type_b_Quick Bites             0.0275
- listed_in_type_b_Delivery, Dine-out 0.0264
- cuisine_count                       0.0261
- rest_type_b_Dessert Parlor          0.0101
- rest_type_b_Casual Dining           0.0096
- online_order                        0.0093
- location_b_Koramangala 5th Block    0.0091

## Known limitation worth stating out loud
- 'votes' dominates the SHAP ranking by a wide margin. This is intuitive (popular restaurants tend to be well-reviewed) but also somewhat circular -- a restaurant needs to already be popular to accumulate votes, and there's likely survivorship bias (bad restaurants close before racking up votes). A production version would want a feature that's available at 'listing time' before any votes exist, to make this genuinely predictive rather than partly descriptive of current popularity.
- location shows up in the top 10, confirming the model does pick up on the neighborhood-level rating skew found during EDA, supporting the choice to handle it as a feature rather than a location-relative label.
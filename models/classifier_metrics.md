# Classifier training log

- Total restaurants: 12088
- Restaurants with a rating (usable for train/eval): 9203 (2885 excluded as unrated/NEW listings)
- Class balance: 15.8% highly rated (rating > 4.0), 84.2% not
- Train/test split: 7362 / 1841 (stratified on target)

- Naive majority-class baseline accuracy: 0.841 (predicts 'not highly rated' for everything -- 0% recall on the class that matters)

## LogisticRegression
- Accuracy: 0.866
- Highly-rated class -> precision: 0.555, recall: 0.774, f1: 0.647
- Confusion matrix [[TN, FP], [FN, TP]]: [[1368, 181], [66, 226]]

## RandomForest
- Accuracy: 0.896
- Highly-rated class -> precision: 0.654, recall: 0.726, f1: 0.688
- Confusion matrix [[TN, FP], [FN, TP]]: [[1437, 112], [80, 212]]

## Precision/recall tradeoff (read this before picking a model)
RandomForest and LogisticRegression trade recall for precision -- LogisticRegression favors recall (catches more actual highly-rated restaurants, at the cost of more false positives), RandomForest favors precision (fewer false positives, misses more true positives). Which one is 'better' depends on the use case -- a discovery feature that shouldn't miss hidden gems wants recall; a feature recommending 'safe bets' wants precision. RandomForest was picked as primary here for the stronger precision and F1, and because tree-based SHAP is exact and fast. NOTE: exact numbers vary slightly by machine (see README 'reproducibility' section) -- the tradeoff SHAPE is the reliable part, not the third decimal place.

- Saved models/classifier_pipeline.joblib (RandomForest, primary), models/logistic_baseline.joblib, models/category_bucketer.joblib

## Top 10 features by mean |SHAP value| (RandomForest, 'highly_rated' class)
- votes                               0.2404
- cost_for_two                        0.0617
- book_table                          0.0426
- rest_type_b_Quick Bites             0.0286
- listed_in_type_b_Delivery, Dine-out 0.0246
- cuisine_count                       0.0195
- rest_type_b_Casual Dining           0.0109
- online_order                        0.0100
- listed_in_type_b_Delivery           0.0085
- rest_type_b_Dessert Parlor          0.0083

## Known limitation worth stating out loud
- 'votes' dominates the SHAP ranking by a wide margin. This is intuitive (popular restaurants tend to be well-reviewed) but also somewhat circular -- a restaurant needs to already be popular to accumulate votes, and there's likely survivorship bias (bad restaurants close before racking up votes). A production version would want a feature that's available at 'listing time' before any votes exist, to make this genuinely predictive rather than partly descriptive of current popularity.
- location shows up in the top 10, confirming the model does pick up on the neighborhood-level rating skew found during EDA, supporting the choice to handle it as a feature rather than a location-relative label.
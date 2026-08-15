"""
model_utils.py
----------------
Shared code between train_classifier.py (which fits and saves this) and
app.py (which loads and uses it). This has to live in its own module, not
inside train_classifier.py's __main__ block -- joblib/pickle stores a
reference to the class's MODULE PATH, not its code. If the class is defined
under __main__, anything that later loads the pickle from a different entry
point (like a Streamlit app) can't resolve where the class came from and
fails with "Can't get attribute 'RareCategoryBucketer' on <module '__main__'>".
"""

import pandas as pd


class RareCategoryBucketer:
    """Buckets rare category values into 'Other'. Fit on train, apply to test --
    prevents test-set category frequencies from leaking into preprocessing."""

    def __init__(self, top_n_map: dict):
        self.top_n_map = top_n_map
        self.top_categories_ = {}

    def fit(self, df: pd.DataFrame):
        for col, top_n in self.top_n_map.items():
            filled = df[col].fillna("Unknown")
            self.top_categories_[col] = set(filled.value_counts().nlargest(top_n).index)
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        for col, top_set in self.top_categories_.items():
            filled = out[col].fillna("Unknown")
            out[col + "_b"] = filled.where(filled.isin(top_set), other="Other")
        return out

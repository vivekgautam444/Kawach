"""Preprocessing pipeline for KAWACH.

Builds derived features, scales numeric columns, one-hot encodes the
categorical UPI flow, and produces a fixed-size numeric vector used by
both training and prediction. The fitted pipeline is saved with joblib so
training and prediction apply exactly the same transformations.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.pipeline import Pipeline

from backend.config import (
    PREPROCESSOR_PATH,
    MODEL_DIR,
)

# ---------------------------------------------------------------------------
# Column definitions (must match the dataset / prediction payload)
# ---------------------------------------------------------------------------
ORIGINAL_NUMERIC = [
    "amount",
    "hour",
    "transactions_last_10min",
    "user_avg_amount",
    "account_age_days",
]

BINARY_COLS = [
    "new_payee",
    "new_device",
    "location_mismatch",
]

CATEGORICAL_COLS = ["upi_flow"]

# Derived / engineered features
DERIVED_NUMERIC = [
    "amount_to_avg_ratio",          # amount / user_avg_amount
    "high_amount_indicator",        # amount > 10_000
    "new_beneficiary_indicator",    # new_payee == 1
    "new_device_indicator",         # new_device == 1
    "high_velocity_indicator",      # transactions_last_10min > 3
    "unusual_time_indicator",       # hour < 6 or hour > 22
    "new_account_indicator",        # account_age_days < 30
    "location_mismatch_indicator",  # location_mismatch == 1
    "collect_request_indicator",    # upi_flow == COLLECT
]

# Final feature groups fed to the model
SCALED_NUMERIC = ORIGINAL_NUMERIC + ["amount_to_avg_ratio"]
PASSTHROUGH_BINARY = BINARY_COLS + DERIVED_NUMERIC[1:]  # all binary indicators
ONEHOT_CATEGORICAL = CATEGORICAL_COLS

HIGH_AMOUNT_THRESHOLD = 10000.0
VELOCITY_THRESHOLD = 3
NEW_ACCOUNT_DAYS = 30
UNUSUAL_HOURS = (0, 5) + (23, 23)  # hour < 6 or hour == 23 (late night)


class FeatureEngineer(BaseEstimator, TransformerMixin):
    """Adds engineered derived features to a transaction DataFrame."""

    def fit(self, X, y=None):
        return self

    def transform(self, X):
        X = X.copy()

        # Avoid division by zero / missing average amounts
        avg = X["user_avg_amount"].replace(0, np.nan).fillna(1.0)
        X["amount_to_avg_ratio"] = X["amount"] / avg

        X["high_amount_indicator"] = (X["amount"] > HIGH_AMOUNT_THRESHOLD).astype(int)
        X["new_beneficiary_indicator"] = X["new_payee"].astype(int)
        X["new_device_indicator"] = X["new_device"].astype(int)
        X["high_velocity_indicator"] = (X["transactions_last_10min"] > VELOCITY_THRESHOLD).astype(int)
        X["unusual_time_indicator"] = ((X["hour"] < 6) | (X["hour"] > 22)).astype(int)
        X["new_account_indicator"] = (X["account_age_days"] < NEW_ACCOUNT_DAYS).astype(int)
        X["location_mismatch_indicator"] = X["location_mismatch"].astype(int)
        X["collect_request_indicator"] = (X["upi_flow"] == "COLLECT").astype(int)

        return X


def build_preprocessor():
    """Construct the scikit-learn preprocessing Pipeline."""
    preprocessor = Pipeline([
        ("feature_engineer", FeatureEngineer()),
        (
            "column_transform",
            ColumnTransformer([
                ("num", StandardScaler(), SCALED_NUMERIC),
                ("bin", "passthrough", PASSTHROUGH_BINARY),
                ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ONEHOT_CATEGORICAL),
            ], remainder="drop"),
        ),
    ])
    return preprocessor


def save_preprocessor(preprocessor):
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(preprocessor, PREPROCESSOR_PATH)


def load_preprocessor():
    if not os.path.exists(PREPROCESSOR_PATH):
        raise FileNotFoundError(f"Preprocessor not found at {PREPROCESSOR_PATH}. Train the model first.")
    return joblib.load(PREPROCESSOR_PATH)


def transform_input(preprocessor, df):
    """Transform a raw input DataFrame into the model-ready numeric matrix."""
    return preprocessor.transform(df)


def get_feature_names(preprocessor):
    """Return the final feature names after transformation (for explanations)."""
    try:
        ct = preprocessor.named_steps["column_transform"]
        num_names = list(SCALED_NUMERIC)
        bin_names = list(PASSTHROUGH_BINARY)
        cat_names = list(ct.named_transformers_["cat"].get_feature_names_out(ONEHOT_CATEGORICAL))
        return num_names + bin_names + cat_names
    except Exception:
        return None

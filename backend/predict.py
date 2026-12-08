"""Fraud prediction logic for KAWACH.

Loads the trained model + preprocessing pipeline once (not on every
request) and returns a fraud probability, risk classification and a
genuine, feature-based explanation. Never fabricates reasons.
"""

import os
import joblib
import numpy as np
import pandas as pd
from backend.config import (
    MODEL_PATH,
    PREPROCESSOR_PATH,
    RISK_LOW_THRESHOLD,
    RISK_MEDIUM_THRESHOLD,
)
from backend.preprocessing import (
    load_preprocessor,
    DERIVED_NUMERIC,
    PASSTHROUGH_BINARY,
    HIGH_AMOUNT_THRESHOLD,
    VELOCITY_THRESHOLD,
    NEW_ACCOUNT_DAYS,
)

_model = None
_preprocessor = None
_feature_names = None


def _load_artifacts():
    """Load model and preprocessor once (module level)."""
    global _model, _preprocessor, _feature_names
    if _model is None:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(
                f"Trained model not found at {MODEL_PATH}. Run backend/train_model.py first."
            )
        _model = joblib.load(MODEL_PATH)
    if _preprocessor is None:
        _preprocessor = load_preprocessor()
    if _feature_names is None:
        from backend.preprocessing import get_feature_names
        _feature_names = get_feature_names(_preprocessor)
    return _model, _preprocessor, _feature_names


def classify_risk(probability):
    """Map fraud probability (0-1) to a risk band using configurable thresholds."""
    pct = probability * 100
    if pct <= RISK_LOW_THRESHOLD * 100:
        return "LOW", pct
    if pct <= RISK_MEDIUM_THRESHOLD * 100:
        return "MEDIUM", pct
    return "HIGH", pct


def prediction_label(risk_level):
    return "Normal transaction" if risk_level == "LOW" else "Potentially Suspicious Transaction"


def _active_indicators(row):
    """Return a list of genuine, active risk indicators for a single transaction."""
    indicators = []
    amount = float(row["amount"])
    avg = float(row["user_avg_amount"])
    hour = int(row["hour"])
    new_payee = int(row["new_payee"])
    new_device = int(row["new_device"])
    velocity = int(row["transactions_last_10min"])
    location_mismatch = int(row["location_mismatch"])
    account_age = int(row["account_age_days"])
    upi_flow = str(row["upi_flow"])

    ratio = amount / avg if avg else float("inf")

    if new_payee == 1:
        indicators.append("New beneficiary detected")
    if new_device == 1:
        indicators.append("New device detected")
    if location_mismatch == 1:
        indicators.append("Location mismatch detected")
    if velocity > VELOCITY_THRESHOLD:
        indicators.append(f"High transaction velocity ({velocity} transactions in last 10 minutes)")
    if hour < 6 or hour > 22:
        indicators.append(f"Unusual transaction time ({hour}:00)")
    if account_age < NEW_ACCOUNT_DAYS:
        indicators.append(f"New account ({account_age} days old)")
    if upi_flow == "COLLECT":
        indicators.append("Collect-request (money request) transaction")
    if amount > HIGH_AMOUNT_THRESHOLD:
        indicators.append(f"High transaction amount (\u20b9{amount:,.0f})")
    if avg and ratio > 3:
        indicators.append(
            f"Transaction amount is {ratio:.1f}x the user's average "
            f"(\u20b9{avg:,.0f})"
        )
    elif avg and ratio > 1.5:
        indicators.append(
            f"Transaction amount is above the user's average "
            f"(\u20b9{amount:,.0f} vs \u20b9{avg:,.0f})"
        )

    return indicators


def _top_model_features(model, X_processed, feature_names, top_n=4):
    """Return the most influential features for this prediction.

    Uses feature_importances_ for tree models, or |coef_| for linear models
    (e.g. Logistic Regression), combined with the actual input value.
    Genuine model-driven explanation - no fabricated reasons.
    """
    try:
        if feature_names is None:
            return []
        row = np.asarray(X_processed).ravel()
        importances = getattr(model, "feature_importances_", None)
        if importances is None:
            coef = getattr(model, "coef_", None)
            if coef is not None:
                importances = np.asarray(coef).ravel()
        if importances is None:
            return []
        influence = np.abs(importances) * np.abs(row)
        order = np.argsort(influence)[::-1][:top_n]
        top = []
        for idx in order:
            if influence[idx] <= 0:
                continue
            top.append({
                "feature": feature_names[idx],
                "importance": float(importances[idx]),
                "influence": float(influence[idx]),
            })
        return top
    except Exception:
        return []


def _recommendation(risk_level, indicators):
    """Generate a genuine security recommendation based on risk and indicators."""
    base = (
        "Verify the beneficiary and transaction details before proceeding. "
        "If this transaction is unexpected, contact your bank through its "
        "official channel. Never share your UPI PIN, OTP or banking password."
    )
    if risk_level == "HIGH":
        return (
            "HIGH RISK: Do not proceed with this transaction until you have "
            "independently verified the beneficiary. " + base
        )
    if risk_level == "MEDIUM":
        return (
            "MEDIUM RISK: Exercise caution. Confirm the payee and purpose "
            "before authorising. " + base
        )
    return (
        "LOW RISK: Transaction appears consistent with normal behaviour. "
        + base
    )


def predict(transaction):
    """Predict fraud risk for a single transaction dict.

    Returns a dict with transaction_id, probability, risk percentage,
    risk level, prediction, reasons and recommendation.
    """
    model, preprocessor, feature_names = _load_artifacts()

    df = pd.DataFrame([transaction])

    # Basic type coercion to match training schema
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["hour"] = pd.to_numeric(df["hour"], errors="coerce")
    df["new_payee"] = pd.to_numeric(df["new_payee"], errors="coerce").fillna(0).astype(int)
    df["new_device"] = pd.to_numeric(df["new_device"], errors="coerce").fillna(0).astype(int)
    df["transactions_last_10min"] = pd.to_numeric(df["transactions_last_10min"], errors="coerce").fillna(0).astype(int)
    df["user_avg_amount"] = pd.to_numeric(df["user_avg_amount"], errors="coerce")
    df["location_mismatch"] = pd.to_numeric(df["location_mismatch"], errors="coerce").fillna(0).astype(int)
    df["account_age_days"] = pd.to_numeric(df["account_age_days"], errors="coerce")
    df["upi_flow"] = df["upi_flow"].astype(str)

    X_processed = preprocessor.transform(df)

    probability = float(model.predict_proba(X_processed)[0][1])
    risk_level, pct = classify_risk(probability)

    row = df.iloc[0]
    indicators = _active_indicators(row)
    top_features = _top_model_features(model, X_processed, feature_names)

    return {
        "transaction_id": str(transaction.get("transaction_id", "")),
        "fraud_probability": round(probability, 4),
        "risk_percentage": round(pct, 2),
        "risk_level": risk_level,
        "prediction": prediction_label(risk_level),
        "risk_indicators": indicators,
        "top_model_features": top_features,
        "recommendation": _recommendation(risk_level, indicators),
        "amount": float(row["amount"]),
        "upi_flow": str(row["upi_flow"]),
    }

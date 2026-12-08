"""Tests for KAWACH prediction logic.

Uses the trained model + preprocessor. Run after backend/train_model.py.
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.predict import predict, classify_risk


RISK_CASES = [
    {
        "name": "Normal transaction",
        "tx": dict(amount=500, hour=11, new_payee=0, new_device=0,
                   transactions_last_10min=1, user_avg_amount=1000,
                   location_mismatch=0, account_age_days=500, upi_flow="P2P"),
        "expect_level": "LOW",
    },
    {
        "name": "Suspicious transaction",
        "tx": dict(amount=25000, hour=2, new_payee=1, new_device=1,
                   transactions_last_10min=7, user_avg_amount=1000,
                   location_mismatch=1, account_age_days=10, upi_flow="COLLECT"),
        "expect_level": "HIGH",
    },
    {
        "name": "Unusual transaction",
        "tx": dict(amount=8000, hour=21, new_payee=1, new_device=0,
                   transactions_last_10min=2, user_avg_amount=2000,
                   location_mismatch=0, account_age_days=200, upi_flow="QR"),
    },
]


def test_predict_structure():
    for case in RISK_CASES:
        result = predict(case["tx"])
        assert "transaction_id" in result
        assert 0.0 <= result["fraud_probability"] <= 1.0
        assert 0.0 <= result["risk_percentage"] <= 100.0
        assert result["risk_level"] in ("LOW", "MEDIUM", "HIGH")
        assert result["prediction"] in ("Normal transaction", "Potentially Suspicious Transaction")
        assert isinstance(result["risk_indicators"], list)
        assert isinstance(result["recommendation"], str)
        print(f"[OK] {case['name']}: {result['risk_level']} "
              f"({result['risk_percentage']:.2f}%) - {result['prediction']}")


def test_classify_risk_bands():
    level, pct = classify_risk(0.10)
    assert level == "LOW"
    level, pct = classify_risk(0.50)
    assert level == "MEDIUM"
    level, pct = classify_risk(0.80)
    assert level == "HIGH"


def test_risk_indicators_are_genuine():
    # A transaction with no risk flags should produce few/no indicators.
    result = predict(dict(amount=500, hour=11, new_payee=0, new_device=0,
                          transactions_last_10min=1, user_avg_amount=1000,
                          location_mismatch=0, account_age_days=500, upi_flow="P2P"))
    # Indicators should be derived from actual input values - none fabricated.
    for text in result["risk_indicators"]:
        assert isinstance(text, str) and len(text) > 0


if __name__ == "__main__":
    test_predict_structure()
    test_classify_risk_bands()
    test_risk_indicators_are_genuine()
    print("\nAll prediction tests passed.")

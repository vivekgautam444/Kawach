r"""Tests for KAWACH REST API.

Requires the trained model to exist (run backend/train_model.py first).
Run with the repo root on PYTHONPATH, e.g.:
    $env:PYTHONPATH="D:\KAWACH"; python tests\test_api.py
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app import app


SUSPICIOUS_TX = {
    "transaction_id": "TEST000001",
    "amount": 25000,
    "hour": 2,
    "new_payee": 1,
    "new_device": 1,
    "transactions_last_10min": 7,
    "user_avg_amount": 1000,
    "location_mismatch": 1,
    "account_age_days": 10,
    "upi_flow": "COLLECT",
}

NORMAL_TX = {
    "transaction_id": "TEST000002",
    "amount": 500,
    "hour": 11,
    "new_payee": 0,
    "new_device": 0,
    "transactions_last_10min": 1,
    "user_avg_amount": 1000,
    "location_mismatch": 0,
    "account_age_days": 500,
    "upi_flow": "P2P",
}


def test_health():
    client = app.test_client()
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.get_json()
    assert "status" in data
    print("[OK] /api/health ->", data["status"])


def test_predict_valid():
    client = app.test_client()
    res = client.post("/api/predict", json=SUSPICIOUS_TX)
    assert res.status_code == 200, res.get_json()
    data = res.get_json()
    assert data["transaction_id"] == "TEST000001"
    assert 0 <= data["fraud_probability"] <= 1
    assert data["risk_level"] in ("LOW", "MEDIUM", "HIGH")
    assert isinstance(data["risk_indicators"], list)
    print(f"[OK] /api/predict suspicious -> {data['risk_level']} "
          f"({data['risk_percentage']}%)")


def test_predict_missing_field():
    client = app.test_client()
    bad = dict(SUSPICIOUS_TX)
    del bad["amount"]
    res = client.post("/api/predict", json=bad)
    assert res.status_code == 400
    print("[OK] /api/predict missing field -> 400")


def test_predict_negative_amount():
    client = app.test_client()
    bad = dict(SUSPICIOUS_TX, amount=-100)
    res = client.post("/api/predict", json=bad)
    assert res.status_code == 400
    print("[OK] /api/predict negative amount -> 400")


def test_dashboard():
    client = app.test_client()
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    data = res.get_json()
    assert "stats" in data
    s = data["stats"]
    for key in ("total_transactions", "normal_transactions", "suspicious_transactions",
                "high_risk", "medium_risk", "low_risk"):
        assert key in s
    print("[OK] /api/dashboard ->", s)


def test_transactions_list():
    client = app.test_client()
    res = client.get("/api/transactions?per_page=5")
    assert res.status_code == 200
    data = res.get_json()
    assert "transactions" in data
    assert "pagination" in data
    print(f"[OK] /api/transactions -> {data['pagination']['total']} records")


def test_transaction_detail_not_found():
    client = app.test_client()
    res = client.get("/api/transactions/NONEXISTENT")
    assert res.status_code == 404
    print("[OK] /api/transactions/<id> not found -> 404")


def test_model_performance():
    client = app.test_client()
    res = client.get("/api/model-performance")
    assert res.status_code == 200
    data = res.get_json()
    assert data.get("selected_model")
    assert data.get("accuracy") is not None
    print(f"[OK] /api/model-performance -> {data['selected_model']}")


def test_train_without_admin():
    client = app.test_client()
    res = client.post("/api/train")
    assert res.status_code == 401
    print("[OK] /api/train without admin key -> 401")


if __name__ == "__main__":
    test_health()
    test_predict_valid()
    test_predict_missing_field()
    test_predict_negative_amount()
    test_dashboard()
    test_transactions_list()
    test_transaction_detail_not_found()
    test_model_performance()
    test_train_without_admin()
    print("\nAll API tests passed.")

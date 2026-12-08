"""SQLAlchemy models for KAWACH.

Stores anonymised transaction records only. No UPI PINs, OTPs,
banking passwords or card CVVs are ever stored.
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from sqlalchemy.sql import func
from backend.database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String(64), unique=True, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    hour = Column(Integer, nullable=False)
    new_payee = Column(Integer, nullable=False)          # 0 / 1
    new_device = Column(Integer, nullable=False)         # 0 / 1
    transactions_last_10min = Column(Integer, nullable=False)
    user_avg_amount = Column(Float, nullable=False)
    location_mismatch = Column(Integer, nullable=False)  # 0 / 1
    account_age_days = Column(Integer, nullable=False)
    upi_flow = Column(String(16), nullable=False)        # P2P / QR / COLLECT
    fraud_probability = Column(Float, nullable=False)
    risk_level = Column(String(16), nullable=False)      # LOW / MEDIUM / HIGH
    prediction = Column(String(32), nullable=False)      # Normal / Potentially Suspicious
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def to_dict(self):
        return {
            "id": self.id,
            "transaction_id": self.transaction_id,
            "amount": self.amount,
            "hour": self.hour,
            "new_payee": self.new_payee,
            "new_device": self.new_device,
            "transactions_last_10min": self.transactions_last_10min,
            "user_avg_amount": self.user_avg_amount,
            "location_mismatch": self.location_mismatch,
            "account_age_days": self.account_age_days,
            "upi_flow": self.upi_flow,
            "fraud_probability": self.fraud_probability,
            "risk_level": self.risk_level,
            "prediction": self.prediction,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ModelMetrics(Base):
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(64), nullable=False)
    accuracy = Column(Float)
    precision = Column(Float)
    recall = Column(Float)
    f1_score = Column(Float)
    roc_auc = Column(Float)
    training_size = Column(Integer)
    testing_size = Column(Integer)
    confusion_matrix = Column(Text)   # JSON string
    dataset_note = Column(Text)       # synthetic demonstration dataset
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    def to_dict(self):
        import json
        return {
            "id": self.id,
            "model_name": self.model_name,
            "accuracy": self.accuracy,
            "precision": self.precision,
            "recall": self.recall,
            "f1_score": self.f1_score,
            "roc_auc": self.roc_auc,
            "training_size": self.training_size,
            "testing_size": self.testing_size,
            "confusion_matrix": json.loads(self.confusion_matrix) if self.confusion_matrix else None,
            "dataset_note": self.dataset_note,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

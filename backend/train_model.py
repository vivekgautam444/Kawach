"""ML training pipeline for KAWACH.

Trains and compares Logistic Regression, Decision Tree and Random Forest
on the synthetic UPI dataset. Selects the best model by F1-score (not
accuracy alone, because the classes are imbalanced), saves the model and
preprocessing pipeline with joblib, and persists evaluation metrics.

IMPORTANT: The dataset is synthetic demonstration data. Results do not
represent actual bank-level fraud detection performance.
"""

import os
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)

from backend.config import (
    DATA_PATH,
    MODEL_PATH,
    PREPROCESSOR_PATH,
    METRICS_PATH,
    MODEL_DIR,
)
from backend.preprocessing import (
    build_preprocessor,
    save_preprocessor,
    load_preprocessor,
    ORIGINAL_NUMERIC,
    BINARY_COLS,
    CATEGORICAL_COLS,
)
from backend.database import init_db, SessionLocal
from backend.models import ModelMetrics

RANDOM_SEED = 42
TEST_SIZE = 0.2

# NOTE
DATASET_NOTE = (
    "Evaluation results are based on the synthetic demonstration dataset "
    "kawach_upi_transactions_dataset.csv (approx. 5,000 synthetic UPI "
    "transaction records). They do not represent actual bank-level fraud "
    "detection performance."
)


def load_and_validate_data(path):
    """Load the CSV and run basic validation."""
    if not os.path.exists(path):
        raise FileNotFoundError(f"Dataset not found: {path}")

    df = pd.read_csv(path)

    # Missing values
    missing = df.isnull().sum()
    if missing.any():
        raise ValueError(f"Dataset contains missing values:\n{missing[missing > 0]}")

    # Duplicates
    dups = int(df.duplicated().sum())
    if dups:
        df = df.drop_duplicates()

    # Required columns
    required = ORIGINAL_NUMERIC + BINARY_COLS + CATEGORICAL_COLS + ["is_fraud", "transaction_id"]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Dataset missing required columns: {missing_cols}")

    return df


def prepare_features(df):
    """Split into feature matrix X and target y, encode categorical target."""
    X = df.drop(columns=["is_fraud", "transaction_id"]).copy()
    y = df["is_fraud"].astype(int).values
    return X, y


def evaluate_model(name, model, X_test, y_test):
    """Compute standard classification metrics."""
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1] if hasattr(model, "predict_proba") else y_pred

    acc = accuracy_score(y_test, y_pred)
    prec = precision_score(y_test, y_pred, zero_division=0)
    rec = recall_score(y_test, y_pred, zero_division=0)
    f1 = f1_score(y_test, y_pred, zero_division=0)
    try:
        auc = roc_auc_score(y_test, y_proba)
    except Exception:
        auc = None
    cm = confusion_matrix(y_test, y_pred).tolist()

    return {
        "model_name": name,
        "accuracy": round(float(acc), 4),
        "precision": round(float(prec), 4),
        "recall": round(float(rec), 4),
        "f1_score": round(float(f1), 4),
        "roc_auc": round(float(auc), 4) if auc is not None else None,
        "confusion_matrix": cm,
    }


def train():
    print("[KAWACH] Loading dataset...")
    df = load_and_validate_data(DATA_PATH)
    print(f"[KAWACH] Loaded {len(df)} records. Fraud cases: {int((df['is_fraud'] == 1).sum())}")

    X, y = prepare_features(df)

    # Stratified train/test split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_SEED, stratify=y
    )

    # Fit preprocessing on training data only
    print("[KAWACH] Fitting preprocessing pipeline...")
    preprocessor = build_preprocessor()
    X_train_processed = preprocessor.fit_transform(X_train)
    X_test_processed = preprocessor.transform(X_test)

    # Candidate models
    models = {
        "Logistic Regression": LogisticRegression(max_iter=2000, class_weight="balanced", random_state=RANDOM_SEED),
        "Decision Tree": DecisionTreeClassifier(class_weight="balanced", random_state=RANDOM_SEED),
        "Random Forest": RandomForestClassifier(
            n_estimators=200, max_depth=None, class_weight="balanced", random_state=RANDOM_SEED, n_jobs=-1
        ),
    }

    results = []
    trained = {}

    print("[KAWACH] Training models...")
    for name, model in models.items():
        model.fit(X_train_processed, y_train)
        metrics = evaluate_model(name, model, X_test_processed, y_test)
        results.append(metrics)
        trained[name] = model
        print(
            f"  {name}: accuracy={metrics['accuracy']} "
            f"precision={metrics['precision']} recall={metrics['recall']} "
            f"f1={metrics['f1_score']} roc_auc={metrics['roc_auc']}"
        )

    # Select best by F1-score (not accuracy alone)
    results.sort(key=lambda r: r["f1_score"], reverse=True)
    best = results[0]
    best_model = trained[best["model_name"]]
    print(f"\n[KAWACH] Best model: {best['model_name']} (f1={best['f1_score']})")

    # Save artifacts
    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(best_model, MODEL_PATH)
    save_preprocessor(preprocessor)

    metrics_payload = {
        "selected_model": best["model_name"],
        "dataset_note": DATASET_NOTE,
        "dataset_rows": int(len(df)),
        "training_size": int(len(X_train)),
        "testing_size": int(len(X_test)),
        "comparison": results,
        "best": best,
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics_payload, f, indent=2)

    # Persist best-model metrics to the database
    init_db()
    db = SessionLocal()
    try:
        row = ModelMetrics(
            model_name=best["model_name"],
            accuracy=best["accuracy"],
            precision=best["precision"],
            recall=best["recall"],
            f1_score=best["f1_score"],
            roc_auc=best["roc_auc"],
            training_size=int(len(X_train)),
            testing_size=int(len(X_test)),
            confusion_matrix=json.dumps(best["confusion_matrix"]),
            dataset_note=DATASET_NOTE,
        )
        db.add(row)
        db.commit()
        print("[KAWACH] Metrics saved to database.")
    finally:
        db.close()

    print(f"[KAWACH] Model saved -> {MODEL_PATH}")
    print(f"[KAWACH] Preprocessor saved -> {PREPROCESSOR_PATH}")
    print(f"[KAWACH] Metrics saved -> {METRICS_PATH}")
    return metrics_payload


if __name__ == "__main__":
    train()

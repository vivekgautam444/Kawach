"""KAWACH backend - Flask REST API.

Endpoints:
  POST   /api/predict            - Fraud risk prediction
  GET    /api/dashboard          - Dashboard statistics
  GET    /api/transactions       - Transaction history (with filters/search)
  GET    /api/transactions/<id>  - Single transaction details
  GET    /api/analytics          - Analytics data for charts
  GET    /api/model-performance  - ML evaluation metrics
  GET    /api/health             - Backend health / model status
  POST   /api/train              - Admin-protected model retraining

Transaction records are stored in SQLite (dev) / PostgreSQL (prod).
Never store UPI PINs, OTPs, banking passwords or card CVVs.
"""

import os
import json
import logging
from datetime import datetime, timedelta

from flask import Flask, request, jsonify
from flask_cors import CORS
from sqlalchemy import text

from backend.config import (
    CORS_ORIGINS,
    ADMIN_API_KEY,
    DEBUG,
    HOST,
    PORT,
    SECRET_KEY,
)
from backend.database import init_db, SessionLocal, engine
from backend.models import Transaction, ModelMetrics
from backend.predict import predict, classify_risk, _load_artifacts
from backend.train_model import train

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("kawach")

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = SECRET_KEY

cors_origins = [o.strip() for o in CORS_ORIGINS.split(",") if o.strip()]
CORS(app, origins=cors_origins if cors_origins else "*")

# Initialise database on startup
with app.app_context():
    try:
        init_db()
        logger.info("Database initialised.")
    except Exception as exc:
        logger.exception("Database initialisation failed: %s", exc)

# Load model + preprocessor at startup (fail gracefully so health endpoint reports status)
try:
    _load_artifacts()
    logger.info("ML model and preprocessor loaded at startup.")
except Exception as exc:
    logger.warning("ML model not loaded at startup: %s", exc)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _admin_authorised():
    key = request.headers.get("X-Admin-Key") or request.args.get("admin_key")
    return key == ADMIN_API_KEY


def _risk_band_counts(rows):
    counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
    for r in rows:
        level = (r.risk_level or "LOW").upper()
        if level in counts:
            counts[level] += 1
    return counts


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    model_loaded = False
    try:
        _load_artifacts()
        model_loaded = True
    except Exception:
        model_loaded = False
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        db_ok = True
    except Exception:
        db_ok = False
    return jsonify({
        "status": "ok" if (model_loaded and db_ok) else "degraded",
        "model_loaded": model_loaded,
        "database_connected": db_ok,
        "service": "KAWACH UPI Fraud Detection API",
    }), 200


# ---------------------------------------------------------------------------
# Predict
# ---------------------------------------------------------------------------
@app.post("/api/predict")
def api_predict():
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        return jsonify({"error": "Invalid JSON body"}), 400

    # Required fields
    required = [
        "amount", "hour", "new_payee", "new_device",
        "transactions_last_10min", "user_avg_amount",
        "location_mismatch", "account_age_days", "upi_flow",
    ]
    missing = [f for f in required if f not in data or data[f] == "" or data[f] is None]
    if missing:
        return jsonify({"error": f"Missing required fields: {', '.join(missing)}"}), 400

    # Validate amounts (no negatives)
    try:
        amount = float(data["amount"])
        avg_amount = float(data["user_avg_amount"])
    except (TypeError, ValueError):
        return jsonify({"error": "Amount and user average amount must be numeric"}), 400
    if amount < 0 or avg_amount < 0:
        return jsonify({"error": "Amounts must not be negative"}), 400

    # Validate ranges
    try:
        hour = int(data["hour"])
        account_age = int(data["account_age_days"])
        velocity = int(data["transactions_last_10min"])
    except (TypeError, ValueError):
        return jsonify({"error": "hour, account_age_days and transactions_last_10min must be integers"}), 400
    if not (0 <= hour <= 23):
        return jsonify({"error": "hour must be between 0 and 23"}), 400
    if account_age < 0:
        return jsonify({"error": "account_age_days must not be negative"}), 400
    if velocity < 0:
        return jsonify({"error": "transactions_last_10min must not be negative"}), 400

    upi_flow = str(data["upi_flow"]).upper()
    if upi_flow not in ("P2P", "QR", "COLLECT"):
        return jsonify({"error": "upi_flow must be one of: P2P, QR, COLLECT"}), 400

    transaction_id = str(data.get("transaction_id") or f"KAWACH{int(datetime.utcnow().timestamp()*1000)}")

    payload = {
        "transaction_id": transaction_id,
        "amount": amount,
        "hour": hour,
        "new_payee": int(data["new_payee"]),
        "new_device": int(data["new_device"]),
        "transactions_last_10min": velocity,
        "user_avg_amount": avg_amount,
        "location_mismatch": int(data["location_mismatch"]),
        "account_age_days": account_age,
        "upi_flow": upi_flow,
    }

    try:
        result = predict(payload)
    except FileNotFoundError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception as exc:
        logger.exception("Prediction failed: %s", exc)
        return jsonify({"error": "Prediction service error"}), 500

    # Persist to database (non-fatal if it fails)
    db = None
    try:
        db = SessionLocal()
        record = Transaction(
            transaction_id=result["transaction_id"],
            amount=result["amount"],
            hour=hour,
            new_payee=payload["new_payee"],
            new_device=payload["new_device"],
            transactions_last_10min=velocity,
            user_avg_amount=avg_amount,
            location_mismatch=payload["location_mismatch"],
            account_age_days=account_age,
            upi_flow=upi_flow,
            fraud_probability=result["fraud_probability"],
            risk_level=result["risk_level"],
            prediction=result["prediction"],
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception as exc:
        logger.exception("Failed to persist transaction: %s", exc)
        if db is not None:
            db.rollback()
        # Prediction still returned; persistence failure is non-fatal
    finally:
        if db is not None:
            db.close()

    return jsonify(result), 200


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.get("/api/dashboard")
def api_dashboard():
    db = SessionLocal()
    try:
        rows = db.query(Transaction).order_by(Transaction.created_at.desc()).all()
        total = len(rows)
        risk_counts = _risk_band_counts(rows)
        suspicious = sum(1 for r in rows if r.prediction and "Suspicious" in r.prediction)
        normal = total - suspicious

        recent = rows[:10]
        recent_suspicious = [r for r in recent if r.prediction and "Suspicious" in r.prediction]

        stats = {
            "total_transactions": total,
            "normal_transactions": normal,
            "suspicious_transactions": suspicious,
            "high_risk": risk_counts["HIGH"],
            "medium_risk": risk_counts["MEDIUM"],
            "low_risk": risk_counts["LOW"],
        }
        return jsonify({
            "stats": stats,
            "recent_suspicious": [r.to_dict() for r in recent_suspicious],
        }), 200
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Transactions history
# ---------------------------------------------------------------------------
@app.get("/api/transactions")
def api_transactions():
    db = SessionLocal()
    try:
        query = db.query(Transaction)

        # Search by transaction ID
        search = request.args.get("search", "").strip()
        if search:
            query = query.filter(Transaction.transaction_id.ilike(f"%{search}%"))

        # Filter by risk level
        risk = request.args.get("risk", "").strip().upper()
        if risk in ("LOW", "MEDIUM", "HIGH"):
            query = query.filter(Transaction.risk_level == risk)

        # Filter by date (YYYY-MM-DD)
        date_filter = request.args.get("date", "").strip()
        if date_filter:
            try:
                target = datetime.strptime(date_filter, "%Y-%m-%d").date()
                next_day = target + timedelta(days=1)
                query = query.filter(
                    Transaction.created_at >= target,
                    Transaction.created_at < next_day,
                )
            except ValueError:
                pass  # ignore invalid date

        # Sort
        sort = request.args.get("sort", "created_at").strip()
        direction = request.args.get("dir", "desc").strip().lower()
        if sort == "amount_asc":
            order_col = Transaction.amount.asc()
        elif sort == "amount_desc":
            order_col = Transaction.amount.desc()
        elif sort == "created_at_asc" or direction == "asc":
            order_col = Transaction.created_at.asc()
        else:
            order_col = Transaction.created_at.desc()
        query = query.order_by(order_col)

        # Pagination
        try:
            page = max(int(request.args.get("page", 1)), 1)
            per_page = min(max(int(request.args.get("per_page", 20)), 1), 100)
        except ValueError:
            page, per_page = 1, 20

        total = query.count()
        rows = query.offset((page - 1) * per_page).limit(per_page).all()

        return jsonify({
            "transactions": [r.to_dict() for r in rows],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page if per_page else 0,
            },
        }), 200
    finally:
        db.close()


@app.get("/api/transactions/<transaction_id>")
def api_transaction_detail(transaction_id):
    db = SessionLocal()
    try:
        row = db.query(Transaction).filter_by(transaction_id=transaction_id).first()
        if not row:
            return jsonify({"error": "Transaction not found"}), 404
        return jsonify(row.to_dict()), 200
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------
@app.get("/api/analytics")
def api_analytics():
    db = SessionLocal()
    try:
        rows = db.query(Transaction).all()
        total = len(rows)

        normal = sum(1 for r in rows if r.prediction and "Suspicious" not in r.prediction)
        suspicious = total - normal

        risk_counts = _risk_band_counts(rows)

        # Transactions by hour
        hour_counts = {str(h): 0 for h in range(24)}
        for r in rows:
            hour_counts[str(r.hour)] = hour_counts.get(str(r.hour), 0) + 1

        # UPI flow distribution
        flow_counts = {}
        for r in rows:
            flow_counts[r.upi_flow] = flow_counts.get(r.upi_flow, 0) + 1

        # Amount distribution buckets
        amount_buckets = {
            "0-500": 0, "500-1000": 0, "1000-5000": 0,
            "5000-10000": 0, "10000-25000": 0, "25000+": 0,
        }
        for r in rows:
            amt = r.amount
            if amt < 500:
                amount_buckets["0-500"] += 1
            elif amt < 1000:
                amount_buckets["500-1000"] += 1
            elif amt < 5000:
                amount_buckets["1000-5000"] += 1
            elif amt < 10000:
                amount_buckets["5000-10000"] += 1
            elif amt < 25000:
                amount_buckets["10000-25000"] += 1
            else:
                amount_buckets["25000+"] += 1

        # Daily activity (last 14 days)
        today = datetime.utcnow().date()
        daily = {}
        for i in range(13, -1, -1):
            d = today - timedelta(days=i)
            daily[d.isoformat()] = 0
        for r in rows:
            if r.created_at:
                d = r.created_at.date().isoformat()
                if d in daily:
                    daily[d] += 1

        return jsonify({
            "total_transactions": total,
            "normal_vs_suspicious": {"normal": normal, "suspicious": suspicious},
            "risk_distribution": risk_counts,
            "transactions_by_hour": hour_counts,
            "amount_distribution": amount_buckets,
            "upi_flow_distribution": flow_counts,
            "daily_activity": daily,
        }), 200
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Model performance
# ---------------------------------------------------------------------------
@app.get("/api/model-performance")
def api_model_performance():
    # Prefer stored DB metrics, fall back to metrics JSON file
    db = SessionLocal()
    try:
        row = db.query(ModelMetrics).order_by(ModelMetrics.created_at.desc()).first()
        if row:
            payload = row.to_dict()
            payload["selected_model"] = payload.get("model_name")
            return jsonify(payload), 200
    except Exception:
        pass
    finally:
        db.close()

    metrics_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "kawach_metrics.json")
    metrics_path = os.path.abspath(metrics_path)
    if os.path.exists(metrics_path):
        with open(metrics_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        best = data.get("best", {})
        return jsonify({
            "selected_model": data.get("selected_model") or best.get("model_name"),
            "dataset_note": data.get("dataset_note"),
            "training_size": data.get("training_size"),
            "testing_size": data.get("testing_size"),
            "accuracy": data.get("best", {}).get("accuracy"),
            "precision": data.get("best", {}).get("precision"),
            "recall": data.get("best", {}).get("recall"),
            "f1_score": data.get("best", {}).get("f1_score"),
            "roc_auc": data.get("best", {}).get("roc_auc"),
            "confusion_matrix": data.get("best", {}).get("confusion_matrix"),
            "comparison": data.get("comparison"),
        }), 200

    return jsonify({"error": "Model performance data not available. Train the model first."}), 404


# ---------------------------------------------------------------------------
# Train (admin protected)
# ---------------------------------------------------------------------------
@app.post("/api/train")
def api_train():
    if not _admin_authorised():
        return jsonify({"error": "Unauthorized. Admin key required."}), 401
    try:
        result = train()
        return jsonify({
            "message": "Model retrained successfully",
            "selected_model": result["selected_model"],
            "best": result["best"],
        }), 200
    except Exception as exc:
        logger.exception("Training failed: %s", exc)
        return jsonify({"error": f"Training failed: {exc}"}), 500


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------
@app.get("/api/transactions/export.csv")
def api_export_csv():
    import csv
    import io
    db = SessionLocal()
    try:
        rows = db.query(Transaction).order_by(Transaction.created_at.desc()).all()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "transaction_id", "created_at", "amount", "hour", "upi_flow",
            "new_payee", "new_device", "transactions_last_10min",
            "user_avg_amount", "location_mismatch", "account_age_days",
            "fraud_probability", "risk_level", "prediction",
        ])
        for r in rows:
            writer.writerow([
                r.transaction_id, r.created_at, r.amount, r.hour, r.upi_flow,
                r.new_payee, r.new_device, r.transactions_last_10min,
                r.user_avg_amount, r.location_mismatch, r.account_age_days,
                r.fraud_probability, r.risk_level, r.prediction,
            ])
        csv_data = output.getvalue()
        return csv_data, 200, {
            "Content-Type": "text/csv",
            "Content-Disposition": 'attachment; filename="kawach_transactions.csv"',
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# PDF report
# ---------------------------------------------------------------------------
@app.get("/api/report/<transaction_id>")
def api_report(transaction_id):
    """Generate a PDF report for a given transaction."""
    from fpdf import FPDF
    db = SessionLocal()
    try:
        row = db.query(Transaction).filter_by(transaction_id=transaction_id).first()
        if not row:
            return jsonify({"error": "Transaction not found"}), 404

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 16)
        pdf.set_text_color(40, 60, 80)
        pdf.cell(0, 10, "KAWACH - Transaction Analysis Report", new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(0, 8, "UPI Fraud Detection & Risk Analysis System", new_x="LMARGIN", new_y="NEXT", align="C")
        pdf.ln(6)

        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(40, 60, 80)
        pdf.cell(0, 8, "Transaction Details", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(60, 70, 90)
        details = [
            ("Transaction ID", row.transaction_id),
            ("Amount", f"₹{row.amount:,.2f}"),
            ("UPI flow", row.upi_flow),
            ("Transaction hour", f"{row.hour}:00"),
            ("Account age (days)", str(row.account_age_days)),
            ("Date / time", row.created_at.isoformat() if row.created_at else "—"),
            ("", ""),
        ]
        for k, v in details:
            if k:
                pdf.set_font("Helvetica", "B", 10)
                pdf.cell(55, 7, k)
                pdf.set_font("Helvetica", "", 10)
                pdf.cell(0, 7, v, new_x="LMARGIN", new_y="NEXT")
            else:
                pdf.ln(3)

        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Risk Assessment", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.cell(55, 7, "Fraud probability")
        pdf.cell(0, 7, f"{row.fraud_probability * 100:.2f}%", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(55, 7, "Risk percentage")
        pdf.cell(0, 7, f"{row.fraud_probability * 100:.2f}%", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(55, 7, "Risk level")
        pdf.cell(0, 7, row.risk_level, new_x="LMARGIN", new_y="NEXT")
        pdf.cell(55, 7, "Prediction")
        pdf.cell(0, 7, row.prediction, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)

        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, "Security Recommendation", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 7,
            "Verify the beneficiary and transaction details before proceeding. "
            "If this transaction is unexpected, contact the bank through its official channel. "
            "Never share your UPI PIN, OTP or banking password with anyone. "
            "A UPI PIN is used to authorise payments, not to receive money.")
        pdf.ln(4)

        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(120, 130, 150)
        pdf.multi_cell(0, 6,
            "IMPORTANT: This report is generated from a model trained on synthetic demonstration data. "
            "The estimated risk score is not a guarantee of real-world fraud. KAWACH is a "
            "transaction risk-analysis prototype and does not access or block real bank payments.")

        pdf_bytes = pdf.output(dest="S").encode("latin-1")
        return pdf_bytes, 200, {
            "Content-Type": "application/pdf",
            "Content-Disposition": f'attachment; filename="kawach_report_{transaction_id}.pdf"',
        }
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=DEBUG)

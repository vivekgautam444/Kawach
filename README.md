# KAWACH – Intelligent ML-Based UPI Fraud Detection and Risk Analysis System

> **Your Digital Shield Against UPI Fraud**

KAWACH is a complete, full-stack web application that analyses UPI transaction details, detects potentially fraudulent or suspicious transactions, calculates fraud risk probabilities, and provides explainable risk indicators and security recommendations.

It is built as a professional fintech/cybersecurity dashboard: dark navy theme, glassmorphism cards, interactive Chart.js graphs, responsive layout, REST API backend, SQLite database (dev), trained ML model (joblib), and deployment configuration for Vercel (frontend) plus a Python backend host.

> **Important:** The included dataset and model are **synthetic demonstration data**. Results do **not** represent actual bank-level fraud detection. KAWACH is a transaction risk-analysis prototype — it never requests UPI PINs, OTPs, banking passwords or card CVVs, and it does not access or block real payments.

---

## Table of Contents

1. [Features](#features)
2. [Technology Stack](#technology-stack)
3. [Project Structure](#project-structure)
4. [Dataset](#dataset)
5. [Machine Learning Pipeline](#machine-learning-pipeline)
6. [Installation & Setup](#installation--setup)
7. [Training the Model](#training-the-model)
8. [Running the Application](#running-the-application)
9. [Backend API](#backend-api)
10. [Deployment](#deployment)
11. [Testing](#testing)
12. [Security](#security)
13. [Limitations](#limitations)
14. [Future Improvements](#future-improvements)
15. [License](#license)

---

## Features

- **Real-time transaction risk prediction** – fraud probability, risk % (0–100%), risk level (Low/Medium/High), prediction label.
- **Explainable indicators** – genuine, feature-based reasons (new beneficiary, new device, location mismatch, velocity, unusual time, new account, amount-to-average ratio, collect request) plus top model features.
- **Security recommendations** – tailored to risk level.
- **Transaction history** – search, filter by risk level/date, sort by amount, pagination, CSV export, view details.
- **Dashboard** – live stats (total, normal, suspicious, high/medium/low risk) and recent suspicious activity computed from stored records.
- **Analytics** – Chart.js graphs: risk distribution, normal vs suspicious, transactions by hour, amount distribution, UPI flow, daily activity.
- **Model performance page** – accuracy, precision, recall, F1-score, ROC-AUC, confusion matrix, model comparison.
- **PDF report generation** – per-transaction analysis report.
- **REST API** – `/api/predict`, `/api/dashboard`, `/api/transactions`, `/api/analytics`, `/api/model-performance`, `/api/health`, admin-protected `/api/train`.
- **Persistent database** – SQLite (local) / PostgreSQL or Supabase (production via `DATABASE_URL`).
- **Responsive UI** – sidebar navigation, mobile menu, toasts, loading states.

---

## Technology Stack

| Layer | Technology |
|-------|------------|
| Frontend | HTML5, CSS3 (Tailwind via CDN + custom `css/style.css`), JavaScript, Chart.js, Font Awesome |
| Backend | Python, Flask, Flask-CORS |
| Data | Pandas, NumPy |
| ML | Scikit-learn (Logistic Regression, Decision Tree, Random Forest), Joblib |
| Database | SQLAlchemy + SQLite (dev); PostgreSQL/Supabase via `DATABASE_URL` (prod) |
| PDF reports | fpdf2 |
| Deployment | Vercel (frontend), Python-compatible host (backend) |

---

## Project Structure

```
KAWACH/
├── backend/
│   ├── app.py              # Flask REST API
│   ├── config.py           # Configuration (env vars)
│   ├── database.py         # SQLAlchemy setup
│   ├── models.py           # Transaction & ModelMetrics models
│   ├── preprocessing.py    # Feature engineering + preprocessing pipeline
│   ├── predict.py          # Prediction + genuine explanations
│   ├── train_model.py      # Model training, comparison, selection
│   └── requirements.txt
├── frontend/
│   ├── index.html          # Landing page
│   ├── dashboard.html      # Dashboard
│   ├── analysis.html       # Transaction analysis + result
│   ├── history.html        # Transaction history
│   ├── analytics.html      # Chart.js analytics
│   ├── model.html          # Model performance
│   ├── css/style.css
│   ├── js/app.js           # Shared module (API, toasts, formatting)
│   ├── js/dashboard.js
│   ├── js/analysis.js
│   ├── js/history.js
│   └── js/analytics.js
├── data/
│   └── kawach_upi_transactions_dataset.csv   # synthetic dataset
├── models/
│   ├── kawach_model.joblib         # trained model
│   ├── kawach_preprocessor.joblib  # preprocessing pipeline
│   └── kawach_metrics.json         # evaluation metrics
├── reports/                    # generated PDF reports
├── tests/
│   ├── test_api.py
│   └── test_prediction.py
├── .gitignore
├── README.md
└── vercel.json                 # Vercel frontend deployment config
```

---

## Dataset

- File: `data/kawach_upi_transactions_dataset.csv` (~5,000 synthetic UPI records).
- Columns: `transaction_id`, `amount`, `hour`, `new_payee`, `new_device`, `transactions_last_10min`, `user_avg_amount`, `location_mismatch`, `account_age_days`, `upi_flow`, `is_fraud`.
- Target: `is_fraud` (0 = normal, 1 = potentially fraudulent).
- **This is synthetic demonstration data.** No real user or bank data is used.

Dataset validation performed in training: missing values checked, duplicates removed, required columns verified.

---

## Machine Learning Pipeline

1. **Preprocessing** – missing-value validation, duplicate handling, categorical encoding (OneHot for `upi_flow`), numeric scaling (`StandardScaler`).
2. **Feature engineering** – amount-to-average ratio, high-amount indicator, new beneficiary/device indicators, high-velocity indicator, unusual-time indicator, new-account indicator, location-mismatch indicator, collect-request indicator.
3. **Training & comparison** – Logistic Regression, Decision Tree, Random Forest compared on accuracy, precision, recall, F1-score and ROC-AUC. Selection is by **F1-score** (not accuracy alone, because classes are imbalanced).
4. **Artifacts** – best model saved to `models/kawach_model.joblib`, preprocessing pipeline to `models/kawach_preprocessor.joblib`, metrics to `models/kawach_metrics.json` and the `model_metrics` table.
5. **Prediction** – model + preprocessor loaded once at startup (not retrained per request). Risk bands configurable via env: Low 0–29%, Medium 30–69%, High 70–100%.

**Model selection note:** On the synthetic dataset, Logistic Regression achieved the best F1-score and fraud recall, so it is the selected model. Random Forest was compared but underperformed on fraud recall for this data. Results are dataset-specific and not representative of real-world performance.

---

## Installation & Setup

### Prerequisites

- Python 3.9+ (tested on 3.13)
- pip

### 1. Clone / open the project

```powershell
# The project folder is D:\KAWACH (or wherever you extracted it)
cd D:\KAWACH
```

### 2. Create and activate a virtual environment (recommended)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install backend dependencies

```powershell
pip install -r backend/requirements.txt
```

### 4. Configure (optional)

Create a `.env` or set environment variables:

```powershell
$env:KAWACH_SECRET_KEY="change-me-in-production"
$env:KAWACH_ADMIN_API_KEY="admin-change-in-production"
$env:KAWACH_DEBUG="true"
$env:KAWACH_PORT="5000"
# Production only: PostgreSQL/Supabase connection string
# $env:KAWACH_DATABASE_URL="postgresql+psycopg2://user:pass@host:5432/db"
```

---

## Training the Model

Train (and select the best model) once before running the app:

```powershell
$env:PYTHONPATH="D:\KAWACH"
python backend\train_model.py
```

Outputs:
- `models/kawach_model.joblib`
- `models/kawach_preprocessor.joblib`
- `models/kawach_metrics.json`
- metrics row in the `model_metrics` database table

Retrain later (admin only): `POST /api/train` with header `X-Admin-Key`.

---

## Running the Application

### Backend

```powershell
$env:PYTHONPATH="D:\KAWACH"
python backend\app.py
```

The API runs on `http://127.0.0.1:5000` (configurable via `KAWACH_PORT`).

### Frontend

Open any `frontend/*.html` file directly in a browser, or serve with a static server, e.g.:

```powershell
# using Python
python -m http.server 5500 -d frontend
# then open http://127.0.0.1:5500/index.html
```

Make sure the frontend can reach the backend API (`http://127.0.0.1:5000` by default). For production, set `window.__KAWACH_API_BASE` before `js/app.js` loads, or edit `frontend/js/app.js`.

### Test scenarios (from the specification)

| # | Scenario | amount | hour | new_payee | new_device | last_10min | avg | location | age | flow |
|---|----------|--------|------|-----------|------------|------------|-----|----------|-----|------|
| 1 | Normal | 500 | 11 | No | No | 1 | 1,000 | No | 500 | P2P |
| 2 | Suspicious | 25,000 | 2 | Yes | Yes | 7 | 1,000 | Yes | 10 | COLLECT |
| 3 | Unusual | 8,000 | 21 | Yes | No | 2 | 2,000 | No | 200 | QR |

Expected behavior: scenario 1 → Low risk; scenario 2 → High risk; results come from the trained model (not hardcoded).

---

## Backend API

Base URL: `http://127.0.0.1:5000` (dev). CORS enabled.

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | Backend + model + database health |
| `/api/predict` | POST | Fraud risk prediction (body: transaction fields) |
| `/api/dashboard` | GET | Dashboard statistics + recent suspicious activity |
| `/api/transactions` | GET | History with search/risk/date/sort/pagination |
| `/api/transactions/<id>` | GET | Single transaction details |
| `/api/transactions/export.csv` | GET | CSV export of all records |
| `/api/analytics` | GET | Chart data for analytics |
| `/api/model-performance` | GET | ML evaluation metrics |
| `/api/report/<id>` | GET | PDF transaction report |
| `/api/train` | POST | Admin retraining (header `X-Admin-Key`) |

**Predict request body example:**
```json
{
  "amount": 25000,
  "hour": 2,
  "new_payee": 1,
  "new_device": 1,
  "transactions_last_10min": 7,
  "user_avg_amount": 1000,
  "location_mismatch": 1,
  "account_age_days": 10,
  "upi_flow": "COLLECT"
}
```

**Predict response:**
```json
{
  "transaction_id": "KAWACH...",
  "fraud_probability": 0.9678,
  "risk_percentage": 96.78,
  "risk_level": "HIGH",
  "prediction": "Potentially Suspicious Transaction",
  "risk_indicators": ["New beneficiary detected", "..."],
  "top_model_features": [...],
  "recommendation": "..."
}
```

---

## Deployment

### Frontend (Vercel)

1. Push the repository to GitHub.
2. Import the project in Vercel.
3. Set the build/output to serve `frontend/` (see `vercel.json`).
4. The frontend calls the backend API; set `window.__KAWACH_API_BASE` to your deployed backend URL before `js/app.js` loads, or update `frontend/js/app.js`.

### Backend (Python-compatible host)

Deploy `backend/app.py` to a Python-capable platform (Render, Railway, Fly.io, AWS Elastic Beanstalk, etc.):

- Install `backend/requirements.txt`.
- Set `KAWACH_DATABASE_URL` to a persistent PostgreSQL/Supabase connection string (**do not use SQLite on ephemeral serverless hosts**).
- Set `KAWACH_SECRET_KEY` and `KAWACH_ADMIN_API_KEY`.
- Upload `models/kawach_model.joblib` and `models/kawach_preprocessor.joblib` (or retrain via `/api/train`).
- Configure CORS origins to your Vercel domain.
- Use HTTPS in production.

### Database (production)

Set `DATABASE_URL` to PostgreSQL/Supabase. SQLAlchemy creates the `transactions` and `model_metrics` tables on startup.

---

## Testing

Run the spec's scenarios through the `/api/predict` endpoint and verify outputs are generated by the model (not hardcoded). Also test empty forms, negative amounts, missing API responses, backend unavailable, invalid CSV, database failure and mobile responsiveness.

Test files: `tests/test_api.py` and `tests/test_prediction.py`.

---

## Security

- Never requests UPI PINs, OTPs, banking passwords or card CVVs.
- Never stores sensitive authentication fields.
- No simulation of real bank authorisation; no claim to block actual UPI payments.
- Admin endpoint `/api/train` protected by `X-Admin-Key`.
- Credentials via environment variables only.
- All user input validated; CORS configured.

---

## Limitations

- Trained and evaluated on synthetic data only — not production-grade fraud detection.
- Risk score is an estimated model output, not a guaranteed real-world fraud probability.
- SQLite is fine for local development but not for ephemeral serverless production deployments.

---

## Future Improvements

- SHAP-based explainability (optional module A).
- Isolation Forest anomaly detection (optional module B).
- Rule-based risk engine distinct from ML predictions (optional module C).
- Admin CSV dataset upload and retraining UI (optional module D).
- User authentication and role-based access.

---

## License

MIT License – for educational and demonstration purposes.

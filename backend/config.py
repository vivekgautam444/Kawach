"""KAWACH - Application configuration.

All sensitive values should be provided through environment variables.
Never commit secret keys or database credentials to version control.
"""

import os

# ---------------------------------------------------------------------------
# Flask / API configuration
# ---------------------------------------------------------------------------
SECRET_KEY = os.environ.get("KAWACH_SECRET_KEY", "dev-secret-change-in-production")
DEBUG = os.environ.get("KAWACH_DEBUG", "true").lower() == "true"
HOST = os.environ.get("KAWACH_HOST", "127.0.0.1")
PORT = int(os.environ.get("KAWACH_PORT", "5000"))

# CORS origins allowed to call the API. In production restrict to your domain(s).
CORS_ORIGINS = os.environ.get(
    "KAWACH_CORS_ORIGINS", "http://127.0.0.1:5500,http://localhost:5500,https://*.vercel.app"
)

# ---------------------------------------------------------------------------
# Database configuration
# ---------------------------------------------------------------------------
# Local development uses SQLite. For production set DATABASE_URL to a
# PostgreSQL / Supabase connection string, e.g.
# postgresql+psycopg2://user:password@host:5432/dbname
DATABASE_URL = os.environ.get(
    "KAWACH_DATABASE_URL", "sqlite:///kawach.db"
)

# ---------------------------------------------------------------------------
# ML model / preprocessing artifacts
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE_DIR, "data", "kawach_upi_transactions_dataset.csv")
MODEL_DIR = os.path.join(BASE_DIR, "models")
MODEL_PATH = os.path.join(MODEL_DIR, "kawach_model.joblib")
PREPROCESSOR_PATH = os.path.join(MODEL_DIR, "kawach_preprocessor.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "kawach_metrics.json")

# ---------------------------------------------------------------------------
# Risk thresholds (configurable)
# ---------------------------------------------------------------------------
# Classification bands applied to the model fraud probability (0-1).
# Adjusted so legitimate/normal transactions classify as LOW risk.
RISK_LOW_THRESHOLD = float(os.environ.get("KAWACH_RISK_LOW_THRESHOLD", "0.50"))     # 0-50%  -> LOW
RISK_MEDIUM_THRESHOLD = float(os.environ.get("KAWACH_RISK_MEDIUM_THRESHOLD", "0.80"))  # 50-80% -> MEDIUM
# 80-100% -> HIGH

# ---------------------------------------------------------------------------
# Admin protection for /api/train
# ---------------------------------------------------------------------------
ADMIN_API_KEY = os.environ.get("KAWACH_ADMIN_API_KEY", "admin-change-in-production")

# ---------------------------------------------------------------------------
# Report output directory
# ---------------------------------------------------------------------------
REPORTS_DIR = os.path.join(BASE_DIR, "reports")

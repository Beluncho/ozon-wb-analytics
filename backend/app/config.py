import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
MOCK_DIR = DATA_DIR / "mock"
SQL_DIR = Path(__file__).resolve().parents[1] / "sql"

_default_database_url = f"sqlite:///{(DATA_DIR / 'ozon_wb_analytics.db').as_posix()}"
DATABASE_URL = os.getenv("DATABASE_URL", _default_database_url)
DB_CONNECT_ARGS = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

AUTH_SECRET = os.getenv("AUTH_SECRET", "ozon-wb-analytics-local-development-secret-change-me")
AUTH_TOKEN_MINUTES = int(os.getenv("AUTH_TOKEN_MINUTES", "480"))

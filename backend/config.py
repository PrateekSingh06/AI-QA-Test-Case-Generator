import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "test_cases.db"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
FRONTEND_DIST_DIR = FRONTEND_DIR / "dist"


class Config:
    """Application configuration with sensible local defaults."""

    DB_PATH = os.environ.get("TESTGEN_DB_PATH", str(DEFAULT_DB_PATH))
    FRONTEND_DIR = FRONTEND_DIR
    FRONTEND_DIST_DIR = FRONTEND_DIST_DIR
    HOST = os.environ.get("TESTGEN_HOST", "127.0.0.1")
    PORT = int(os.environ.get("TESTGEN_PORT", "5000"))
    DEBUG = os.environ.get("TESTGEN_DEBUG", "false").lower() == "true"
    CORS_ORIGINS = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5000",
        "http://127.0.0.1:5000",
    ]

    # Optional external LLM configuration (falls back to built-in local NLP engine)
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
    OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip()
    OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").strip()
    OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2").strip()

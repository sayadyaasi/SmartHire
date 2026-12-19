import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "local-development-only-change-this-secret")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024


def _project_path(environment_name: str, default: str) -> Path:
    value = Path(os.getenv(environment_name, default)).expanduser()
    return (value if value.is_absolute() else PROJECT_ROOT / value).resolve()


DATABASE_PATH = _project_path("DATABASE_PATH", "resumeai.db")
UPLOAD_DIR = _project_path("UPLOAD_DIR", "uploads")

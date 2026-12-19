import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "local-development-only-change-this-secret")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "10")) * 1024 * 1024
UPLOAD_DIR = PROJECT_ROOT / "uploads"
AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
DYNAMODB_ENDPOINT_URL = os.getenv("DYNAMODB_ENDPOINT_URL") or None
DYNAMODB_TABLES = {
    "users": os.getenv("DYNAMODB_USERS_TABLE", "resumeai-users"),
    "jobs": os.getenv("DYNAMODB_JOBS_TABLE", "resumeai-jobs"),
    "resumes": os.getenv("DYNAMODB_RESUMES_TABLE", "resumeai-resumes"),
    "applications": os.getenv("DYNAMODB_APPLICATIONS_TABLE", "resumeai-applications"),
}

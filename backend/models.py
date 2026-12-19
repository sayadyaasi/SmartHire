from dataclasses import dataclass
from datetime import datetime, timezone


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class User:
    id: str
    name: str
    email: str
    password_hash: str
    role: str
    auth_version: int = 0
    created_at: str = ""

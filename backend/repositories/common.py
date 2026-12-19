import json
from datetime import datetime


def integer_id(value: str | int | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def isoformat(value: datetime | str | None) -> str:
    if value is None:
        return ""
    return value.isoformat() if isinstance(value, datetime) else str(value)


def datetime_value(value: datetime | str | None) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def json_list(value: str | None) -> list:
    if not value:
        return []
    result = json.loads(value)
    if not isinstance(result, list):
        raise ValueError("Stored JSON value is not a list.")
    return result


def json_text(value: list) -> str:
    return json.dumps(value, ensure_ascii=False)

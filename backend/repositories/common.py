from typing import Any


def query_all(table: Any, **kwargs: Any) -> list[dict]:
    items = []
    request = dict(kwargs)
    while True:
        response = table.query(**request)
        items.extend(response.get("Items", []))
        next_key = response.get("LastEvaluatedKey")
        if not next_key:
            return items
        request["ExclusiveStartKey"] = next_key


def without_keys(item: dict) -> dict:
    return {key: value for key, value in item.items() if key not in {"PK", "SK"}}

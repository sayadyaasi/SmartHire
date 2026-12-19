def export_sqlite_to_dynamodb(*_args, **_kwargs):
    raise RuntimeError(
        "SQLite-to-DynamoDB export is retired. SmartHire now uses SQLite directly; "
        "this function performs no AWS operations."
    )

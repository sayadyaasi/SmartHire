def create_tables() -> None:
    raise RuntimeError(
        "DynamoDB provisioning is retired. SmartHire now initializes its local SQLite database at startup."
    )


if __name__ == "__main__":
    create_tables()

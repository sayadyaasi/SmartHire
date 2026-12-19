import argparse
import json

from backend.config import PROJECT_ROOT
from backend.database import get_db
from backend.sqlite_export import export_sqlite_to_dynamodb


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Copy existing SQLite records into DynamoDB without modifying SQLite."
    )
    parser.add_argument(
        "--source",
        default=str(PROJECT_ROOT / "resumeai.db"),
        help="Path to the read-only SQLite source database.",
    )
    arguments = parser.parse_args()
    counts = export_sqlite_to_dynamodb(arguments.source, get_db())
    print(json.dumps(counts, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

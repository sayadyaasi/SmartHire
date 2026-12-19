import boto3

from backend.config import AWS_REGION, DYNAMODB_ENDPOINT_URL, DYNAMODB_TABLES


def _attribute_definitions(partition_key: str, index_keys: list[str]) -> list[dict]:
    return [{"AttributeName": name, "AttributeType": "S"} for name in dict.fromkeys([partition_key, "SK", *index_keys])]


def _gsi(name: str, partition_key: str, sort_key: str) -> dict:
    return {
        "IndexName": name,
        "KeySchema": [
            {"AttributeName": partition_key, "KeyType": "HASH"},
            {"AttributeName": sort_key, "KeyType": "RANGE"},
        ],
        "Projection": {"ProjectionType": "ALL"},
    }


def table_definitions() -> dict[str, dict]:
    return {
        "users": {
            "partition_key": "email",
            "keys": ["user_id", "SK"],
            "indexes": [_gsi("user-id-index", "user_id", "SK")],
        },
        "jobs": {
            "partition_key": "job_id",
            "keys": ["recruiter_id", "created_at_job_id", "open_bucket"],
            "indexes": [
                _gsi("recruiter-created-index", "recruiter_id", "created_at_job_id"),
                _gsi("open-created-index", "open_bucket", "created_at_job_id"),
            ],
        },
        "resumes": {
            "partition_key": "resume_id",
            "keys": ["application_id", "uploaded_at_resume_id", "candidate_user_id"],
            "indexes": [
                _gsi("application-uploaded-index", "application_id", "uploaded_at_resume_id"),
                _gsi("candidate-uploaded-index", "candidate_user_id", "uploaded_at_resume_id"),
            ],
        },
        "applications": {
            "partition_key": "application_id",
            "keys": [
                "candidate_user_id",
                "submitted_at_application_id",
                "recruiter_id",
                "created_at_application_id",
                "recruiter_status_key",
                "score_sort_key",
                "job_id",
            ],
            "indexes": [
                _gsi("candidate-submitted-index", "candidate_user_id", "submitted_at_application_id"),
                _gsi("recruiter-created-index", "recruiter_id", "created_at_application_id"),
                _gsi("recruiter-status-index", "recruiter_status_key", "score_sort_key"),
                _gsi("recruiter-score-index", "recruiter_id", "score_sort_key"),
                _gsi("job-score-index", "job_id", "score_sort_key"),
            ],
        },
    }


def create_tables() -> None:
    resource = boto3.resource(
        "dynamodb",
        region_name=AWS_REGION,
        endpoint_url=DYNAMODB_ENDPOINT_URL,
    )
    existing = set(resource.meta.client.list_tables().get("TableNames", []))
    for key, definition in table_definitions().items():
        table_name = DYNAMODB_TABLES[key]
        if table_name in existing:
            print(f"Already exists; left unchanged: {table_name}")
            continue
        resource.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": definition["partition_key"], "KeyType": "HASH"},
                {"AttributeName": "SK", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=_attribute_definitions(definition["partition_key"], definition["keys"]),
            GlobalSecondaryIndexes=definition["indexes"],
            BillingMode="PAY_PER_REQUEST",
        )
        resource.meta.client.get_waiter("table_exists").wait(TableName=table_name)
        print(f"Created: {table_name}")


if __name__ == "__main__":
    create_tables()

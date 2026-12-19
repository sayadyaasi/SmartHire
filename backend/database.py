from functools import lru_cache

import boto3

from backend.config import AWS_REGION, DYNAMODB_ENDPOINT_URL, DYNAMODB_TABLES
from backend.repositories import DynamoDBRepositories


@lru_cache(maxsize=1)
def get_dynamodb_resource():
    return boto3.resource(
        "dynamodb",
        region_name=AWS_REGION,
        endpoint_url=DYNAMODB_ENDPOINT_URL,
    )


def get_db() -> DynamoDBRepositories:
    resource = get_dynamodb_resource()
    return DynamoDBRepositories(
        users=resource.Table(DYNAMODB_TABLES["users"]),
        jobs=resource.Table(DYNAMODB_TABLES["jobs"]),
        resumes=resource.Table(DYNAMODB_TABLES["resumes"]),
        applications=resource.Table(DYNAMODB_TABLES["applications"]),
        client=resource.meta.client,
    )


def verify_tables() -> None:
    resource = get_dynamodb_resource()
    for table_name in DYNAMODB_TABLES.values():
        resource.Table(table_name).load()

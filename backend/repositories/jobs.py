from datetime import datetime, timezone
from uuid import uuid4

from boto3.dynamodb.conditions import Key

from backend.repositories.common import query_all


class JobsRepository:
    def __init__(self, table):
        self.table = table

    def get(self, job_id: str) -> dict | None:
        response = self.table.get_item(Key={"job_id": str(job_id), "SK": "JOB"}, ConsistentRead=True)
        return response.get("Item")

    def list_for_recruiter(self, recruiter_id: str) -> list[dict]:
        return query_all(
            self.table,
            IndexName="recruiter-created-index",
            KeyConditionExpression=Key("recruiter_id").eq(str(recruiter_id)),
            ScanIndexForward=False,
        )

    def list_open(self) -> list[dict]:
        return query_all(
            self.table,
            IndexName="open-created-index",
            KeyConditionExpression=Key("open_bucket").eq("OPEN"),
            ScanIndexForward=False,
        )

    def create(self, recruiter_id: str, payload: dict) -> dict:
        created_at = datetime.now(timezone.utc).isoformat()
        item = {
            "job_id": uuid4().hex,
            "SK": "JOB",
            "recruiter_id": str(recruiter_id),
            "title": payload["title"],
            "description": payload["description"],
            "required_skills": payload["required_skills"],
            "qualifications": payload.get("qualifications", ""),
            "experience": payload.get("experience", ""),
            "is_open": True,
            "open_bucket": "OPEN",
            "created_at": created_at,
            "created_at_job_id": f"{created_at}#{uuid4().hex}",
        }
        self.table.put_item(Item=item, ConditionExpression="attribute_not_exists(job_id)")
        return item

    def update(self, job: dict, payload: dict) -> dict:
        item = {
            **job,
            "title": payload["title"],
            "description": payload["description"],
            "required_skills": payload["required_skills"],
            "qualifications": payload.get("qualifications", ""),
            "experience": payload.get("experience", ""),
        }
        self.table.put_item(
            Item=item,
            ConditionExpression="recruiter_id = :recruiter_id",
            ExpressionAttributeValues={":recruiter_id": job["recruiter_id"]},
        )
        return item

    def set_open(self, job: dict, is_open: bool) -> dict:
        item = {**job, "is_open": is_open}
        if is_open:
            item["open_bucket"] = "OPEN"
        else:
            item.pop("open_bucket", None)
        self.table.put_item(
            Item=item,
            ConditionExpression="recruiter_id = :recruiter_id",
            ExpressionAttributeValues={":recruiter_id": job["recruiter_id"]},
        )
        return item

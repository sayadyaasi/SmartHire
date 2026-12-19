from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from boto3.dynamodb.conditions import Key
from boto3.dynamodb.types import TypeSerializer

from backend.repositories.common import query_all


_serializer = TypeSerializer()


def _decimal_values(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _decimal_values(child) for key, child in value.items()}
    if isinstance(value, list):
        return [_decimal_values(child) for child in value]
    return value


def _attribute_values(item: dict) -> dict:
    return {key: _serializer.serialize(value) for key, value in _decimal_values(item).items()}


def _score_sort_key(score: float | None, submitted_at: str, application_id: str) -> str:
    return f"{(score if score is not None else -1):06.2f}#{submitted_at}#{application_id}"


class ApplicationsRepository:
    def __init__(self, table, client, resumes_table):
        self.table = table
        self.client = client
        self.resumes_table = resumes_table

    def get(self, application_id: str) -> dict | None:
        response = self.table.get_item(
            Key={"application_id": str(application_id), "SK": "APPLICATION"},
            ConsistentRead=True,
        )
        return response.get("Item")

    def analyses(self, application_id: str) -> list[dict]:
        return query_all(
            self.table,
            KeyConditionExpression=Key("application_id").eq(str(application_id)) & Key("SK").begins_with("ANALYSIS#"),
            ConsistentRead=True,
        )

    def list_for_recruiter(self, recruiter_id: str) -> list[dict]:
        return query_all(
            self.table,
            IndexName="recruiter-created-index",
            KeyConditionExpression=Key("recruiter_id").eq(str(recruiter_id)),
            ScanIndexForward=False,
        )

    def list_for_candidate(self, candidate_user_id: str) -> list[dict]:
        return query_all(
            self.table,
            IndexName="candidate-submitted-index",
            KeyConditionExpression=Key("candidate_user_id").eq(str(candidate_user_id)),
            ScanIndexForward=False,
        )

    def list_upload_history(self, recruiter_id: str, limit: int = 8) -> list[dict]:
        items = query_all(
            self.table,
            KeyConditionExpression=Key("application_id").eq(f"RECRUITER#{recruiter_id}") & Key("SK").begins_with("ACTIVITY#"),
            ScanIndexForward=False,
        )
        return items[:limit]

    def create_application(self, application: dict, analysis: dict, activity: dict) -> None:
        application_id = str(application["application_id"])
        candidate_id = str(application["candidate_user_id"])
        job_id = str(application["job_id"])
        lock = {
            "application_id": f"APPLY#{candidate_id}#{job_id}",
            "SK": "UNIQUE",
            "created_application_id": application_id,
        }
        analysis_item = {
            "application_id": application_id,
            "SK": f"ANALYSIS#{analysis['resume_id']}#{analysis['analyzed_at']}",
            **analysis,
        }
        activity_item = {
            "application_id": f"RECRUITER#{application['recruiter_id']}",
            "SK": f"ACTIVITY#{activity['uploaded_at']}#{uuid4().hex}",
            **activity,
        }
        self.client.transact_write_items(TransactItems=[
            {
                "Put": {
                    "TableName": self.table.name,
                    "Item": _attribute_values(lock),
                    "ConditionExpression": "attribute_not_exists(application_id)",
                }
            },
            {
                "Put": {
                    "TableName": self.table.name,
                    "Item": _attribute_values(application),
                    "ConditionExpression": "attribute_not_exists(application_id)",
                }
            },
            {
                "Put": {
                    "TableName": self.table.name,
                    "Item": _attribute_values(analysis_item),
                }
            },
            {
                "Put": {
                    "TableName": self.table.name,
                    "Item": _attribute_values(activity_item),
                }
            },
        ])

    def update_status(self, application: dict, status: str, recruiter_id: str) -> dict | None:
        item = {
            **application,
            "status": status,
            "recruiter_status_key": f"{recruiter_id}#{status}",
        }
        self.table.put_item(
            Item=item,
            ConditionExpression="recruiter_id = :recruiter_id",
            ExpressionAttributeValues={":recruiter_id": str(recruiter_id)},
        )
        return item

    def import_application(self, application: dict, analyses: list[dict]) -> None:
        batch_items = [application]
        batch_items.extend(analyses)
        if application.get("job_id") and not str(application["candidate_user_id"]).startswith("LEGACY-UNLINKED#"):
            batch_items.append({
                "application_id": f"APPLY#{application['candidate_user_id']}#{application['job_id']}",
                "SK": "UNIQUE",
                "created_application_id": application["application_id"],
            })
        with self.table.batch_writer() as batch:
            for item in batch_items:
                batch.put_item(Item=_decimal_values(item))

    def import_activity(self, item: dict) -> None:
        self.table.put_item(Item=item)


def make_application(
    *,
    application_id: str,
    recruiter_id: str,
    candidate_user_id: str,
    job_id: str | None,
    name: str,
    email: str | None,
    skills: list[str],
    status: str,
    created_at: str,
    resume_ids: list[str] | None = None,
    analysis: dict | None = None,
) -> dict:
    submitted_at = created_at or datetime.now(timezone.utc).isoformat()
    score = analysis.get("score") if analysis else None
    item = {
        "application_id": str(application_id),
        "SK": "APPLICATION",
        "recruiter_id": str(recruiter_id),
        "candidate_user_id": str(candidate_user_id),
        "name": name,
        "email": email or "",
        "skills": skills,
        "status": status,
        "created_at": submitted_at,
        "submitted_at": submitted_at,
        "created_at_application_id": f"{submitted_at}#{application_id}",
        "submitted_at_application_id": f"{submitted_at}#{application_id}",
        "recruiter_status_key": f"{recruiter_id}#{status}",
        "score_sort_key": _score_sort_key(score, submitted_at, str(application_id)),
        "resume_ids": list(resume_ids or []),
        "resume_count": len(resume_ids or []),
        "latest_resume_id": (resume_ids or [None])[-1],
        "analysis": analysis or {},
    }
    if job_id is not None:
        item["job_id"] = str(job_id)
    return item


def make_analysis(resume_id: str, job_id: str, analysis_data: dict, analyzed_at: str | None = None) -> dict:
    return {
        "resume_id": str(resume_id),
        "job_id": str(job_id),
        "score": float(analysis_data["score"]),
        "similarity_score": float(analysis_data["similarity_score"]),
        "skill_coverage": float(analysis_data["skill_coverage"]),
        "matched_skills": list(analysis_data.get("matched_skills", [])),
        "missing_skills": list(analysis_data.get("missing_skills", [])),
        "category": analysis_data["category"],
        "analyzed_at": analyzed_at or datetime.now(timezone.utc).isoformat(),
    }

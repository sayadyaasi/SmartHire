from boto3.dynamodb.conditions import Key

from backend.repositories.common import query_all


class ResumesRepository:
    def __init__(self, table):
        self.table = table

    def create(self, metadata: dict, extracted_text: str) -> None:
        self.table.put_item(
            Item={"resume_id": metadata["resume_id"], "SK": "RESUME", **metadata},
            ConditionExpression="attribute_not_exists(resume_id)",
        )
        for offset in range(0, len(extracted_text), 70000):
            self.table.put_item(Item={
                "resume_id": metadata["resume_id"],
                "SK": f"TEXT#{offset // 70000:06d}",
                "text": extracted_text[offset:offset + 70000],
            })

    def get(self, resume_id: str) -> dict | None:
        response = self.table.get_item(
            Key={"resume_id": str(resume_id), "SK": "RESUME"},
            ConsistentRead=True,
        )
        return response.get("Item")

    def get_text(self, resume_id: str) -> str:
        items = query_all(
            self.table,
            KeyConditionExpression=Key("resume_id").eq(str(resume_id)) & Key("SK").begins_with("TEXT#"),
            ConsistentRead=True,
        )
        return "".join(item.get("text", "") for item in sorted(items, key=lambda item: item["SK"]))

    def list_for_application(self, application_id: str) -> list[dict]:
        return query_all(
            self.table,
            IndexName="application-uploaded-index",
            KeyConditionExpression=Key("application_id").eq(str(application_id)),
            ScanIndexForward=False,
        )

    def list_for_candidate(self, candidate_user_id: str) -> list[dict]:
        return query_all(
            self.table,
            IndexName="candidate-uploaded-index",
            KeyConditionExpression=Key("candidate_user_id").eq(str(candidate_user_id)),
            ScanIndexForward=False,
        )

    def delete(self, resume_id: str) -> None:
        items = query_all(
            self.table,
            KeyConditionExpression=Key("resume_id").eq(str(resume_id)),
            ConsistentRead=True,
        )
        with self.table.batch_writer() as batch:
            for item in items:
                batch.delete_item(Key={"resume_id": item["resume_id"], "SK": item["SK"]})

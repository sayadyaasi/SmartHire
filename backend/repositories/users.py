from uuid import uuid4

from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

from backend.models import User, utcnow_iso


class UsersRepository:
    def __init__(self, table):
        self.table = table

    @staticmethod
    def _user(item: dict | None) -> User | None:
        if item is None:
            return None
        return User(
            id=str(item["user_id"]),
            name=item["name"],
            email=item["email"],
            password_hash=item["password_hash"],
            role=item["role"],
            auth_version=int(item.get("auth_version", 0)),
            created_at=item.get("created_at", ""),
        )

    def get_by_email(self, email: str) -> User | None:
        response = self.table.get_item(Key={"email": email, "SK": "PROFILE"}, ConsistentRead=True)
        return self._user(response.get("Item"))

    def get_by_id(self, user_id: str) -> User | None:
        response = self.table.query(
            IndexName="user-id-index",
            KeyConditionExpression=Key("user_id").eq(str(user_id)),
            Limit=1,
        )
        return self._user(response.get("Items", [None])[0])

    def create(self, name: str, email: str, password_hash: str, role: str) -> User:
        item = {
            "email": email,
            "SK": "PROFILE",
            "user_id": uuid4().hex,
            "name": name,
            "password_hash": password_hash,
            "role": role,
            "auth_version": 0,
            "created_at": utcnow_iso(),
        }
        try:
            self.table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(email)",
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return None
            raise
        return self._user(item)

    def increment_auth_version(self, user: User) -> None:
        self.table.update_item(
            Key={"email": user.email, "SK": "PROFILE"},
            UpdateExpression="SET auth_version = auth_version + :one",
            ExpressionAttributeValues={":one": 1},
        )

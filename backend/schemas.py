from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["recruiter", "candidate"]

    @field_validator("password")
    @classmethod
    def validate_bcrypt_length(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must not exceed 72 UTF-8 bytes.")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    role: Literal["recruiter", "candidate"]
    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class JobInput(BaseModel):
    title: str = Field(min_length=2, max_length=180)
    description: str = Field(min_length=20, max_length=20000)
    required_skills: list[str] = Field(default_factory=list, max_length=80)
    qualifications: str = Field(default="", max_length=10000)
    experience: str = Field(default="", max_length=180)


class JobStatusInput(BaseModel):
    is_open: bool


class CandidateStatusInput(BaseModel):
    status: Literal["review", "shortlisted", "rejected", "hired"]


class ChatInput(BaseModel):
    question: str = Field(min_length=2, max_length=1000)

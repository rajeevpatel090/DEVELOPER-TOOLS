"""Auth and project Pydantic v2 schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    plan: str
    created_at: datetime


class AuthResponse(BaseModel):
    user: UserOut
    csrf_token: str
    google_auth_enabled: bool


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    webhook_url: str = Field(min_length=8, max_length=500)
    check_url: str = Field(min_length=8, max_length=500)
    check_token: str = Field(min_length=4, max_length=255)
    webhook_secret: str = Field(min_length=8, max_length=255)

    @field_validator("name", "webhook_url", "check_url", "check_token", "webhook_secret")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    webhook_url: str | None = Field(default=None, min_length=8, max_length=500)
    check_url: str | None = Field(default=None, min_length=8, max_length=500)
    check_token: str | None = Field(default=None, min_length=4, max_length=255)
    webhook_secret: str | None = Field(default=None, min_length=8, max_length=255)


class TestConnectionPreviewRequest(BaseModel):
    check_url: str = Field(min_length=8, max_length=500)
    check_token: str = Field(min_length=4, max_length=255)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    webhook_url: str
    check_url: str
    check_token_preview: str
    webhook_secret_preview: str
    domain: str
    verification_token: str
    verification_path: str = "/.well-known/paychaos-verify.txt"
    is_domain_verified: bool
    verified_at: datetime | None
    is_demo: bool
    created_at: datetime
    updated_at: datetime


class PaginatedProjects(BaseModel):
    items: list[ProjectOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class ConnectionTestResult(BaseModel):
    reachable: bool
    contract_valid: bool
    status_code: int | None
    latency_ms: int
    sample_response: dict | None = None
    message: str


class DomainVerifyResult(BaseModel):
    verified: bool
    checked_url: str
    status_code: int | None
    message: str
    project: ProjectOut

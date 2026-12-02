import re
from datetime import date
from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

PASSWORD_HELP = "Password must be at least 10 characters with letters and digits"


def _check_pw(v: str) -> str:
    if len(v) < 10 or not re.search(r"[A-Za-z\u0600-\u06FF]", v) or not re.search(r"\d", v):
        raise ValueError(PASSWORD_HELP)
    return v


class EmergencyContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=5, max_length=32)
    relationship: str | None = Field(default=None, max_length=60)


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, pattern=r"^\+?[0-9 ()-]{7,20}$")
    password: str
    date_of_birth: date
    preferred_language: str = Field(default="en", pattern="^(ar|en)$")
    emergency_contact: EmergencyContactIn | None = None
    health_data_consent: bool

    @field_validator("password")
    @classmethod
    def pw(cls, v):
        return _check_pw(v)

    @field_validator("date_of_birth")
    @classmethod
    def dob(cls, v):
        if v >= date.today() or v.year < 1900:
            raise ValueError("date_of_birth is not plausible")
        return v

    @model_validator(mode="after")
    def consent(self):
        if not self.health_data_consent:
            raise ValueError("Explicit consent to process health information is required")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def pw(cls, v):
        return _check_pw(v)


class VerifyEmailIn(BaseModel):
    token: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    roles: list[str]

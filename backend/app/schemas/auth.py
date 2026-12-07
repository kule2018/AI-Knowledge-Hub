from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class RegisterIn(BaseModel):
    email: str = Field(min_length=5)
    password: str = Field(min_length=10)
    display_name: str | None = None


class LoginIn(BaseModel):
    email: str = Field(min_length=5)
    password: str = Field(min_length=6)


class UserOut(ORMModel):
    id: int
    email: str
    display_name: str | None = None
    role: str
    is_active: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    refresh_token: str = ""
    user: UserOut

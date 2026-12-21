from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.core.validation import Email, LoginPassword, Name, Password, Token


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registration(InputModel):
    email: Email
    username: Name
    password: Password


class Login(InputModel):
    email: Email
    password: LoginPassword
    remember_me: bool = False


class EmailRequest(InputModel):
    email: Email


class TokenRequest(InputModel):
    token: Token


class PasswordReset(TokenRequest):
    new_password: Password


class Refresh(InputModel):
    refresh_token: Token


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    refresh_expires_in: int


class Message(BaseModel):
    message: str

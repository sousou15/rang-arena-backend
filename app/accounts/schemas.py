from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.auth.schemas import InputModel
from app.core.validation import Email, LoginPassword, Password


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    username: str
    discriminator: int
    public_name: str
    created_at: datetime
    verified_at: datetime | None
    last_login_at: datetime | None


class PasswordChange(InputModel):
    current_password: LoginPassword
    new_password: Password


class EmailChange(InputModel):
    current_password: LoginPassword
    new_email: Email

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.accounts.models import Account
from app.auth.service import authenticate
from app.core.security import unauthorized
from app.database.session import DB

BEARER = HTTPBearer(auto_error=False)


def get_current_account(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(BEARER)],
) -> Account:
    if credentials is None or len(credentials.credentials) > 128:
        raise unauthorized()
    account, _ = authenticate(db, credentials.credentials)
    return account


CurrentAccount = Annotated[Account, Depends(get_current_account)]

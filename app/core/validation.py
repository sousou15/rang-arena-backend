import re
import unicodedata
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, StringConstraints

from app.core.config import get_settings


def normalize_email(value: str) -> str:
    try:
        normalized = validate_email(
            value.strip(),
            check_deliverability=False,
            test_environment=get_settings().environment != "production",
        ).normalized
    except EmailNotValidError as exc:
        raise ValueError("Invalid email address") from exc
    if len(normalized.casefold()) > 254:
        raise ValueError("Email address too long")
    return normalized.casefold()


def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFC", value.strip())
    if (
        not 3 <= len(value) <= 20
        or not value[0].isalpha()
        or not all(ch.isalpha() or ch.isdecimal() or ch in "_-" for ch in value)
    ):
        raise ValueError("Use 3–20 letters, digits, hyphens or underscores; start with a letter")
    return value


def normalize_color(value: str) -> str:
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value) is None:
        raise ValueError("Use a color in #RRGGBB format")
    return value.upper()


Email = Annotated[str, StringConstraints(max_length=320), AfterValidator(normalize_email)]
Name = Annotated[str, StringConstraints(max_length=64), AfterValidator(normalize_name)]
Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]
LoginPassword = Annotated[str, StringConstraints(min_length=1, max_length=128)]
Token = Annotated[str, StringConstraints(min_length=40, max_length=128)]
HexColor = Annotated[
    str, StringConstraints(min_length=7, max_length=7), AfterValidator(normalize_color)
]

# Import every mapped model before Alembic reads metadata.
from app.accounts.models import Account
from app.auth.models import AuthSession, EmailToken, RateLimit
from app.characters.models import Character
from app.game.models import GameTicket
from app.matches.models import Match, MatchParticipant

__all__ = [
    "Account",
    "AuthSession",
    "Character",
    "EmailToken",
    "GameTicket",
    "Match",
    "MatchParticipant",
    "RateLimit",
]

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.accounts.routes import router as accounts
from app.auth.routes import router as auth
from app.characters.routes import router as characters
from app.core.config import get_settings
from app.database.session import DB
from app.friends.routes import internal as friends_internal
from app.friends.routes import router as friends
from app.game.routes import internal as game_internal
from app.game.routes import router as game
from app.matches.routes import internal
from app.matches.routes import router as matches
from app.statistics.routes import router as statistics

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
LOG = logging.getLogger(__name__)
settings = get_settings()
app = FastAPI(
    title="Rang Arena API",
    version="0.6.3",
    description="Comptes, personnages et historique de Rang Arena.",
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)

for router in (
    auth,
    accounts,
    characters,
    friends,
    game,
    matches,
    statistics,
    internal,
    game_internal,
    friends_internal,
):
    app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["Infrastructure"])
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "version": app.version}


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    # Never echo passwords, tokens or request bodies in validation responses.
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
                for error in exc.errors()
            ]
        },
    )


@app.exception_handler(SQLAlchemyError)
async def database_error(_request: Request, _exc: SQLAlchemyError):
    # SQL error messages may contain email addresses and parameters.
    LOG.error("Database request failed")
    return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable"})


@app.middleware("http")
async def disable_sensitive_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

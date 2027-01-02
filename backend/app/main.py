"""Receives the Muscat AI Markets website forms and saves them to Postgres."""

import logging
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.database import check_available, create_pool
from app.forms import router
from app.protection import Protection, RateLimiter

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
# The pool's own warnings can quote connection details.
logging.getLogger("psycopg.pool").setLevel(logging.ERROR)
log = logging.getLogger("forms")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = create_pool()
    await app.state.pool.open()
    yield
    await app.state.pool.close()


# The API describes itself to nobody: it is public, and only the website uses it.
app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
limiter = RateLimiter()
app.add_middleware(Protection, limiter=limiter)
app.include_router(router)


@app.exception_handler(RequestValidationError)
async def invalid_entry(request: Request, error: RequestValidationError) -> JSONResponse:
    """Name the fields that are wrong, without repeating what the visitor typed."""
    problems = [{"field": ".".join(map(str, e["loc"][1:])), "problem": e["type"]} for e in error.errors()]
    return JSONResponse({"detail": problems}, 422)


@app.exception_handler(TimeoutError)
@app.exception_handler(psycopg.Error)
async def database_problem(request: Request, error: Exception) -> JSONResponse:
    """Log only the kind of error, because its message can contain the entry."""
    log.error("Database error: %s %s", type(error).__name__, getattr(error, "sqlstate", None))
    return JSONResponse({"detail": "Not saved"}, 503)


@app.get("/health")
async def health(request: Request) -> dict[str, str]:
    """For Docker. Caddy passes on only /muscataimarkets/forms/*, so this is not public."""
    await check_available(request.app.state.pool)
    return {"status": "ok"}

"""CineDub AI FastAPI application entrypoint."""
from collections import defaultdict, deque
from contextlib import asynccontextmanager
import logging
import threading
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, downloads, dubbing, languages, projects, system, upload
from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.seed import seed_languages_and_voices

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("cinedub.api")

if settings.sentry_dsn:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.app_env)
        logger.info("Sentry monitoring initialized.")
    except ImportError:
        logger.warning("SENTRY_DSN is set but sentry-sdk is not installed.")

_rate_limit_lock = threading.Lock()
_rate_limit_hits: dict[str, deque[float]] = defaultdict(deque)
_RATE_LIMIT_EXEMPT_PATHS = {"/api/health", "/metrics"}


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _is_rate_limited(client_ip: str, limit_per_minute: int) -> tuple[bool, int]:
    if limit_per_minute <= 0:
        return False, 0
    now = time.monotonic()
    window_start = now - 60.0
    with _rate_limit_lock:
        bucket = _rate_limit_hits[client_ip]
        while bucket and bucket[0] < window_start:
            bucket.popleft()
        if len(bucket) >= limit_per_minute:
            retry_after = max(1, int(60.0 - (now - bucket[0])) + 1)
            return True, retry_after
        bucket.append(now)
    return False, 0


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_production_settings()
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_languages_and_voices(db)
    finally:
        db.close()
    logger.info("CineDub AI started (env=%s, storage=%s)", settings.app_env, settings.storage_backend)
    yield


app = FastAPI(
    title="CineDub AI API",
    description="AI-powered movie language converter with original video quality preservation.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_and_timing_headers(request: Request, call_next):
    start = time.perf_counter()
    if request.url.path not in _RATE_LIMIT_EXEMPT_PATHS and request.method != "OPTIONS":
        limited, retry_after = _is_rate_limited(
            _client_ip(request), settings.rate_limit_requests_per_minute
        )
        if limited:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again shortly."},
                headers={"Retry-After": str(retry_after)},
            )
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Process-Time-Ms"] = str(duration_ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.include_router(system.router)
app.include_router(auth.router)
app.include_router(languages.router)
app.include_router(projects.router)
app.include_router(upload.router)
app.include_router(dubbing.router)
app.include_router(downloads.router)

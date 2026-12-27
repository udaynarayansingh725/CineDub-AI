"""CineDub AI FastAPI application entrypoint."""
from contextlib import asynccontextmanager
import logging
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


@asynccontextmanager
async def lifespan(_app: FastAPI):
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
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    response.headers["X-Process-Time-Ms"] = str(duration_ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response


app.include_router(system.router)
app.include_router(auth.router)
app.include_router(languages.router)
app.include_router(projects.router)
app.include_router(upload.router)
app.include_router(dubbing.router)
app.include_router(downloads.router)

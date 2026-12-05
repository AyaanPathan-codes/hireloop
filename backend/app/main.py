import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import AppError, app_error_handler, validation_error_handler
from app.routers import applications, ats, auth, files, health, jobs, profile, resumes, skills, tailor

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    worker = None
    if settings.run_worker_in_api:
        from app.workers.runner import start_in_background

        logging.getLogger("hireloop.worker").setLevel(logging.INFO)
        worker = start_in_background()
        logging.getLogger("uvicorn.error").info("Background worker started (RUN_WORKER_IN_API=true)")
    yield
    if worker:
        thread, stop = worker
        stop.set()
        thread.join(timeout=5)


app = FastAPI(title="GetTailrd API", version="0.3.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(profile.router, prefix=API_PREFIX)
app.include_router(resumes.router, prefix=API_PREFIX)
app.include_router(jobs.router, prefix=API_PREFIX)
app.include_router(skills.router, prefix=API_PREFIX)
app.include_router(tailor.router, prefix=API_PREFIX)
app.include_router(files.router, prefix=API_PREFIX)
app.include_router(ats.router, prefix=API_PREFIX)
app.include_router(applications.router, prefix=API_PREFIX)


@app.get("/", include_in_schema=False)
def root() -> dict:
    """Friendly answer for anyone opening the bare URL. The API lives under /api/v1."""
    return {"name": "GetTailrd API", "docs": "/docs", "health": f"{API_PREFIX}/health"}

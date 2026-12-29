import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from app.core.config import settings
from app.core.database import engine, Base
from app.core.migrations import run_safe_migrations
from app.seed.demo_data import seed_database, ensure_exchange_accounts, ensure_master_workflow_examples
import logging

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.labs import router as labs_router
from app.api.inventory import router as inventory_router
from app.api.qr import router as qr_router
from app.api.faults import router as faults_router
from app.api.transfers import router as transfers_router
from app.api.requests import router as requests_router
from app.api.timetable import router as timetable_router
from app.api.reports import router as reports_router
from app.api.notifications import router as notifications_router
from app.api.ai import router as ai_router
from app.api.audit import router as audit_router
from app.api.telemetry import router as telemetry_router
from app.api.ewaste import router as ewaste_router
from app.api.exchanges import router as exchanges_router
from app.api.lifecycle import router as lifecycle_router
from app.api.network_monitor import router as network_monitor_router
from app.api.computer_sets import router as computer_sets_router
from app.api.intelligence import router as intelligence_router
from app.api.equipment_transfers import router as equipment_transfers_router

logger = logging.getLogger("uvicorn")



@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database tables...")

    Base.metadata.create_all(bind=engine)
    run_safe_migrations(engine)

    if settings.SEED_DEMO_DATA:
        logger.info("Demo data seeding is enabled.")
        try:
            seed_database(reset=False)
            ensure_exchange_accounts()
            ensure_master_workflow_examples()
        except Exception as e:
            logger.warning("Seed initialization note: %s", e)
    else:
        logger.info("Demo data seeding is disabled.")

    yield

    logger.info("Application shutdown complete.")

app = FastAPI(
    title=settings.PROJECT_NAME,
    description=f"{settings.PROJECT_SUBTITLE} — {settings.COLLEGE_NAME}, {settings.DEPARTMENT}",
    version="1.0.0",
    lifespan=lifespan
)

# Global Unhandled Exception Handler (prevents raw tracebacks & unexpected crashes)
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred. Please try again."},
        headers={
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "X-XSS-Protection": "1; mode=block",
            "Referrer-Policy": "strict-origin-when-cross-origin",
        },
    )

# Security Headers Middleware
@app.middleware("http")
async def add_security_headers(request, call_next):
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.exception(f"Middleware caught unhandled error on {request.method} {request.url.path}: {exc}")
        response = JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal server error occurred. Please try again."},
        )
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response

# CORS Middleware (Supports localhost, local network Wi-Fi IP, and college lab subnets)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure uploads directory
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# Mount API Routers
app.include_router(auth_router, prefix="/api")
app.include_router(users_router, prefix="/api")
app.include_router(labs_router, prefix="/api")
app.include_router(inventory_router, prefix="/api")
app.include_router(qr_router, prefix="/api")
app.include_router(faults_router, prefix="/api")
app.include_router(transfers_router, prefix="/api")
app.include_router(requests_router, prefix="/api")
app.include_router(timetable_router, prefix="/api")
app.include_router(reports_router, prefix="/api")
app.include_router(notifications_router, prefix="/api")
app.include_router(ai_router, prefix="/api")
app.include_router(audit_router, prefix="/api")
app.include_router(telemetry_router, prefix="/api")
app.include_router(ewaste_router, prefix="/api")
app.include_router(exchanges_router, prefix="/api")
app.include_router(lifecycle_router, prefix="/api")
app.include_router(network_monitor_router, prefix="/api")
app.include_router(computer_sets_router, prefix="/api")
app.include_router(intelligence_router, prefix="/api")
app.include_router(equipment_transfers_router, prefix="/api")

@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "institution": settings.COLLEGE_NAME,
        "department": settings.DEPARTMENT,
        "system": settings.PROJECT_NAME
    }

# Unified Frontend Static & SPA Serving (for single-server / cloud / production runs)
_backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_frontend_candidates = [
    os.path.join(_backend_dir, "static"),
    os.path.abspath(os.path.join(_backend_dir, "..", "frontend", "dist")),
]
FRONTEND_DIST_DIR = next(
    (p for p in _frontend_candidates if os.path.isfile(os.path.join(p, "index.html"))),
    None,
)

if FRONTEND_DIST_DIR:
    _assets_dir = os.path.join(FRONTEND_DIST_DIR, "assets")
    _images_dir = os.path.join(FRONTEND_DIST_DIR, "images")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="frontend-assets")
    if os.path.isdir(_images_dir):
        app.mount("/images", StaticFiles(directory=_images_dir), name="frontend-images")

    @app.get("/", include_in_schema=False)
    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str = ""):
        if full_path.startswith("api/") or full_path == "api" or full_path.startswith("uploads/"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = os.path.abspath(os.path.join(FRONTEND_DIST_DIR, full_path))
        if full_path and candidate.startswith(os.path.abspath(FRONTEND_DIST_DIR)) and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(FRONTEND_DIST_DIR, "index.html"))

"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db, AsyncSessionLocal
from app.api import clusters, tests, test_runs, websockets, vms, deployments, plugin_discovery
from app import models  # noqa: F401  (register tables before create_all)
from app.services.test_discovery import run_discovery

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    await init_db()
    # Auto-discover tests from disk on every startup so catalog stays fresh
    async with AsyncSessionLocal() as db:
        await run_discovery(settings.project_root, db)
    yield
    # Shutdown
    pass


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan
)

# Configure CORS
cors_origins_list = settings.get_cors_origins_list() if hasattr(settings, 'get_cors_origins_list') else ["http://localhost:3000", "http://localhost:5173"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(clusters.router, prefix="/api/clusters", tags=["clusters"])
app.include_router(vms.router, prefix="/api/vms", tags=["vms"])
app.include_router(deployments.router, prefix="/api/deployments", tags=["deployments"])
app.include_router(tests.router, prefix="/api/tests", tags=["tests"])
app.include_router(test_runs.router, prefix="/api/test-runs", tags=["test-runs"])
app.include_router(
    plugin_discovery.router, prefix="/api/plugin-discovery", tags=["plugin-discovery"]
)
app.include_router(websockets.router, tags=["websockets"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running"
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}

# Made with Bob

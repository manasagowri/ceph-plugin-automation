"""API for live IBM Storage plugin discovery."""

from fastapi import APIRouter, HTTPException

from app.services.plugin_discovery import discover_storage_systems

router = APIRouter()


@router.post("/storage-systems")
async def storage_systems():
    try:
        return discover_storage_systems()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

"""Test run-related Pydantic schemas."""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class TestBrief(BaseModel):
    """Test fields included on a result row."""
    name: str
    display_name: Optional[str] = None
    category: str
    model_config = ConfigDict(from_attributes=True)


class TestRunCreate(BaseModel):
    """Schema for creating a test run."""
    cluster_id: str
    # Accept comma-separated browsers, e.g. "chrome,firefox"
    browser: str = Field(..., description="Browser(s) to use: chrome, firefox, edge (comma-separated for multiple)")
    headless: bool = False
    selected_tests: Optional[dict] = Field(
        None,
        description="Dict with optional 'test_ids' and optional 'marker'",
    )
    marker: Optional[str] = None


class TestRunResponse(BaseModel):
    """Schema for test run response."""
    id: str
    cluster_id: str
    status: str
    browser: str
    headless: bool
    selected_tests: dict
    total_tests: int
    completed_tests: int
    passed_tests: int
    failed_tests: int
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    created_at: datetime
    
    class Config:
        from_attributes = True


class TestResultResponse(BaseModel):
    """Schema for test result response."""
    id: str
    test_run_id: str
    test_id: str
    status: str
    duration_seconds: Optional[int]
    error_message: Optional[str]
    log_file_path: Optional[str]
    screenshot_paths: Optional[dict]
    case_config_override: Optional[dict] = None
    started_at: Optional[datetime]
    executed_at: Optional[datetime]
    test: Optional[TestBrief] = None

    model_config = ConfigDict(from_attributes=True)

# Made with Bob

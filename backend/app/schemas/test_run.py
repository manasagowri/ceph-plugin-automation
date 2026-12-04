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
        description=(
            "Selection payload: "
            "{'test_ids': ['...'], 'marker': null, "
            "'overrides': {'<test_id>': {'datastore_name': '...'}}}. "
            "overrides maps test IDs to per-result case_config dicts (Mode 1)."
        ),
    )
    marker: Optional[str] = None


class LifecycleSystemInput(BaseModel):
    """One storage system selected for a Mode 2 lifecycle run."""
    alias: str
    replica_pools: list[str] = Field(default_factory=list)


class LifecycleRunCreate(BaseModel):
    """Schema for creating a Mode 2 plugin lifecycle test run."""
    cluster_id: str
    browser: str = Field(..., description="Browser to use: chrome, firefox, or edge")
    headless: bool = False
    datastore_count: int = Field(..., ge=0, description="Total datastores to create across systems")
    systems: list[LifecycleSystemInput] = Field(
        ...,
        min_length=1,
        description="Selected storage systems with replica pools",
    )


def parse_case_config_overrides(
    selected_tests: Optional[dict],
    known_ids: set[str],
) -> dict[str, dict]:
    """
    Validate selected_tests.overrides and return {test_id: override_dict}.

    Raises ValueError on unknown test IDs or non-dict override values.
    """
    raw = (selected_tests or {}).get("overrides") or {}
    if not isinstance(raw, dict):
        raise ValueError("overrides must be a dict keyed by test ID")
    unknown = [test_id for test_id in raw if test_id not in known_ids]
    if unknown:
        raise ValueError(
            f"overrides reference unknown test IDs: {', '.join(sorted(unknown))}"
        )
    parsed: dict[str, dict] = {}
    for test_id, value in raw.items():
        if not isinstance(value, dict):
            raise ValueError(f"override for test {test_id} must be a dict")
        parsed[test_id] = value
    return parsed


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

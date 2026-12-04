"""Test run execution API endpoints."""

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from pathlib import Path

from app.config import Settings

from app.database import get_db
from app.models.test_run import TestRun, TestResult
from app.models.test import Test
from app.models.cluster import Cluster
from app.schemas.test_run import (
    LifecycleRunCreate,
    TestRunCreate,
    TestRunResponse,
    TestResultResponse,
    parse_case_config_overrides,
)
from app.services.test_executor import run_tests_background
from app.services.lab_plan import PlanError, marker_matches, normalize_topology, topology_of
from app.services.lifecycle_plan import plan_plugin_lifecycle, resolve_lifecycle_test_ids

router = APIRouter()
settings = Settings()


def _under_run(path: Path, test_run_id: str) -> Path:
    root = (Path(settings.project_root) / "storage" / "logs" / "test_runs" / test_run_id).resolve()
    resolved = path.resolve()
    if resolved != root and root not in resolved.parents:
        raise HTTPException(status_code=404, detail="File not found")
    if not resolved.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    return resolved


def _tags_of(test: Test) -> list[str]:
    raw = test.tags or {}
    if isinstance(raw, dict):
        return list(raw.get("tags") or [])
    return []


def _select_tests(catalog: list[Test], body: TestRunCreate) -> tuple[list[Test], str | None]:
    payload = body.selected_tests or {}
    requested_ids = list(payload.get("test_ids") or [])
    marker = (body.marker or payload.get("marker") or "").strip() or None
    if not requested_ids and not marker:
        raise HTTPException(status_code=400, detail="Select at least one test or a marker expression")

    by_id = {test.id: test for test in catalog}
    if requested_ids:
        missing = [test_id for test_id in requested_ids if test_id not in by_id]
        if missing:
            raise HTTPException(status_code=400, detail="One or more selected test IDs not found")
        chosen = [by_id[test_id] for test_id in requested_ids]
    else:
        chosen = list(catalog)

    if marker:
        try:
            chosen = [test for test in chosen if marker_matches(marker, _tags_of(test))]
        except PlanError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not chosen:
        raise HTTPException(status_code=400, detail="No tests matched the selection")
    return chosen, marker


def _reject_topology(tests: list[Test], cluster_type: str) -> None:
    actual = normalize_topology(cluster_type)
    mismatches = []
    for test in tests:
        required = topology_of(_tags_of(test))
        if required and required != actual:
            mismatches.append(f"{test.name} requires {required}")
    if mismatches:
        raise HTTPException(
            status_code=400,
            detail="Topology mismatch: " + "; ".join(mismatches),
        )


@router.post("", response_model=TestRunResponse, status_code=status.HTTP_201_CREATED)
async def create_test_run(
    test_run_data: TestRunCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Create and start a new test run.

    Validates cluster readiness, creates individual TestResult rows per test,
    then kicks off execution in a background task.
    """
    # Validate cluster exists and is ready
    cluster_result = await db.execute(
        select(Cluster).where(Cluster.id == test_run_data.cluster_id)
    )
    cluster = cluster_result.scalar_one_or_none()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    if cluster.deployment_status != "ready":
        raise HTTPException(
            status_code=400,
            detail=f"Cluster is not ready for testing (status: {cluster.deployment_status})",
        )

    catalog_result = await db.execute(select(Test))
    catalog = list(catalog_result.scalars().all())
    tests, marker = _select_tests(catalog, test_run_data)
    _reject_topology(tests, cluster.cluster_type)
    test_ids = [test.id for test in tests]
    try:
        overrides = parse_case_config_overrides(
            test_run_data.selected_tests,
            {test.id for test in catalog},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    # Support multiple browsers: store comma-separated, create one run per browser
    browsers = [b.strip() for b in test_run_data.browser.split(",") if b.strip()]
    if not browsers:
        raise HTTPException(status_code=400, detail="No valid browser specified")

    # Create one TestRun per browser and start background execution
    created_runs = []
    for browser in browsers:
        test_run = TestRun(
            cluster_id=test_run_data.cluster_id,
            browser=browser,
            headless=test_run_data.headless,
            selected_tests={"test_ids": test_ids, "marker": marker},
            total_tests=len(test_ids),
            status="queued",
        )
        db.add(test_run)
        await db.flush()  # get the ID before creating results

        # Create a TestResult placeholder per test (stable sequence for execution order)
        for seq, test in enumerate(tests):
            test_result = TestResult(
                test_run_id=test_run.id,
                test_id=test.id,
                sequence=seq,
                status="pending",
                case_config_override=overrides.get(test.id) or None,
            )
            db.add(test_result)

        created_runs.append(test_run)

    await db.commit()

    # Launch background tasks after commit so IDs are stable
    for run in created_runs:
        await db.refresh(run)
        background_tasks.add_task(run_tests_background, run.id)

    # Return the first run (or all if multiple browsers selected)
    return created_runs[0]


@router.post("/lifecycle", response_model=TestRunResponse, status_code=status.HTTP_201_CREATED)
async def create_lifecycle_test_run(
    body: LifecycleRunCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Mode 2: plan and queue a plugin lifecycle run across selected systems.

    Resolves catalog tests by path, calls plan_plugin_lifecycle, and creates
    ordered TestResult rows with per-step case_config_override.
    """
    cluster_result = await db.execute(
        select(Cluster).where(Cluster.id == body.cluster_id)
    )
    cluster = cluster_result.scalar_one_or_none()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")
    if cluster.deployment_status != "ready":
        raise HTTPException(
            status_code=400,
            detail=f"Cluster is not ready for testing (status: {cluster.deployment_status})",
        )
    if normalize_topology(cluster.cluster_type) != "standalone":
        raise HTTPException(
            status_code=400,
            detail="Lifecycle runs require a standalone cluster",
        )

    n = body.datastore_count
    systems = [
        {"alias": s.alias, "replica_pools": list(s.replica_pools)}
        for s in body.systems
    ]
    if n < len(systems):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Datastore count {n} must be at least the number of systems ({len(systems)})"
            ),
        )

    catalog_result = await db.execute(select(Test))
    catalog = list(catalog_result.scalars().all())
    try:
        test_ids_by_key = resolve_lifecycle_test_ids(catalog)
        steps = plan_plugin_lifecycle(systems, n, test_ids_by_key)
    except PlanError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    browser = body.browser.strip()
    if not browser:
        raise HTTPException(status_code=400, detail="No valid browser specified")

    test_run = TestRun(
        cluster_id=body.cluster_id,
        browser=browser,
        headless=body.headless,
        selected_tests={
            "mode": "lifecycle",
            "datastore_count": n,
            "systems": systems,
        },
        total_tests=len(steps),
        status="queued",
    )
    db.add(test_run)
    await db.flush()

    # Preserve planner queue order via explicit sequence on TestResult rows.
    for seq, step in enumerate(steps):
        db.add(
            TestResult(
                test_run_id=test_run.id,
                test_id=step.test_id,
                sequence=seq,
                status="pending",
                case_config_override=step.case_config_override,
            )
        )

    await db.commit()
    await db.refresh(test_run)
    background_tasks.add_task(run_tests_background, test_run.id)
    return test_run


@router.get("", response_model=List[TestRunResponse])
async def list_test_runs(
    cluster_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List all test runs, optionally filtered by cluster."""
    query = select(TestRun).order_by(TestRun.created_at.desc())
    if cluster_id:
        query = query.where(TestRun.cluster_id == cluster_id)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{test_run_id}", response_model=TestRunResponse)
async def get_test_run(test_run_id: str, db: AsyncSession = Depends(get_db)):
    """Get test run details by ID."""
    result = await db.execute(select(TestRun).where(TestRun.id == test_run_id))
    test_run = result.scalar_one_or_none()
    if not test_run:
        raise HTTPException(status_code=404, detail=f"Test run {test_run_id} not found")
    return test_run


@router.get("/{test_run_id}/results", response_model=List[TestResultResponse])
async def get_test_results(test_run_id: str, db: AsyncSession = Depends(get_db)):
    """Get all test results for a test run, with test metadata included."""
    result = await db.execute(
        select(TestResult)
        .where(TestResult.test_run_id == test_run_id)
        .options(selectinload(TestResult.test))
        .order_by(TestResult.sequence)
    )
    return result.scalars().all()


@router.get("/{test_run_id}/results/{result_id}/log", response_class=PlainTextResponse)
async def get_result_log(test_run_id: str, result_id: str, db: AsyncSession = Depends(get_db)):
    """Return the pytest log for one test in a run."""
    result = await db.execute(
        select(TestResult).where(
            TestResult.id == result_id,
            TestResult.test_run_id == test_run_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None or not row.log_file_path:
        raise HTTPException(status_code=404, detail="Log not found")
    path = _under_run(Path(row.log_file_path), test_run_id)
    return PlainTextResponse(path.read_text(encoding="utf-8", errors="replace"))


@router.get("/{test_run_id}/results/{result_id}/screenshots/{filename}")
async def get_result_screenshot(
    test_run_id: str,
    result_id: str,
    filename: str,
    db: AsyncSession = Depends(get_db),
):
    """Return one screenshot captured during a test."""
    result = await db.execute(
        select(TestResult).where(
            TestResult.id == result_id,
            TestResult.test_run_id == test_run_id,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Result not found")
    names = (row.screenshot_paths or {}).get("files") or []
    if Path(filename).name != filename or filename not in names:
        raise HTTPException(status_code=404, detail="Screenshot not found")
    path = _under_run(
        Path(settings.project_root)
        / "storage"
        / "logs"
        / "test_runs"
        / test_run_id
        / "screenshots"
        / result_id
        / filename,
        test_run_id,
    )
    return FileResponse(path)


@router.post("/{test_run_id}/stop")
async def stop_test_run(test_run_id: str, db: AsyncSession = Depends(get_db)):
    """Stop a queued or running test run."""
    result = await db.execute(select(TestRun).where(TestRun.id == test_run_id))
    test_run = result.scalar_one_or_none()
    if not test_run:
        raise HTTPException(status_code=404, detail=f"Test run {test_run_id} not found")
    if test_run.status not in ["queued", "running"]:
        raise HTTPException(
            status_code=400, detail=f"Cannot stop test run with status: {test_run.status}"
        )
    test_run.status = "stopped"
    await db.commit()
    return {"message": "Test run stop requested", "test_run_id": test_run_id}

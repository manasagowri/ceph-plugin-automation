"""Test execution service using Selenium with logging."""

import asyncio
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import Settings
from app.database import AsyncSessionLocal
from app.models.test_run import TestRun, TestResult
from app.models.test import Test
from app.services.case_overrides import cleanup_override_files, write_override_file

logger = logging.getLogger(__name__)
settings = Settings()


def get_test_log_dir(test_run_id: str) -> Path:
    log_dir = Path(settings.project_root) / "storage" / "logs" / "test_runs" / test_run_id
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def get_test_run_log_file(test_run_id: str) -> Path:
    return get_test_log_dir(test_run_id) / "run.log"


class TestRunLogger:
    """File logger for a test run that also writes structured log lines."""

    def __init__(self, test_run_id: str):
        self.log_file = get_test_run_log_file(test_run_id)
        self._fh = open(self.log_file, "a", buffering=1)  # line-buffered

    def _write(self, level: str, msg: str):
        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [{level}] {msg}\n"
        self._fh.write(line)
        logger.debug(msg)

    def info(self, msg: str):
        self._write("INFO", msg)

    def warn(self, msg: str):
        self._write("WARN", msg)

    def error(self, msg: str):
        self._write("ERROR", msg)

    def separator(self):
        self._fh.write("=" * 80 + "\n")

    def close(self):
        self._fh.close()


async def run_tests_background(test_run_id: str):
    """
    Background task: execute all selected tests for a test run.

    Flow per test:
      1. Update TestResult status → running
      2. Execute the test Python file via subprocess (pytest or direct)
      3. Stream stdout/stderr to per-test log file
      4. Update TestResult status → passed / failed + duration
      5. Update TestRun counters after each test
    After all tests: mark TestRun completed / failed.
    """
    run_log = TestRunLogger(test_run_id)
    run_log.separator()
    run_log.info(f"Test run {test_run_id} started")

    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(TestRun)
                .where(TestRun.id == test_run_id)
                .options(selectinload(TestRun.test_results))
            )
            test_run = result.scalar_one_or_none()

            if not test_run:
                run_log.error(f"TestRun {test_run_id} not found")
                return

            test_run.status = "running"
            test_run.started_at = datetime.utcnow()
            await db.commit()

        # Load test results with test details
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(TestResult)
                .where(TestResult.test_run_id == test_run_id)
                .options(selectinload(TestResult.test))
                .order_by(TestResult.sequence)
            )
            test_results = result.scalars().all()

        if not test_results:
            run_log.warn("No test results found for this run")
            await _finalize_run(test_run_id, run_log)
            return

        run_log.info(f"Running {len(test_results)} test(s) on browser: {test_run.browser} | headless: {test_run.headless}")
        run_log.separator()

        for test_result in test_results:
            success = await _run_single_test(test_run_id, test_result, test_run, run_log)
            if not success:
                await _skip_remaining_pending(test_run_id, run_log)
                break

        await _finalize_run(test_run_id, run_log)

    except Exception as e:
        run_log.error(f"Fatal error in test run: {str(e)}")
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(TestRun).where(TestRun.id == test_run_id))
            test_run = result.scalar_one_or_none()
            if test_run:
                test_run.status = "failed"
                test_run.completed_at = datetime.utcnow()
                await db.commit()
    finally:
        cleanup_override_files(test_run_id)
        run_log.separator()
        run_log.info(f"Test run {test_run_id} finished")
        run_log.close()


async def _skip_remaining_pending(test_run_id: str, run_log: TestRunLogger) -> None:
    """Mark all still-pending results as skipped after an earlier failure."""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(TestResult).where(
                TestResult.test_run_id == test_run_id,
                TestResult.status == "pending",
            )
        )
        pending = result.scalars().all()
        for tr in pending:
            tr.status = "skipped"
            tr.error_message = "Skipped after earlier failure"
        if pending:
            skipped_count = len(pending)
            run = await db.get(TestRun, test_run_id)
            if run:
                # Count skipped toward completed so UI progress reaches total
                # (passed/failed stay accurate — skipped are neither).
                run.completed_tests = (run.completed_tests or 0) + skipped_count
            await db.commit()
            run_log.warn(
                f"Stop-on-fail: skipped {skipped_count} remaining pending test(s)"
            )


async def _run_single_test(
    test_run_id: str,
    test_result: TestResult,
    test_run: TestRun,
    run_log: TestRunLogger,
) -> bool:
    """Execute a single test and update its result. Returns True if passed."""
    log_dir = get_test_log_dir(test_run_id)
    test_log_file = log_dir / f"test_{test_result.id}.log"

    # Load test details fresh
    async with AsyncSessionLocal() as db:
        t_result = await db.execute(select(Test).where(Test.id == test_result.test_id))
        test = t_result.scalar_one_or_none()

        test_name = test.display_name or test.name if test else test_result.test_id
        run_log.info(f"→ Starting test: {test_name}")
        shot_dir = get_test_log_dir(test_run_id) / "screenshots" / test_result.id
        shot_dir.mkdir(parents=True, exist_ok=True)

        cluster_env = {}
        async with AsyncSessionLocal() as db:
            run_row = await db.get(TestRun, test_run_id)
            if run_row is not None:
                from app.models.cluster import Cluster
                cluster = await db.get(Cluster, run_row.cluster_id)
                if cluster is not None:
                    cluster_env = {
                        "CEPH_DASHBOARD_URL": cluster.ceph_dashboard_url or "",
                        "CEPH_ADMIN_ADDRESS": cluster.admin_address or "",
                        "CLUSTER_TYPE": cluster.cluster_type or "",
                    }

    # Mark as running
    async with AsyncSessionLocal() as db:
        r = await db.execute(select(TestResult).where(TestResult.id == test_result.id))
        tr = r.scalar_one_or_none()
        if tr:
            tr.status = "running"
            tr.started_at = datetime.utcnow()
            tr.log_file_path = str(test_log_file)
            await db.commit()

    started = datetime.utcnow()
    success = False
    error_message = None

    try:
        if not test or not test.file_path:
            raise FileNotFoundError(f"Test file not found for test {test_result.test_id}")

        node = test.file_path
        file_part = node.split("::", 1)[0]
        test_file = Path(settings.project_root) / file_part
        if not test_file.exists():
            raise FileNotFoundError(f"Test file does not exist: {test_file}")

        browser = test_run.browser or "chrome"
        cmd = [
            sys.executable, "-m", "pytest",
            node,
            "-v",
            "--tb=short",
            "--no-header",
            f"--browser={browser}",
            f"--log-file={test_log_file}",
            "--log-file-level=DEBUG",
            "--log-cli-level=INFO",
        ]
        if test_run.headless:
            cmd.append("--headless")

        env = {
            **os.environ,
            "TEST_BROWSER": browser,
            "SELENIUM_BROWSER": browser,
            "TEST_HEADLESS": "1" if test_run.headless else "0",
            "SCREENSHOT_DIR": str(shot_dir),
            "PYTHONUNBUFFERED": "1",
            **cluster_env,
        }

        override = test_result.case_config_override or {}
        if override:
            override_path = write_override_file(test_run_id, test_result.id, override)
            env["CASE_CONFIG_OVERRIDE"] = str(override_path)
            run_log.info(f"  CASE_CONFIG_OVERRIDE={override_path}")

        run_log.info(f"  Command: {' '.join(cmd)}")

        with open(test_log_file, "w", buffering=1) as log_fh:
            log_fh.write(f"Test: {test_name}\n")
            log_fh.write(f"File: {test.file_path}\n")
            log_fh.write(f"Browser: {test_run.browser} | Headless: {test_run.headless}\n")
            log_fh.write("=" * 80 + "\n")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=env,
                cwd=str(Path(settings.project_root)),
            )

            async for line in process.stdout:  # type: ignore[union-attr]
                log_fh.write(line.decode("utf-8", errors="replace"))

            await process.wait()

        success = process.returncode == 0
        if success:
            run_log.info(f"  ✓ PASSED: {test_name}")
        else:
            error_message = f"pytest exited with code {process.returncode}"
            run_log.error(f"  ✗ FAILED: {test_name} — {error_message}")

    except Exception as e:
        error_message = str(e)
        run_log.error(f"  ✗ ERROR: {test_name} — {error_message}")
        with open(test_log_file, "a") as log_fh:
            log_fh.write(f"\nERROR: {error_message}\n")

    finally:
        duration = int((datetime.utcnow() - started).total_seconds())
        final_status = "passed" if success else "failed"

        async with AsyncSessionLocal() as db:
            r = await db.execute(select(TestResult).where(TestResult.id == test_result.id))
            tr = r.scalar_one_or_none()
            if tr:
                tr.status = final_status
                tr.executed_at = datetime.utcnow()
                tr.duration_seconds = duration
                tr.error_message = error_message
                shots = sorted(path.name for path in shot_dir.glob("*.png"))
                tr.screenshot_paths = {"files": shots}
                await db.commit()

        # Update test run counters
        async with AsyncSessionLocal() as db:
            r = await db.execute(select(TestRun).where(TestRun.id == test_run_id))
            run = r.scalar_one_or_none()
            if run:
                run.completed_tests = (run.completed_tests or 0) + 1
                if success:
                    run.passed_tests = (run.passed_tests or 0) + 1
                else:
                    run.failed_tests = (run.failed_tests or 0) + 1
                await db.commit()

    return success


async def _finalize_run(test_run_id: str, run_log: TestRunLogger):
    """Mark the test run as completed or failed based on results."""
    cleanup_override_files(test_run_id)
    async with AsyncSessionLocal() as db:
        r = await db.execute(select(TestRun).where(TestRun.id == test_run_id))
        run = r.scalar_one_or_none()
        if run:
            run.status = "failed" if (run.failed_tests or 0) > 0 else "completed"
            run.completed_at = datetime.utcnow()
            await db.commit()
            run_log.info(
                f"Run complete: {run.passed_tests} passed, "
                f"{run.failed_tests} failed, "
                f"{run.total_tests} total"
            )

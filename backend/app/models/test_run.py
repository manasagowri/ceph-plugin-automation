"""Test run and test result database models."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import JSON, String, DateTime, Integer, Text, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TestRun(Base):
    """Test execution run."""
    
    __tablename__ = "test_runs"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    cluster_id: Mapped[str] = mapped_column(String, ForeignKey("clusters.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="queued")  # queued, running, completed, failed, stopped
    browser: Mapped[str] = mapped_column(String(50), nullable=False)  # chrome, firefox, edge
    headless: Mapped[bool] = mapped_column(Boolean, default=False)
    selected_tests: Mapped[dict] = mapped_column(JSON, nullable=False)  # Array of test IDs
    total_tests: Mapped[int] = mapped_column(Integer, default=0)
    completed_tests: Mapped[int] = mapped_column(Integer, default=0)
    passed_tests: Mapped[int] = mapped_column(Integer, default=0)
    failed_tests: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    # Relationships
    cluster: Mapped["Cluster"] = relationship("Cluster", back_populates="test_runs")
    test_results: Mapped[list["TestResult"]] = relationship("TestResult", back_populates="test_run", cascade="all, delete-orphan")


class TestResult(Base):
    """Individual test result within a test run."""
    
    __tablename__ = "test_results"
    
    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    test_run_id: Mapped[str] = mapped_column(String, ForeignKey("test_runs.id"), nullable=False)
    test_id: Mapped[str] = mapped_column(String, ForeignKey("tests.id"), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="pending")  # pending, running, passed, failed, skipped
    duration_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    log_file_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    screenshot_paths: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)  # Array of screenshot paths
    case_config_override: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    executed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    # Relationships
    test_run: Mapped["TestRun"] = relationship("TestRun", back_populates="test_results")
    test: Mapped["Test"] = relationship("Test", back_populates="test_results")

# Made with Bob

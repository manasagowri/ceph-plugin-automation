"""Database configuration and session management."""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

from app.config import get_settings

settings = get_settings()

# Create async engine
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    future=True
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

# Base class for models
Base = declarative_base()


async def get_db() -> AsyncSession:
    """Dependency for getting async database sessions."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


_CLUSTER_COLUMNS = {
    "admin_address": "VARCHAR(255)",
    "health_summary": "TEXT",
    "pair_id": "VARCHAR(64)",
    "site": "VARCHAR(32)",
    "origin": "VARCHAR(32)",
    "registry_url": "VARCHAR(500)",
}

_VM_BATCH_COLUMNS = {
    "datastore": "VARCHAR(255)",
}

_TEST_RESULT_COLUMNS = {
    "case_config_override": "JSON",
    "sequence": "INTEGER DEFAULT 0",
}


def _add_missing_columns(sync_conn, table: str, columns: dict[str, str]) -> None:
    rows = sync_conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
    if not rows:
        return
    existing = {row[1] for row in rows}
    for name, ddl in columns.items():
        if name not in existing:
            sync_conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def _upgrade_sqlite(sync_conn) -> None:
    """Add columns introduced after the first SQLite file was created."""
    _add_missing_columns(sync_conn, "clusters", _CLUSTER_COLUMNS)
    _add_missing_columns(sync_conn, "vm_batches", _VM_BATCH_COLUMNS)
    _add_missing_columns(sync_conn, "test_results", _TEST_RESULT_COLUMNS)


async def init_db():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_upgrade_sqlite)

# Made with Bob

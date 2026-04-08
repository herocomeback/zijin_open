import os
import sys
from pathlib import Path

# Ensure project root (/app) is available for imports even if pytest changes CWD
PROJECT_ROOT = str(Path(__file__).resolve().parents[1])
if PROJECT_ROOT in sys.path:
    sys.path.remove(PROJECT_ROOT)
sys.path.insert(0, PROJECT_ROOT)
sys.modules.pop("app", None)

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.db.base import Base

# Use the real database URL from settings, but replace driver with async one if needed
# settings.DATABASE_URL usually is postgresql://...
# for async we need postgresql+asyncpg:// or postgresql+psycopg://
# But wait, our project uses psycopg 3 which supports async naturally?
# Let's check how app/db/models.py or main.py creates async engine.

# Actually, let's just look at app/db/session.py if it exists, or create a fresh engine here.
# Since we are running inside container, DATABASE_URL env var should be set.

@pytest_asyncio.fixture(scope="function")
async def db_engine():
    # Ensure we use async driver
    db_url = settings.DATABASE_URL.replace("postgresql://", "postgresql+psycopg://")
    engine = create_async_engine(db_url, echo=False, future=True)
    yield engine
    await engine.dispose()

@pytest_asyncio.fixture(scope="function")
async def db(db_engine):
    async_session = sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session() as session:
        yield session
        # Rollback after each test to keep DB clean? 
        # Or we manually clean up in test.
        # For integration tests, manual cleanup or transaction rollback is better.
        await session.rollback()

# We need to override event_loop policy for async tests if needed, 
# but pytest-asyncio handles it well usually.

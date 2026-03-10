"""CRUD service layer for Job operations."""

import logging
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job, JobStatus
from app.schemas.job import JobCreate, JobUpdate

logger = logging.getLogger(__name__)


async def create_job(session: AsyncSession, payload: JobCreate) -> Job:
    """Persist a new Job and return the managed instance.

    Args:
        session: Active async database session.
        payload: Validated creation payload.

    Returns:
        The newly created Job ORM object.

    Raises:
        SQLAlchemyError: On database-level failure.
    """
    job = Job(prompt=payload.prompt, status=JobStatus.PENDING)
    session.add(job)
    await session.flush()
    await session.refresh(job)
    logger.info("Created job %s", job.id)
    return job


async def get_job(session: AsyncSession, job_id: str) -> Job | None:
    """Fetch a single job by primary key.

    Args:
        session: Active async database session.
        job_id: UUID string of the job.

    Returns:
        The Job if found, otherwise ``None``.
    """
    return await session.get(Job, job_id)


async def list_jobs(
    session: AsyncSession,
    *,
    offset: int = 0,
    limit: int = 50,
) -> Sequence[Job]:
    """Return a paginated list of jobs ordered by creation date descending.

    Args:
        session: Active async database session.
        offset: Number of rows to skip.
        limit: Maximum rows to return.

    Returns:
        A sequence of Job instances.
    """
    stmt = select(Job).order_by(Job.created_at.desc()).offset(offset).limit(limit)
    result = await session.execute(stmt)
    return result.scalars().all()


async def update_job(
    session: AsyncSession,
    job_id: str,
    payload: JobUpdate,
) -> Job | None:
    """Apply a partial update to an existing job.

    Args:
        session: Active async database session.
        job_id: UUID string of the job.
        payload: Fields to update (``None`` values are skipped).

    Returns:
        The updated Job, or ``None`` if not found.
    """
    job = await session.get(Job, job_id)
    if job is None:
        return None

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(job, field, value)

    await session.flush()
    await session.refresh(job)
    logger.info("Updated job %s – %s", job_id, update_data)
    return job


async def delete_job(session: AsyncSession, job_id: str) -> bool:
    """Delete a job and its cascaded leads.

    Args:
        session: Active async database session.
        job_id: UUID string of the job.

    Returns:
        ``True`` if the row was deleted, ``False`` if it did not exist.
    """
    job = await session.get(Job, job_id)
    if job is None:
        return False
    await session.delete(job)
    await session.flush()
    logger.info("Deleted job %s", job_id)
    return True

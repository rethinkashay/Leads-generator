"""Job API router — admin CRUD endpoints for lead-generation jobs.

The primary ``POST`` (create + orchestrate) and ``GET /{id}`` (status)
routes live in ``endpoints.py``.  This router provides supplementary
list / update / delete operations.
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.job import JobRead, JobReadWithLeads, JobUpdate
from app.services import job_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["Jobs (Admin)"])


@router.get("", response_model=list[JobRead])
async def list_jobs(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
) -> list[JobRead]:
    """List jobs with pagination (newest first)."""
    jobs = await job_service.list_jobs(db, offset=offset, limit=limit)
    return [JobRead.model_validate(j) for j in jobs]


@router.get("/{job_id}/detail", response_model=JobReadWithLeads)
async def get_job_detail(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> JobReadWithLeads:
    """Retrieve a single job with all nested leads (admin view)."""
    job = await job_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobReadWithLeads.model_validate(job)


@router.patch("/{job_id}", response_model=JobRead)
async def update_job(
    job_id: str,
    payload: JobUpdate,
    db: AsyncSession = Depends(get_db),
) -> JobRead:
    """Partially update a job (e.g. change status)."""
    job = await job_service.update_job(db, job_id, payload)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobRead.model_validate(job)


@router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a job and all its associated leads."""
    deleted = await job_service.delete_job(db, job_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Job not found")

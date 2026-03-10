"""Pipeline API endpoints — create jobs, poll status, fetch leads.

These are the primary routes consumed by the frontend dashboard.  They
replace the raw CRUD ``POST`` and ``GET /{id}`` in the jobs router with
pipeline-aware versions that trigger background orchestration.
"""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.job import JobCreate, JobRead
from app.schemas.lead import LeadRead
from app.services import job_service, lead_service
from app.services.orchestrator import run_lead_generation_job

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Pipeline"])


# ── POST /api/jobs ────────────────────────────────────────────────────────


@router.post("/jobs", response_model=JobRead, status_code=201)
async def create_job(
    payload: JobCreate,
    db: AsyncSession = Depends(get_db),
) -> JobRead:
    """Accept a natural-language prompt and kick off lead generation.

    1. Persists a new ``Job`` row with status ``PENDING``.
    2. Fires the background orchestrator (non-blocking).
    3. Returns the Job ID so the client can poll for progress.
    """
    try:
        job = await job_service.create_job(db, payload)
    except Exception as exc:
        logger.exception("Failed to create job")
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    # Fire-and-forget: runs on the same event loop, outside the request.
    asyncio.create_task(
        run_lead_generation_job(job.id, job.prompt),
        name=f"leadgen-{job.id}",
    )
    logger.info("Job %s created and orchestrator dispatched", job.id)

    return JobRead.model_validate(job)


# ── GET /api/jobs/{job_id} ────────────────────────────────────────────────


@router.get("/jobs/{job_id}", response_model=JobRead)
async def get_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
) -> JobRead:
    """Return the current status of a job (light — no nested leads)."""
    job = await job_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobRead.model_validate(job)


# ── GET /api/jobs/{job_id}/leads ──────────────────────────────────────────


@router.get("/jobs/{job_id}/leads", response_model=list[LeadRead])
async def get_job_leads(
    job_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> list[LeadRead]:
    """Return leads associated with a job (paginated, newest first)."""
    job = await job_service.get_job(db, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    leads = await lead_service.list_leads_by_job(
        db, job_id, offset=offset, limit=limit
    )
    return [LeadRead.model_validate(lead) for lead in leads]

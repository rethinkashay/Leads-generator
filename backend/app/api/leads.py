"""Lead API router — CRUD endpoints for business leads."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.lead import LeadCreate, LeadRead, LeadUpdate
from app.services import lead_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/leads", tags=["Leads"])


@router.post("", response_model=LeadRead, status_code=201)
async def create_lead(
    payload: LeadCreate,
    db: AsyncSession = Depends(get_db),
) -> LeadRead:
    """Attach a new lead to an existing job."""
    try:
        lead = await lead_service.create_lead(db, payload)
        return LeadRead.model_validate(lead)
    except Exception as exc:
        logger.exception("Failed to create lead")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/bulk", response_model=list[LeadRead], status_code=201)
async def create_leads_bulk(
    payloads: list[LeadCreate],
    db: AsyncSession = Depends(get_db),
) -> list[LeadRead]:
    """Insert multiple leads in one request."""
    try:
        leads = await lead_service.create_leads_bulk(db, payloads)
        return [LeadRead.model_validate(l) for l in leads]
    except Exception as exc:
        logger.exception("Failed to bulk-create leads")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/by-job/{job_id}", response_model=list[LeadRead])
async def list_leads_by_job(
    job_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
) -> list[LeadRead]:
    """List leads belonging to a specific job."""
    leads = await lead_service.list_leads_by_job(
        db, job_id, offset=offset, limit=limit
    )
    return [LeadRead.model_validate(l) for l in leads]


@router.get("/{lead_id}", response_model=LeadRead)
async def get_lead(
    lead_id: str,
    db: AsyncSession = Depends(get_db),
) -> LeadRead:
    """Retrieve a single lead by ID."""
    lead = await lead_service.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return LeadRead.model_validate(lead)


@router.patch("/{lead_id}", response_model=LeadRead)
async def update_lead(
    lead_id: str,
    payload: LeadUpdate,
    db: AsyncSession = Depends(get_db),
) -> LeadRead:
    """Partially update a lead."""
    lead = await lead_service.update_lead(db, lead_id, payload)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    return LeadRead.model_validate(lead)


@router.delete("/{lead_id}", status_code=204)
async def delete_lead(
    lead_id: str,
    db: AsyncSession = Depends(get_db),
) -> None:
    """Delete a single lead."""
    deleted = await lead_service.delete_lead(db, lead_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Lead not found")

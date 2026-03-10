"""CRUD service layer for Lead operations."""

import logging
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.lead import Lead
from app.schemas.lead import LeadCreate, LeadUpdate

logger = logging.getLogger(__name__)


async def create_lead(session: AsyncSession, payload: LeadCreate) -> Lead:
    """Persist a new Lead linked to an existing Job.

    Args:
        session: Active async database session.
        payload: Validated creation payload.

    Returns:
        The newly created Lead ORM object.

    Raises:
        SQLAlchemyError: On database-level failure (e.g. FK violation).
    """
    lead = Lead(**payload.model_dump())
    session.add(lead)
    await session.flush()
    await session.refresh(lead)
    logger.info("Created lead %s for job %s", lead.id, lead.job_id)
    return lead


async def create_leads_bulk(
    session: AsyncSession,
    payloads: list[LeadCreate],
) -> list[Lead]:
    """Insert multiple leads in a single flush.

    Args:
        session: Active async database session.
        payloads: List of validated creation payloads.

    Returns:
        List of newly created Lead ORM objects.
    """
    leads = [Lead(**p.model_dump()) for p in payloads]
    session.add_all(leads)
    await session.flush()
    for lead in leads:
        await session.refresh(lead)
    logger.info("Bulk-created %d leads", len(leads))
    return leads


async def get_lead(session: AsyncSession, lead_id: str) -> Lead | None:
    """Fetch a single lead by primary key.

    Args:
        session: Active async database session.
        lead_id: UUID string of the lead.

    Returns:
        The Lead if found, otherwise ``None``.
    """
    return await session.get(Lead, lead_id)


async def list_leads_by_job(
    session: AsyncSession,
    job_id: str,
    *,
    offset: int = 0,
    limit: int = 100,
) -> Sequence[Lead]:
    """Return paginated leads belonging to a specific job.

    Args:
        session: Active async database session.
        job_id: Parent job UUID.
        offset: Number of rows to skip.
        limit: Maximum rows to return.

    Returns:
        A sequence of Lead instances.
    """
    stmt = (
        select(Lead)
        .where(Lead.job_id == job_id)
        .order_by(Lead.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    result = await session.execute(stmt)
    return result.scalars().all()


async def update_lead(
    session: AsyncSession,
    lead_id: str,
    payload: LeadUpdate,
) -> Lead | None:
    """Apply a partial update to an existing lead.

    Args:
        session: Active async database session.
        lead_id: UUID string of the lead.
        payload: Fields to update (``None`` values are skipped).

    Returns:
        The updated Lead, or ``None`` if not found.
    """
    lead = await session.get(Lead, lead_id)
    if lead is None:
        return None

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(lead, field, value)

    await session.flush()
    await session.refresh(lead)
    logger.info("Updated lead %s – %s", lead_id, update_data)
    return lead


async def delete_lead(session: AsyncSession, lead_id: str) -> bool:
    """Delete a single lead.

    Args:
        session: Active async database session.
        lead_id: UUID string of the lead.

    Returns:
        ``True`` if deleted, ``False`` if not found.
    """
    lead = await session.get(Lead, lead_id)
    if lead is None:
        return False
    await session.delete(lead)
    await session.flush()
    logger.info("Deleted lead %s", lead_id)
    return True

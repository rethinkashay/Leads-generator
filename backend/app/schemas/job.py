"""Pydantic schemas for Job request/response validation."""

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class JobStatus(str, Enum):
    """Mirror of the ORM enum for API serialisation."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Requests ──────────────────────────────────────────────────────────────


class JobCreate(BaseModel):
    """Payload to create a new lead-generation job."""

    prompt: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        examples=["Find 50 plumbers in Austin with no website"],
    )


class JobUpdate(BaseModel):
    """Partial update payload for an existing job."""

    status: JobStatus | None = None
    total_leads: int | None = Field(default=None, ge=0)
    error_message: str | None = None


# ── Responses ─────────────────────────────────────────────────────────────


class JobRead(BaseModel):
    """Full job representation returned to the client."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    prompt: str
    status: JobStatus
    total_leads: int
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class JobReadWithLeads(JobRead):
    """Job with its nested leads — used on the detail endpoint."""

    leads: list["LeadRead"] = []


# Deferred import to avoid circular refs at module level.
from app.schemas.lead import LeadRead  # noqa: E402

JobReadWithLeads.model_rebuild()

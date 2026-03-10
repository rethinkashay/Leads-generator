"""Pydantic schemas for Lead request/response validation."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ── Requests ──────────────────────────────────────────────────────────────


class LeadCreate(BaseModel):
    """Payload to attach a new lead to an existing job."""

    job_id: str
    business_name: str = Field(..., min_length=1, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=500)
    rating: float | None = Field(default=None, ge=0.0, le=5.0)
    detected_opportunity: str | None = None


class LeadUpdate(BaseModel):
    """Partial update payload for a lead."""

    business_name: str | None = Field(default=None, max_length=255)
    location: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=255)
    website: str | None = Field(default=None, max_length=500)
    rating: float | None = Field(default=None, ge=0.0, le=5.0)
    detected_opportunity: str | None = None


# ── Responses ─────────────────────────────────────────────────────────────


class LeadRead(BaseModel):
    """Full lead representation returned to the client."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    business_name: str
    location: str | None
    phone: str | None
    email: str | None
    website: str | None
    rating: float | None
    detected_opportunity: str | None
    created_at: datetime

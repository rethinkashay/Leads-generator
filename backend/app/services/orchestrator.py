"""Background job orchestrator — ties AI, scraper, and DB layers together.

Exposes a single entry point:

    ``run_lead_generation_job(job_id, prompt)``

This coroutine is designed to be launched via ``asyncio.create_task`` from
a FastAPI route handler so the HTTP response returns immediately while the
pipeline executes in the background on the same event loop.

Pipeline stages::

    PENDING ──► RUNNING ──► extract_intent ──► search_businesses
                                                     │
                                    ┌────────────────┘
                                    ▼
                              for each business (semaphore-bounded)
                                    │
                              deep_crawl(url)
                                    │
                              analyze_lead(text)
                                    │
                              persist Lead row
                                    │
                                    ▼
                               COMPLETED  (or FAILED on fatal error)
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from app.core.config import settings
from app.core.database import async_session_factory
from app.models.job import Job, JobStatus
from app.models.lead import Lead
from app.schemas.lead import LeadCreate
from app.services import ai_agent
from app.services.ai_agent import LeadAnalysis, ParsedIntent
from app.services.scraper import BusinessResult, PageData, ScraperEngine

logger = logging.getLogger(__name__)


# ── DB helpers (own sessions — runs outside request lifecycle) ────────────


async def _set_job_status(
    job_id: str,
    status: JobStatus,
    *,
    total_leads: int | None = None,
    error_message: str | None = None,
) -> None:
    """Atomically update a job's status in an independent session.

    Args:
        job_id: UUID of the job to update.
        status: New lifecycle status.
        total_leads: Optional lead count to set.
        error_message: Optional error detail (for FAILED status).
    """
    async with async_session_factory() as session:
        try:
            job = await session.get(Job, job_id)
            if job is None:
                logger.error("_set_job_status: job %s not found", job_id)
                return
            job.status = status
            job.updated_at = datetime.now(timezone.utc)
            if total_leads is not None:
                job.total_leads = total_leads
            if error_message is not None:
                job.error_message = error_message
            await session.commit()
            logger.info("Job %s → %s", job_id, status.value)
        except Exception:
            await session.rollback()
            logger.exception("_set_job_status: failed to update job %s", job_id)
            raise


async def _persist_lead(payload: LeadCreate) -> str | None:
    """Insert a single lead in its own session.

    Returns the new lead ID on success, ``None`` on failure.  Failures are
    logged but never raised — the caller decides whether to continue.
    """
    async with async_session_factory() as session:
        try:
            lead = Lead(**payload.model_dump())
            session.add(lead)
            await session.flush()
            await session.refresh(lead)
            await session.commit()
            logger.debug("Persisted lead %s (%s)", lead.id, lead.business_name)
            return lead.id
        except Exception:
            await session.rollback()
            logger.exception(
                "Failed to persist lead for %s", payload.business_name
            )
            return None


# ── Lead builder ──────────────────────────────────────────────────────────


def _build_lead(
    job_id: str,
    biz: BusinessResult,
    page_data: PageData | None,
    analysis: LeadAnalysis | None,
) -> LeadCreate:
    """Merge scraper + AI data into a ``LeadCreate`` schema.

    Priority order (highest wins): AI analysis > deep-crawl > Maps listing.
    """
    email: str | None = None
    phone: str | None = biz.phone
    detected_opportunity: str | None = None

    # Layer 1: deep-crawl extractions
    if page_data and page_data.success:
        if page_data.emails:
            email = page_data.emails[0]
        if page_data.phones and not phone:
            phone = page_data.phones[0]

    # Layer 2: AI analysis (highest authority)
    if analysis:
        if analysis.emails:
            email = analysis.emails[0]
        if analysis.phones and not phone:
            phone = analysis.phones[0]
        if analysis.detected_opportunity:
            detected_opportunity = analysis.detected_opportunity

    return LeadCreate(
        job_id=job_id,
        business_name=biz.business_name,
        location=biz.location,
        phone=phone,
        email=email,
        website=biz.website,
        rating=biz.rating,
        detected_opportunity=detected_opportunity,
    )


# ── Orchestrator ──────────────────────────────────────────────────────────


async def run_lead_generation_job(job_id: str, prompt: str) -> None:
    """Execute the full lead-generation pipeline in the background.

    This function is **fire-and-forget** — it manages its own DB sessions,
    catches fatal errors, and always leaves the job in a terminal state
    (``COMPLETED`` or ``FAILED``).

    Per-lead failures (scrape timeout, AI refusal, DB insert error) are
    logged and skipped so one bad lead never kills the entire job.

    Args:
        job_id: UUID of the already-persisted Job row.
        prompt: The user's original natural-language query.
    """
    logger.info("▶ Orchestrator started  job=%s  prompt=%r", job_id, prompt)

    try:
        # ── Stage 1: mark RUNNING ─────────────────────────────────────
        await _set_job_status(job_id, JobStatus.RUNNING)

        # ── Stage 2: AI intent extraction ─────────────────────────────
        logger.info("[%s] Extracting intent …", job_id)
        intent: ParsedIntent = await ai_agent.extract_intent(prompt)
        constraints: dict = intent.model_dump()
        logger.info(
            "[%s] Intent: industry=%r  location=%r  limit=%d  "
            "missing=%s  required=%s  query=%r",
            job_id,
            intent.industry,
            intent.location,
            intent.limit,
            intent.missing_features,
            intent.required_features,
            intent.search_query,
        )

        # ── Stage 3: search businesses ────────────────────────────────
        logger.info("[%s] Searching businesses …", job_id)
        async with ScraperEngine() as engine:
            businesses: list[BusinessResult] = await engine.search_businesses(
                intent.search_query, intent.limit
            )
            logger.info(
                "[%s] Search returned %d businesses", job_id, len(businesses)
            )

            if not businesses:
                await _set_job_status(
                    job_id, JobStatus.COMPLETED, total_leads=0
                )
                logger.info("▶ Orchestrator finished (0 results)  job=%s", job_id)
                return

            # ── Stage 4: concurrent deep-crawl + AI analysis ──────────
            semaphore = asyncio.Semaphore(settings.SCRAPER_CONCURRENCY)
            results: list[bool] = []

            async def _process_one(
                idx: int, biz: BusinessResult
            ) -> bool:
                """Scrape, analyse, and persist a single lead.

                Returns ``True`` if the lead was successfully stored.
                """
                async with semaphore:
                    tag = f"[{job_id}][{idx + 1}/{len(businesses)}]"
                    logger.info(
                        "%s Processing %r …", tag, biz.business_name
                    )

                    # -- deep crawl --
                    page_data: PageData | None = None
                    if biz.website:
                        try:
                            page_data = await engine.deep_crawl(biz.website)
                            logger.debug(
                                "%s Crawled %s  success=%s  chars=%d",
                                tag,
                                biz.website,
                                page_data.success,
                                len(page_data.visible_text),
                            )
                        except Exception:
                            logger.warning(
                                "%s Deep-crawl failed for %s, continuing",
                                tag,
                                biz.website,
                                exc_info=True,
                            )

                    # -- AI analysis --
                    analysis: LeadAnalysis | None = None
                    has_text = (
                        page_data is not None
                        and page_data.success
                        and len(page_data.visible_text) > 50
                    )
                    if has_text:
                        try:
                            analysis = await ai_agent.analyze_lead(
                                page_data.visible_text, constraints  # type: ignore[union-attr]
                            )
                            logger.debug(
                                "%s AI score=%d  opportunity=%r",
                                tag,
                                analysis.opportunity_score,
                                analysis.detected_opportunity[:60]
                                if analysis.detected_opportunity
                                else "",
                            )
                        except Exception:
                            logger.warning(
                                "%s AI analysis failed for %r, continuing",
                                tag,
                                biz.business_name,
                                exc_info=True,
                            )

                    # -- persist lead --
                    lead_payload = _build_lead(
                        job_id, biz, page_data, analysis
                    )
                    lead_id = await _persist_lead(lead_payload)
                    if lead_id:
                        logger.info(
                            "%s ✓ Lead %s persisted", tag, lead_id
                        )
                        return True

                    logger.warning(
                        "%s ✗ Lead persist failed for %r",
                        tag,
                        biz.business_name,
                    )
                    return False

            results = await asyncio.gather(
                *[_process_one(i, b) for i, b in enumerate(businesses)]
            )

        # ── Stage 5: finalise ─────────────────────────────────────────
        total_leads = sum(results)
        await _set_job_status(
            job_id, JobStatus.COMPLETED, total_leads=total_leads
        )
        logger.info(
            "▶ Orchestrator finished  job=%s  leads=%d/%d",
            job_id,
            total_leads,
            len(businesses),
        )

    except Exception as exc:
        logger.exception("▶ Orchestrator FATAL  job=%s", job_id)
        try:
            await _set_job_status(
                job_id,
                JobStatus.FAILED,
                error_message=f"{type(exc).__name__}: {exc}",
            )
        except Exception:
            logger.exception(
                "Could not mark job %s as FAILED — DB may be down", job_id
            )

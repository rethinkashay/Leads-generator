"""AI Agent Controller — intent extraction and lead analysis via Google Gemini.

This module provides two primary functions:

* ``extract_intent``  – parse a natural-language user prompt into structured
  search parameters the scraper can consume.
* ``analyze_lead``    – evaluate raw website text against user constraints and
  produce a factual opportunity assessment.

Both functions enforce **structured JSON output** through the Gemini SDK's
``response_schema`` parameter backed by Pydantic models, and are designed
with explicit anti-hallucination system instructions.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from pydantic import BaseModel, Field

from google import genai
from google.genai import types as genai_types

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Pydantic response schemas (fed directly to Gemini) ────────────────────


class ParsedIntent(BaseModel):
    """Structured representation of a user's lead-generation request.

    This schema is enforced on the Gemini response so the output is always
    machine-parseable and free of extraneous prose.
    """

    industry: str = Field(
        ...,
        description="Business category or trade, e.g. 'plumber', 'dentist'.",
    )
    location: str = Field(
        ...,
        description="Geographic area for the search, e.g. 'Austin, TX'.",
    )
    limit: int = Field(
        ge=1,
        le=500,
        description="Maximum number of leads requested.",
    )
    required_features: list[str] = Field(
        description=(
            "Website features the business MUST possess to be relevant, "
            "e.g. ['online booking', 'customer reviews']."
        ),
    )
    missing_features: list[str] = Field(
        description=(
            "Website features the business should be LACKING — these represent "
            "sales opportunities, e.g. ['website', 'chatbot', 'SSL certificate']."
        ),
    )
    search_query: str = Field(
        ...,
        description=(
            "An optimised, short search-engine query string derived from the "
            "user prompt, suitable for Google Maps or a directory search."
        ),
    )


class LeadAnalysis(BaseModel):
    """AI-generated analysis of a single scraped website.

    Every field must be derived **exclusively** from the provided text —
    fabricated data is never acceptable.
    """

    emails: list[str] = Field(
        description="Email addresses found verbatim in the page text.",
    )
    phones: list[str] = Field(
        description="Phone numbers found verbatim in the page text.",
    )
    detected_opportunity: str = Field(
        description=(
            "Concise, comma-separated list of factual deficiencies or sales "
            "opportunities observed on this website.  Example: "
            "'Outdated copyright year (2019), no online booking widget, "
            "missing SSL certificate'.  Return an empty string if no "
            "clear opportunity is found."
        ),
    )
    opportunity_score: int = Field(
        ge=0,
        le=10,
        description=(
            "0-10 rating of lead quality.  0 = no opportunity, "
            "10 = extremely strong opportunity.  Base this strictly on "
            "observable evidence in the text."
        ),
    )
    missing_features: list[str] = Field(
        description=(
            "Specific features from the user's constraints that are "
            "verifiably absent from the website text."
        ),
    )


# ── System prompts (anti-hallucination) ───────────────────────────────────

_INTENT_SYSTEM_PROMPT: str = """\
You are a **precise query-decomposition engine** for a lead-generation \
platform.  Your sole task is to parse a user's natural-language request \
into structured search parameters.

RULES — follow these without exception:
1. Only extract information that is **explicitly stated or directly implied** \
   by the user's words.
2. Never infer, assume, or fabricate any parameter the user did not mention.
3. If the user does not specify a limit, default to 20.
4. If a feature is described as something the business should NOT have \
   (e.g. "with no website", "without SEO"), place it in `missing_features`.
5. If a feature is described as something the business MUST have \
   (e.g. "with good reviews", "that offer emergency service"), place it in \
   `required_features`.
6. `search_query` must be a short, natural search string suitable for \
   Google Maps — include only the industry and location.
"""

_ANALYSIS_SYSTEM_PROMPT: str = """\
You are a **strict, objective data-extraction and analysis engine**.  \
You receive the visible text of a business website and a set of user-defined \
constraints.  Your task is to evaluate the website text and produce a \
factual assessment.

RULES — follow these without exception:
1. **Never fabricate data.**  Only report emails and phone numbers that \
   appear verbatim in the provided text.
2. For `detected_opportunity`, list only deficiencies that are **directly \
   observable** from the text (e.g. an outdated copyright year, absence of \
   specific keywords like "book online", "chat", "SSL").
3. For `missing_features`, only flag a feature as missing if you can \
   confirm it is not mentioned anywhere in the text.
4. If the text is empty, too short to analyse, or a parking / error page, \
   set `opportunity_score` to 0 and `detected_opportunity` to an empty string.
5. Be conservative — when uncertain, report nothing rather than guess.
6. `opportunity_score` must reflect the **strength and quantity** of \
   observable opportunities, not a general quality judgement of the business.
"""


# ── Client singleton ──────────────────────────────────────────────────────

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    """Return a lazily-initialised Gemini client.

    Raises:
        RuntimeError: If ``GEMINI_API_KEY`` is not configured.
    """
    global _client
    if _client is not None:
        return _client

    if not settings.GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not set.  Add it to your .env file or "
            "export it as an environment variable."
        )

    _client = genai.Client(api_key=settings.GEMINI_API_KEY)
    logger.info("Gemini client initialised (model=%s)", settings.GEMINI_MODEL)
    return _client


# ── Retry helper ──────────────────────────────────────────────────────────


async def _call_gemini_with_retry(
    *,
    contents: str | list[genai_types.Content],
    system_instruction: str,
    response_schema: type[BaseModel],
) -> BaseModel:
    """Call Gemini with structured-output enforcement and exponential back-off.

    Retries on transient server errors (5xx) and rate-limit responses (429).
    Non-retryable client errors (4xx except 429) are raised immediately.

    Args:
        contents: The user-turn text or a list of Content objects.
        system_instruction: The system prompt for this call.
        response_schema: A Pydantic model class that Gemini must conform to.

    Returns:
        An instance of *response_schema* parsed from Gemini's response.

    Raises:
        RuntimeError: After exhausting all retries.
        google.genai.errors.ClientError: On non-retryable 4xx errors.
    """
    client = _get_client()
    last_exc: Exception | None = None

    for attempt in range(1, settings.GEMINI_MAX_RETRIES + 1):
        try:
            response = await client.aio.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config=genai_types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                    temperature=settings.GEMINI_TEMPERATURE,
                ),
            )

            raw_text: str = response.text or ""
            if not raw_text.strip():
                raise ValueError("Gemini returned an empty response body")

            return response_schema.model_validate_json(raw_text)

        except Exception as exc:
            last_exc = exc
            exc_str = str(exc)

            # Non-retryable client errors (except rate-limit).
            is_client_error = "400" in exc_str or "403" in exc_str or "404" in exc_str
            if is_client_error:
                logger.error(
                    "Gemini non-retryable error (attempt %d): %s",
                    attempt,
                    exc_str,
                )
                raise

            # Retryable: 429, 500, 503, network, parse failures.
            wait = 2 ** attempt
            logger.warning(
                "Gemini call failed (attempt %d/%d), retrying in %ds: %s",
                attempt,
                settings.GEMINI_MAX_RETRIES,
                wait,
                exc_str,
            )
            await asyncio.sleep(wait)

    raise RuntimeError(
        f"Gemini call failed after {settings.GEMINI_MAX_RETRIES} attempts"
    ) from last_exc


# ── Public API ────────────────────────────────────────────────────────────


async def extract_intent(user_prompt: str) -> ParsedIntent:
    """Parse a natural-language lead-generation prompt into structured params.

    Uses Gemini with a strict JSON schema to decompose free-text into
    industry, location, limit, required/missing features, and an optimised
    search query.

    Args:
        user_prompt: The raw prompt from the user, e.g.
            ``"Find 50 plumbers in Austin with no website"``.

    Returns:
        A validated ``ParsedIntent`` instance.

    Raises:
        RuntimeError: If the Gemini API call fails after retries.
    """
    logger.info("extract_intent: processing prompt: %r", user_prompt)

    result = await _call_gemini_with_retry(
        contents=user_prompt,
        system_instruction=_INTENT_SYSTEM_PROMPT,
        response_schema=ParsedIntent,
    )

    parsed = result if isinstance(result, ParsedIntent) else ParsedIntent.model_validate(result)
    logger.info(
        "extract_intent: industry=%r location=%r limit=%d missing=%s",
        parsed.industry,
        parsed.location,
        parsed.limit,
        parsed.missing_features,
    )
    return parsed


async def analyze_lead(
    raw_text: str,
    constraints: dict[str, Any],
) -> LeadAnalysis:
    """Evaluate scraped website text against user constraints via Gemini.

    The function truncates excessively long input to stay within token
    budgets and instructs Gemini to perform strictly factual analysis.

    Args:
        raw_text: The visible text extracted from the business website.
        constraints: Dict of user constraints — typically the serialised
            ``ParsedIntent`` (keys: ``missing_features``,
            ``required_features``, ``industry``, ``location``).

    Returns:
        A validated ``LeadAnalysis`` instance.

    Raises:
        RuntimeError: If the Gemini API call fails after retries.
    """
    # Truncate to stay within token budget.
    max_chars: int = settings.GEMINI_MAX_INPUT_CHARS
    truncated = raw_text[:max_chars]
    if len(raw_text) > max_chars:
        truncated += "\n[…TEXT TRUNCATED…]"
        logger.debug(
            "analyze_lead: truncated input from %d to %d chars",
            len(raw_text),
            max_chars,
        )

    # Build a clear, structured user message.
    constraint_block = (
        f"Industry: {constraints.get('industry', 'unknown')}\n"
        f"Location: {constraints.get('location', 'unknown')}\n"
        f"Features that SHOULD be missing (opportunities): "
        f"{constraints.get('missing_features', [])}\n"
        f"Features that MUST be present: "
        f"{constraints.get('required_features', [])}"
    )

    user_message = (
        f"=== USER CONSTRAINTS ===\n{constraint_block}\n\n"
        f"=== WEBSITE TEXT (analyse this) ===\n{truncated}"
    )

    logger.info(
        "analyze_lead: sending %d chars to Gemini for analysis",
        len(user_message),
    )

    result = await _call_gemini_with_retry(
        contents=user_message,
        system_instruction=_ANALYSIS_SYSTEM_PROMPT,
        response_schema=LeadAnalysis,
    )

    analysis = result if isinstance(result, LeadAnalysis) else LeadAnalysis.model_validate(result)
    logger.info(
        "analyze_lead: score=%d opportunities=%r",
        analysis.opportunity_score,
        analysis.detected_opportunity[:80] if analysis.detected_opportunity else "",
    )
    return analysis

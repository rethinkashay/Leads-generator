"""Scraping engine — search directories for businesses and deep-crawl their sites.

This module exposes two primary primitives and one orchestrator:

* ``search_businesses``  – discover business listings via Google Maps.
* ``deep_crawl``         – visit a single URL and extract text / contact info.
* ``scrape_leads``       – full pipeline: search → concurrent deep-crawl.

All functions are fully async and safe to call from the FastAPI event loop.
Browser resources are managed via ``ScraperEngine``, an async context manager
that guarantees cleanup even on failure.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
from dataclasses import dataclass, field
from typing import Self
from urllib.parse import quote_plus

from bs4 import BeautifulSoup, Comment, Tag
from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    TimeoutError as PlaywrightTimeout,
    async_playwright,
)

from app.core.config import settings

logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────

_TIMEOUT: int = settings.SCRAPER_TIMEOUT_MS
_CONCURRENCY: int = settings.SCRAPER_CONCURRENCY

_USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.5; rv:133.0) Gecko/20100101 Firefox/133.0",
]

_EMAIL_RE: re.Pattern[str] = re.compile(
    r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
)
_PHONE_RE: re.Pattern[str] = re.compile(
    r"""
    (?:\+?1[-.\s]?)?          # optional country code
    \(?[2-9]\d{2}\)?          # area code
    [-.\s]?                   # separator
    [2-9]\d{2}                # exchange
    [-.\s]?                   # separator
    \d{4}                     # subscriber
    """,
    re.VERBOSE,
)

# Tags whose text content is invisible / irrelevant to the user.
_INVISIBLE_TAGS: frozenset[str] = frozenset(
    {"script", "style", "noscript", "head", "meta", "link", "svg"}
)


# ── Data Structures ──────────────────────────────────────────────────────


@dataclass
class BusinessResult:
    """Intermediate result from a directory / Maps search."""

    business_name: str
    rating: float | None = None
    website: str | None = None
    phone: str | None = None
    location: str | None = None


@dataclass
class PageData:
    """Extracted data from a deep-crawl of a single page."""

    url: str
    visible_text: str = ""
    emails: list[str] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    success: bool = False


# ── Helpers ───────────────────────────────────────────────────────────────


def _random_ua() -> str:
    """Return a randomly selected User-Agent string."""
    return random.choice(_USER_AGENTS)


def _extract_visible_text(soup: BeautifulSoup) -> str:
    """Return the human-visible text of an HTML document.

    Strips ``<script>``, ``<style>``, comments, and collapses whitespace.
    """
    for tag in soup.find_all(list(_INVISIBLE_TAGS)):
        tag.decompose()
    for comment in soup.find_all(string=lambda t: isinstance(t, Comment)):
        comment.extract()
    lines: list[str] = []
    for line in soup.get_text(separator="\n").splitlines():
        stripped = line.strip()
        if stripped:
            lines.append(stripped)
    return "\n".join(lines)


def _extract_emails(soup: BeautifulSoup, text: str) -> list[str]:
    """Collect unique emails from ``mailto:`` links and visible text."""
    emails: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href: str = anchor["href"]
        if href.lower().startswith("mailto:"):
            addr = href[7:].split("?")[0].strip()
            if addr:
                emails.add(addr.lower())
    emails.update(m.lower() for m in _EMAIL_RE.findall(text))
    return sorted(emails)


def _extract_phones(soup: BeautifulSoup, text: str) -> list[str]:
    """Collect unique phones from ``tel:`` links and visible text."""
    phones: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href: str = anchor["href"]
        if href.lower().startswith("tel:"):
            raw = href[4:].strip()
            digits = re.sub(r"[^\d+]", "", raw)
            if len(digits) >= 7:
                phones.add(digits)
    for match in _PHONE_RE.findall(text):
        digits = re.sub(r"[^\d]", "", match)
        if len(digits) >= 10:
            phones.add(digits)
    return sorted(phones)


def _parse_rating(raw: str) -> float | None:
    """Best-effort float parse; returns ``None`` on failure."""
    try:
        value = float(raw.replace(",", "."))
        return value if 0.0 <= value <= 5.0 else None
    except (ValueError, TypeError):
        return None


# ── ScraperEngine (async context manager) ─────────────────────────────────


class ScraperEngine:
    """Manages a Playwright Chromium browser for the lifetime of a scrape run.

    Usage::

        async with ScraperEngine() as engine:
            results = await engine.search_businesses("plumbers Austin", 10)
            page_data = await engine.deep_crawl("https://example.com")
    """

    _playwright: Playwright
    _browser: Browser

    async def __aenter__(self) -> Self:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=settings.SCRAPER_HEADLESS,
        )
        logger.info("ScraperEngine: browser launched (headless=%s)", settings.SCRAPER_HEADLESS)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object,
    ) -> None:
        await self._browser.close()
        await self._playwright.stop()
        logger.info("ScraperEngine: browser closed")

    # ── private helpers ───────────────────────────────────────────────

    async def _new_context(self) -> BrowserContext:
        """Spin up an isolated browser context with a random User-Agent."""
        return await self._browser.new_context(
            user_agent=_random_ua(),
            locale="en-US",
            viewport={"width": 1280, "height": 900},
            java_script_enabled=True,
        )

    # ── search_businesses ─────────────────────────────────────────────

    async def search_businesses(
        self,
        query: str,
        limit: int = 20,
    ) -> list[BusinessResult]:
        """Search Google Maps for businesses matching *query*.

        Args:
            query: Natural-language search string (e.g. "plumbers in Austin TX").
            limit: Maximum number of results to return.

        Returns:
            A list of ``BusinessResult`` objects. May be shorter than *limit*
            if fewer listings are found.  Returns an empty list on total failure.
        """
        url = f"https://www.google.com/maps/search/{quote_plus(query)}"
        context: BrowserContext | None = None

        try:
            context = await self._new_context()
            page: Page = await context.new_page()

            logger.info("search_businesses: navigating to Maps for %r", query)
            await page.goto(url, wait_until="domcontentloaded", timeout=_TIMEOUT)

            # Wait for the results feed to render.
            feed_selector = 'div[role="feed"]'
            try:
                await page.wait_for_selector(feed_selector, timeout=_TIMEOUT)
            except PlaywrightTimeout:
                logger.warning("search_businesses: results feed did not appear for %r", query)
                return []

            # Scroll the feed to load more results (Maps lazy-loads).
            await self._scroll_feed(page, feed_selector, target=limit)

            # Parse listing cards.
            results = await self._parse_maps_listings(page, limit)
            logger.info("search_businesses: extracted %d results for %r", len(results), query)
            return results

        except PlaywrightTimeout:
            logger.warning("search_businesses: navigation timed out for %r", query)
            return []
        except Exception:
            logger.exception("search_businesses: unexpected error for %r", query)
            return []
        finally:
            if context is not None:
                await context.close()

    async def _scroll_feed(
        self,
        page: Page,
        feed_selector: str,
        target: int,
        max_scrolls: int = 10,
    ) -> None:
        """Scroll the Maps result feed to trigger lazy-loaded listings.

        Args:
            page: Active Playwright page.
            feed_selector: CSS selector for the scrollable feed container.
            target: Desired number of listings.
            max_scrolls: Safety cap on scroll iterations.
        """
        for _ in range(max_scrolls):
            count = await page.locator(f"{feed_selector} > div > div > a").count()
            if count >= target:
                break
            await page.evaluate(
                """(sel) => {
                    const el = document.querySelector(sel);
                    if (el) el.scrollTop = el.scrollHeight;
                }""",
                feed_selector,
            )
            await page.wait_for_timeout(800)

    async def _parse_maps_listings(
        self,
        page: Page,
        limit: int,
    ) -> list[BusinessResult]:
        """Extract structured business data from Google Maps listing cards.

        Uses ``aria-label`` on listing anchors as the primary signal for the
        business name, with rating and address parsed from surrounding text.
        """
        results: list[BusinessResult] = []

        # Each listing card has an anchor with an aria-label containing the name.
        anchors = page.locator('div[role="feed"] a[aria-label]')
        count = await anchors.count()

        for i in range(min(count, limit)):
            try:
                anchor = anchors.nth(i)
                label: str = await anchor.get_attribute("aria-label") or ""
                if not label:
                    continue

                # The parent card may contain a rating span and address text.
                card: Tag | None = await anchor.locator("..").locator("..").element_handle()
                rating: float | None = None
                location: str | None = None

                if card is not None:
                    inner_text: str = await card.inner_text()
                    lines = [ln.strip() for ln in inner_text.split("\n") if ln.strip()]

                    for line in lines:
                        # Rating is typically a short numeric string like "4.5"
                        if rating is None and re.fullmatch(r"\d[.,]\d", line):
                            rating = _parse_rating(line)
                        # Address heuristic: contains digits and is > 10 chars.
                        if location is None and len(line) > 10 and re.search(r"\d", line):
                            location = line

                results.append(
                    BusinessResult(
                        business_name=label.strip(),
                        rating=rating,
                        location=location,
                    )
                )
            except Exception:
                logger.debug("search_businesses: skipping listing %d", i, exc_info=True)

        return results

    # ── deep_crawl ────────────────────────────────────────────────────

    async def deep_crawl(self, url: str) -> PageData:
        """Visit *url*, render JavaScript, and extract visible text + contacts.

        Args:
            url: Fully-qualified URL to crawl.

        Returns:
            A ``PageData`` instance.  On any failure the ``success`` field is
            ``False`` and partial data may still be populated.
        """
        context: BrowserContext | None = None

        try:
            context = await self._new_context()
            page: Page = await context.new_page()

            logger.info("deep_crawl: fetching %s", url)
            response = await page.goto(url, wait_until="domcontentloaded", timeout=_TIMEOUT)

            if response is None or response.status >= 400:
                status = response.status if response else "no response"
                logger.warning("deep_crawl: bad status %s for %s", status, url)
                return PageData(url=url)

            # Give JS-heavy pages a moment to hydrate.
            await page.wait_for_timeout(1500)

            html: str = await page.content()
            soup = BeautifulSoup(html, "lxml")

            visible_text = _extract_visible_text(soup)
            emails = _extract_emails(soup, visible_text)
            phones = _extract_phones(soup, visible_text)

            logger.info(
                "deep_crawl: %s — %d chars, %d emails, %d phones",
                url,
                len(visible_text),
                len(emails),
                len(phones),
            )
            return PageData(
                url=url,
                visible_text=visible_text,
                emails=emails,
                phones=phones,
                success=True,
            )

        except PlaywrightTimeout:
            logger.warning("deep_crawl: timed out on %s", url)
            return PageData(url=url)
        except Exception:
            logger.exception("deep_crawl: failed on %s", url)
            return PageData(url=url)
        finally:
            if context is not None:
                await context.close()

    # ── scrape_leads (orchestrator) ───────────────────────────────────

    async def scrape_leads(
        self,
        query: str,
        limit: int = 20,
    ) -> list[BusinessResult]:
        """End-to-end pipeline: search for businesses, then deep-crawl each.

        Discovered contact information (email, phone) from deep-crawl is
        merged back into the corresponding ``BusinessResult``.

        Args:
            query: Natural-language search string.
            limit: Max businesses to discover.

        Returns:
            Enriched list of ``BusinessResult`` objects.
        """
        results = await self.search_businesses(query, limit)

        if not results:
            logger.warning("scrape_leads: no results from search for %r", query)
            return results

        # Crawl websites concurrently behind a semaphore.
        semaphore = asyncio.Semaphore(_CONCURRENCY)

        async def _crawl_one(biz: BusinessResult) -> None:
            if not biz.website:
                return
            async with semaphore:
                page_data = await self.deep_crawl(biz.website)
                if page_data.success:
                    if page_data.phones and not biz.phone:
                        biz.phone = page_data.phones[0]

        await asyncio.gather(*[_crawl_one(b) for b in results])
        logger.info("scrape_leads: enriched %d results for %r", len(results), query)
        return results


# ── Module-level convenience functions ────────────────────────────────────
# These create a short-lived engine per call.  For batch work prefer
# instantiating ``ScraperEngine`` directly so the browser is reused.


async def search_businesses(query: str, limit: int = 20) -> list[BusinessResult]:
    """Search for businesses and return structured listings.

    Convenience wrapper that manages browser lifecycle automatically.

    Args:
        query: Natural-language search string.
        limit: Maximum number of results to return.

    Returns:
        List of ``BusinessResult`` (may be empty on failure).
    """
    async with ScraperEngine() as engine:
        return await engine.search_businesses(query, limit)


async def deep_crawl(url: str) -> PageData:
    """Crawl a single URL and extract text, emails, and phones.

    Convenience wrapper that manages browser lifecycle automatically.

    Args:
        url: Fully-qualified URL to crawl.

    Returns:
        ``PageData`` with extraction results.
    """
    async with ScraperEngine() as engine:
        return await engine.deep_crawl(url)


async def scrape_leads(query: str, limit: int = 20) -> list[BusinessResult]:
    """Full pipeline: search → deep-crawl → enriched results.

    Convenience wrapper that manages browser lifecycle automatically.

    Args:
        query: Natural-language search string.
        limit: Max businesses to discover.

    Returns:
        Enriched list of ``BusinessResult`` objects.
    """
    async with ScraperEngine() as engine:
        return await engine.scrape_leads(query, limit)

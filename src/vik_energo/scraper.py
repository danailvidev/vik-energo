from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any

import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

from .config import settings
from .models import OutageItem
from .sources import SOURCES

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Dynamic URL resolution
# ---------------------------------------------------------------------------

_TOKEN_RE = re.compile(r"\{(today|now)([+-]\d+)?(:[^}]+)?\}")


def _resolve_url(url: str, source: dict) -> str:
    """Replace date/time tokens in the URL with real values.

    Supported tokens:
      {today}            today's date with source's url_date_fmt (default %Y-%m-%d)
      {today-7}          7 days ago
      {today+1}          tomorrow
      {today:%d.%m.%Y}   today with an inline format override
      {now}              current UTC datetime (default fmt %Y-%m-%dT%H:%M:%S)
      {now-2:%H:%M}      2 hours ago with inline format (offset is in hours for 'now')
    """
    date_fmt: str = source.get("url_date_fmt", "%Y-%m-%d")
    datetime_fmt: str = source.get("url_datetime_fmt", "%Y-%m-%dT%H:%M:%S")

    def _replace(m: re.Match) -> str:
        token = m.group(1)          # "today" or "now"
        offset_str = m.group(2)     # e.g. "-7", "+1", or None
        fmt_override = m.group(3)   # e.g. ":%d.%m.%Y" or None
        offset = int(offset_str) if offset_str else 0
        fmt = fmt_override.lstrip(":") if fmt_override else (date_fmt if token == "today" else datetime_fmt)

        if token == "today":
            dt = datetime.utcnow().date() + timedelta(days=offset)
            return dt.strftime(fmt)
        else:  # "now" — offset in hours
            dt = datetime.utcnow() + timedelta(hours=offset)
            return dt.strftime(fmt)

    resolved = _TOKEN_RE.sub(_replace, url)
    if resolved != url:
        logger.debug("Resolved URL: %s → %s", url, resolved)
    return resolved


_OUTAGE_KEYWORDS = (
    # Water (Bulgarian)
    "без вода",
    "водоснабдяване",
    "водопровод",
    # Electricity (Bulgarian)
    "електрозахранване",
    "прекъснато",
    "ремонтни дейности",
    "спиране на тока",
    "аварийно",
    # Generic
    "аварии",
    "аварія",
    "відключення",
    "вимкнення",
    "outage",
    "interruption",
    "shutdown",
)


def _is_outage_text(text: str) -> bool:
    low = text.lower()
    return any(kw in low for kw in _OUTAGE_KEYWORDS)


def _parse_date(raw: str, fmt: str | None) -> datetime | None:
    if not raw or not fmt:
        return None
    try:
        return datetime.strptime(raw.strip(), fmt)
    except ValueError:
        return None


def _matches_regions(text: str, keywords: list[str]) -> list[str]:
    if not keywords:
        return ["(all regions)"]
    low = text.lower()
    return [kw for kw in keywords if kw.lower() in low]


def _dig(obj: Any, path: str) -> Any:
    """Navigate a nested dict/list using dot-notation, e.g. 'data.items'."""
    if not path:
        return obj
    for key in path.split("."):
        if isinstance(obj, dict):
            obj = obj.get(key)
        elif isinstance(obj, list):
            try:
                obj = obj[int(key)]
            except (ValueError, IndexError):
                return None
        else:
            return None
        if obj is None:
            return None
    return obj


# ---------------------------------------------------------------------------
# HTML parser (shared between httpx and playwright engines)
# ---------------------------------------------------------------------------

def _parse_html_items(html: str, source: dict, url: str) -> list[OutageItem]:
    soup = BeautifulSoup(html, "lxml")
    items = soup.select(source["item_sel"])
    if not items:
        logger.debug("No items matched selector '%s' on %s", source["item_sel"], url)
        return []

    region_keywords = settings.region_keywords_list
    results: list[OutageItem] = []

    for item in items:
        title_tag = item.select_one(source["title_sel"])
        body_tag = item.select_one(source["body_sel"])
        date_tag = item.select_one(source.get("date_sel", "")) if source.get("date_sel") else None

        title = title_tag.get_text(strip=True) if title_tag else ""
        body = body_tag.get_text(separator=" ", strip=True) if body_tag else ""
        combined = f"{title} {body}"

        if not _is_outage_text(combined):
            continue

        matched = _matches_regions(combined, region_keywords)
        if not matched:
            continue

        results.append(OutageItem(
            source_url=url,
            title=title,
            body=body,
            published_at=_parse_date(
                date_tag.get_text(strip=True) if date_tag else "",
                source.get("date_fmt"),
            ),
            matched_keywords=matched,
        ))

    logger.info("Found %d outage item(s) on %s", len(results), url)
    return results


# ---------------------------------------------------------------------------
# JSON parser
# ---------------------------------------------------------------------------

def _parse_json_items(data: Any, source: dict, url: str) -> list[OutageItem]:
    """
    source keys used here:
      items_path  — dot-notation path to the list of items (e.g. "data.outages")
                    leave empty / omit if the root itself is the list
      title_key   — dot-notation key for the title field  (e.g. "title")
      body_key    — dot-notation key for the body field   (e.g. "description")
      date_key    — dot-notation key for the date string  (optional)
      date_fmt    — strptime format string                (optional)
    """
    items = _dig(data, source.get("items_path", ""))
    if not isinstance(items, list):
        logger.warning("Expected a list at path '%s' on %s, got %s",
                       source.get("items_path", "<root>"), url, type(items).__name__)
        return []

    region_keywords = settings.region_keywords_list
    results: list[OutageItem] = []

    for item in items:
        title = str(_dig(item, source.get("title_key", "")) or "")
        body = str(_dig(item, source.get("body_key", "")) or "")
        combined = f"{title} {body}"

        if not _is_outage_text(combined):
            continue

        matched = _matches_regions(combined, region_keywords)
        if not matched:
            continue

        raw_date = str(_dig(item, source.get("date_key", "")) or "")
        results.append(OutageItem(
            source_url=url,
            title=title,
            body=body,
            published_at=_parse_date(raw_date, source.get("date_fmt")),
            matched_keywords=matched,
        ))

    logger.info("Found %d outage item(s) on %s", len(results), url)
    return results


# ---------------------------------------------------------------------------
# Fetch functions per engine
# ---------------------------------------------------------------------------

async def _fetch_httpx(client: httpx.AsyncClient, source: dict) -> list[OutageItem]:
    url: str = _resolve_url(source["url"], source)
    encoding: str | None = source.get("encoding")

    try:
        response = await client.get(url)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("Failed to fetch %s: %s", url, exc)
        return []

    raw_html = response.content.decode(encoding or response.encoding or "utf-8", errors="replace")
    return _parse_html_items(raw_html, source, url)


async def _fetch_json(client: httpx.AsyncClient, source: dict) -> list[OutageItem]:
    url: str = _resolve_url(source["url"], source)
    headers = {**client.headers, **source.get("headers", {})}

    try:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPError as exc:
        logger.warning("Failed to fetch %s: %s", url, exc)
        return []
    except Exception as exc:
        logger.warning("Failed to parse JSON from %s: %s", url, exc)
        return []

    return _parse_json_items(data, source, url)


async def _fetch_playwright(source: dict) -> list[OutageItem]:
    url: str = _resolve_url(source["url"], source)
    click_sel: str | None = source.get("click_sel") or None
    wait_sel: str = source.get("wait_sel") or source["item_sel"]
    timeout_ms = settings.request_timeout_seconds * 1000

    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            page = await browser.new_page(
                user_agent=settings.user_agent,
                locale="bg-BG",
            )
            await page.goto(url, timeout=timeout_ms, wait_until="domcontentloaded")

            if click_sel:
                logger.debug("Clicking '%s' on %s", click_sel, url)
                await page.click(click_sel, timeout=timeout_ms)

            await page.wait_for_selector(wait_sel, timeout=timeout_ms)
            html = await page.content()
            await browser.close()
    except Exception as exc:
        logger.warning("Playwright failed for %s: %s", url, exc)
        return []

    return _parse_html_items(html, source, url)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def scrape_all() -> list[OutageItem]:
    if not SOURCES:
        logger.warning("No sources configured. Add entries to sources.py")
        return []

    headers = {"User-Agent": settings.user_agent}
    timeout = httpx.Timeout(settings.request_timeout_seconds)

    all_items: list[OutageItem] = []

    async with httpx.AsyncClient(headers=headers, timeout=timeout, follow_redirects=True) as client:
        for source in SOURCES:
            engine = source.get("engine", "httpx")
            if engine == "json":
                items = await _fetch_json(client, source)
            elif engine == "playwright":
                items = await _fetch_playwright(source)
            else:
                items = await _fetch_httpx(client, source)
            all_items.extend(items)

    return all_items

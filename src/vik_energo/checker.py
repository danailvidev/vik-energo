"""Core check cycle: scrape → deduplicate → notify."""

from __future__ import annotations

import logging

from . import notifier, storage
from .scraper import scrape_all

logger = logging.getLogger(__name__)


async def run_check() -> int:
    """Fetch all sources, filter new outages, send notifications.

    Returns the number of new outages found.
    """
    logger.info("Starting outage check…")
    items = await scrape_all()

    new_count = 0
    for item in items:
        if storage.is_seen(item):
            logger.debug("Already seen: %s", item.fingerprint[:12])
            continue

        logger.info("New outage detected: %s", item.title[:80])
        await notifier.notify(item)
        storage.mark_seen(item)
        new_count += 1

    logger.info("Check complete. New outages: %d / Total found: %d", new_count, len(items))
    return new_count

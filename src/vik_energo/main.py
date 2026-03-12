"""Entry point: configure logging, start APScheduler, run initial check."""

from __future__ import annotations

import asyncio
import logging
import signal
import sys

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from .checker import run_check
from .config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


async def _scheduled_check() -> None:
    try:
        await run_check()
    except Exception:
        logger.exception("Unhandled error in scheduled check")


async def _async_main() -> None:
    logger.info(
        "ViK Energo Pro started. Check interval: %d min(s).",
        settings.check_interval_minutes,
    )

    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _scheduled_check,
        trigger=IntervalTrigger(minutes=settings.check_interval_minutes),
        id="outage_check",
        name="Outage check",
        replace_existing=True,
    )
    scheduler.start()

    # Run immediately on startup so we don't wait for the first interval.
    await _scheduled_check()

    stop_event = asyncio.Event()

    def _handle_signal(*_):
        logger.info("Shutdown signal received.")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, _handle_signal)

    await stop_event.wait()
    scheduler.shutdown(wait=False)
    logger.info("ViK Energo Pro stopped.")


def run() -> None:
    asyncio.run(_async_main())


if __name__ == "__main__":
    run()

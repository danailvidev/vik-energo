from __future__ import annotations

import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib
from telegram import Bot
from telegram.constants import ParseMode

from .config import settings
from .models import OutageItem

logger = logging.getLogger(__name__)


async def send_telegram(item: OutageItem) -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        logger.debug("Telegram not configured, skipping.")
        return

    bot = Bot(token=settings.telegram_bot_token)
    text = item.format_notification()
    try:
        async with bot:
            await bot.send_message(
                chat_id=settings.telegram_chat_id,
                text=text,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        logger.info("Telegram notification sent for: %s", item.title[:60])
    except Exception as exc:
        logger.error("Telegram send failed: %s", exc)


async def send_email(item: OutageItem) -> None:
    if not settings.email_enabled:
        return
    recipients = settings.email_to_list
    if not all([settings.smtp_user, settings.smtp_password, recipients]):
        logger.debug("Email not fully configured, skipping.")
        return

    subject = f"[ViK Energo] {item.title[:80]}"
    body_html = item.format_notification().replace("\n", "<br>")

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = settings.email_from or settings.smtp_user
    msg["To"] = ", ".join(recipients)
    msg.attach(MIMEText(body_html, "html", "utf-8"))

    try:
        await aiosmtplib.send(
            msg,
            hostname=settings.smtp_host,
            port=settings.smtp_port,
            username=settings.smtp_user,
            password=settings.smtp_password,
            start_tls=True,
            recipients=recipients,
        )
        logger.info("Email notification sent to %d recipient(s) for: %s", len(recipients), item.title[:60])
    except Exception as exc:
        logger.error("Email send failed: %s", exc)


async def notify(item: OutageItem) -> None:
    await send_telegram(item)
    await send_email(item)

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class OutageItem:
    """A single outage entry extracted from a source page."""

    source_url: str
    title: str
    body: str
    published_at: datetime | None = None
    matched_keywords: list[str] = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        """Stable hash used for deduplication."""
        import hashlib

        raw = f"{self.source_url}|{self.title}|{self.body[:200]}"
        return hashlib.sha256(raw.encode()).hexdigest()

    def format_notification(self) -> str:
        lines = ["⚠️ Нови съобщения за аварии"]
        lines.append(f"📌 <b>{self.title}</b>")
        if self.body:
            lines.append(self.body[:800])
        if self.published_at:
            lines.append(f"🕐 {self.published_at.strftime('%d.%m.%Y %H:%M')}")
        lines.append(f"🔗 {self.source_url}")
        if self.matched_keywords:
            lines.append(f"🏷 {', '.join(self.matched_keywords)}")
        return "\n".join(lines)

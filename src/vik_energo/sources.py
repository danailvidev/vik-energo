"""
Source definitions.

── Common options ────────────────────────────────────────────────────────────
  url         URL to fetch
  engine      "httpx" (default) | "playwright" | "json"

── HTML engines (httpx / playwright) ────────────────────────────────────────
  item_sel    CSS selector matching individual news/announcement blocks
  title_sel   CSS selector for the title *within* an item block (relative)
  body_sel    CSS selector for the body text *within* an item block (relative)
  date_sel    CSS selector for a date string (relative, optional)
  date_fmt    strptime format string (optional)
  encoding    forced encoding override (optional, httpx only)

── Playwright-specific ───────────────────────────────────────────────────────
  click_sel   CSS selector of a button/tab to click before scraping (optional)
  wait_sel    CSS selector to wait for after click (defaults to item_sel)

── JSON engine ───────────────────────────────────────────────────────────────
  items_path  dot-notation path to the list of items, e.g. "data.outages"
              omit (or leave empty) if the JSON root itself is the list
  title_key   dot-notation key for the title field,       e.g. "title"
  body_key    dot-notation key for the description field, e.g. "description"
  date_key    dot-notation key for the date string        (optional)
  date_fmt    strptime format string                      (optional)
  headers     extra request headers dict                  (optional)

── Dynamic URL tokens (all engines) ─────────────────────────────────────────
  Use in the url value directly. Resolved at fetch time.

  {today}              today's date           → 2026-03-12  (default %Y-%m-%d)
  {today-7}            7 days ago             → 2026-03-05
  {today+1}            tomorrow               → 2026-03-13
  {today:%d.%m.%Y}     today, custom format   → 12.03.2026
  {now}                current UTC datetime   → 2026-03-12T10:00:00
  {now-24:%Y-%m-%d}    24 hours ago, date only

  url_date_fmt         default format for {today} tokens   (default: %Y-%m-%d)
  url_datetime_fmt     default format for {now} tokens     (default: %Y-%m-%dT%H:%M:%S)

Add your own sources here. The scraper will iterate all of them.
"""

from __future__ import annotations

SOURCES: list[dict] = [
    # --- ViK Varna — water/utility announcements (requires JS click) ---
    {
        "url": "https://vikvarna.com/bg/messages/breakdown.html",
        "engine": "playwright",
        "click_sel": "",        # CSS selector of the button/tab to click, e.g. "button.tab-avarii"
        "wait_sel": ".list-item",
        "item_sel": ".list-item",
        "title_sel": "h2",
        "body_sel": ".list-item-text",
        "date_sel": ".list-item-date",
        "date_fmt": "%d.%m.%Y",
    },

    # --- ERP Sever — electricity interruptions (next 48 hours) ---
    # Response: JSON array → [0].total_location_result_rows_for_next_48_hours
    {
        "url": (
            "https://www.erpsever.bg/bg/profil/xhr/"
            "?method=get_interruptions"
            "&region_id=1"
            "&type=for_next_48_hours"
            "&offset=0"
            "&archive_from_date={today-30:%d-%m-%Y}"
            "&archive_to_date={today:%d-%m-%Y}"
        ),
        "engine": "json",
        "items_path": "0.total_location_result_rows_for_next_48_hours",
        "title_key": "main",       # outage description
        "body_key": "main_ok",     # affected streets / locations ← matched against REGION_KEYWORDS
        "date_key": "from",
        "date_fmt": "%d.%m.%Y",
        "headers": {"X-Requested-With": "XMLHttpRequest"},
    },

    # --- Example: JSON API source with dynamic date range ---
    # {
    #     "url": "https://api.example.com/v1/outages?from_date={today-7}&to_date={today}",
    #     "engine": "json",
    #     "url_date_fmt": "%Y-%m-%d",   # format used for {today} tokens (default)
    #     "items_path": "data.items",   # path to the list; omit if root is the list
    #     "title_key": "title",
    #     "body_key": "description",
    #     "date_key": "published_at",
    #     "date_fmt": "%Y-%m-%dT%H:%M:%S",
    #     "headers": {"Authorization": "Bearer YOUR_TOKEN"},
    # },
]

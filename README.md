# ViK Energo Pro

Periodic outage monitor — fetches utility company web pages and sends
Telegram + Email notifications when new water or electricity outage
announcements matching your region are found.

## Tech stack

| Layer | Library |
|---|---|
| HTTP client | `httpx` (async) |
| HTML parsing | `BeautifulSoup4` + `lxml` |
| Scheduler | `APScheduler` |
| Telegram | `python-telegram-bot` |
| Email | `aiosmtplib` |
| Storage | `SQLAlchemy` + SQLite |
| Config | `pydantic-settings` + `.env` |
| Package mgr | `uv` |
| Deployment | Docker / docker-compose |

---

## Quick start (Docker — recommended)

```bash
# 1. Copy and fill in config
cp .env.example .env
nano .env          # set your Telegram token, keywords, etc.

# 2. Add your sources
nano src/vik_energo/sources.py   # uncomment / add SOURCES entries

# 3. Build and run
docker compose up -d

# 4. Watch logs
docker compose logs -f
```

---

## Quick start (local, without Docker)

```bash
# Requires uv — https://docs.astral.sh/uv/
cp .env.example .env
nano .env

uv sync
uv run vik-energo
```

---

## Adding sources

Open `src/vik_energo/sources.py` and add entries to the `SOURCES` list.
Each entry is a plain dict — no code changes needed elsewhere:

```python
SOURCES = [
    {
        "url": "https://example-utility.ua/outages/",
        # CSS selector that matches each individual news block
        "item_sel": "article.news-item",
        # Selectors *relative to* each item block:
        "title_sel": "h2",
        "body_sel": "p.description",
        "date_sel": "time",          # optional
        "date_fmt": "%d.%m.%Y",      # optional, Python strptime format
        "encoding": "windows-1251",  # optional encoding override
    },
]
```

**How to find the right selectors:**

1. Open the target page in Chrome/Firefox.
2. Right-click a news item → *Inspect*.
3. Identify the repeating container tag + class (`article.news-item`, `.post`, etc.).
4. Repeat for the title, body, and date elements inside each container.

---

## Region keywords

Set `REGION_KEYWORDS` in `.env` as a comma-separated list of strings
(street names, district names, city names — in Ukrainian or any language
that appears on the page):

```
REGION_KEYWORDS=Шевченківський,вул. Хрещатик,Оболонь,Podil
```

Leave it **empty** to receive all outage announcements regardless of location.

---

## Telegram setup

1. Message [@BotFather](https://t.me/BotFather) → `/newbot` → copy the token into `TELEGRAM_BOT_TOKEN`.
2. Message [@userinfobot](https://t.me/userinfobot) → copy the number into `TELEGRAM_CHAT_ID`.
3. Start a conversation with your new bot (send `/start`) so it can message you.

---

## Email setup (Gmail)

1. Enable 2-FA on your Google account.
2. Create an [App Password](https://myaccount.google.com/apppasswords).
3. Set `EMAIL_ENABLED=true` and fill in `SMTP_*` / `EMAIL_*` fields.

---

## Project structure

```
ViK-Energo-Pro/
├── src/vik_energo/
│   ├── config.py      # Pydantic settings (reads .env)
│   ├── models.py      # OutageItem dataclass
│   ├── sources.py     # ← Add your URLs + selectors here
│   ├── scraper.py     # httpx + BeautifulSoup4 fetcher/parser
│   ├── checker.py     # Orchestrates scrape → dedup → notify
│   ├── notifier.py    # Telegram + Email senders
│   ├── storage.py     # SQLAlchemy / SQLite
│   └── main.py        # Entry point + APScheduler
├── data/              # SQLite DB (created at runtime)
├── .env.example
├── docker-compose.yml
├── Dockerfile
└── pyproject.toml
```

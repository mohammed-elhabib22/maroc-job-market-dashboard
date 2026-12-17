"""Centralized configuration for the Moroccan Job Market Dashboard."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
POWERBI_EXPORT_DIR = DATA_DIR / "exports" / "powerbi"
DB_DIR = DATA_DIR / "db"

for _dir in (RAW_DIR, PROCESSED_DIR, POWERBI_EXPORT_DIR, DB_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# Database configuration: defaults to SQLite for zero-config local execution,
# supports MySQL when DB_BACKEND=mysql (e.g. via Docker Compose).
DB_BACKEND = os.getenv("DB_BACKEND", "sqlite").lower()
SQLITE_PATH = Path(os.getenv("SQLITE_PATH", str(DB_DIR / "maroc_jobs.db")))

MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "maroc_jobs"),
    "password": os.getenv("MYSQL_PASSWORD", "maroc_jobs_pass"),
    "database": os.getenv("MYSQL_DATABASE", "maroc_jobs_dw"),
}

# Scraping configuration
SCRAPE_TIMEOUT_SECONDS = int(os.getenv("SCRAPE_TIMEOUT_SECONDS", "8"))
SCRAPE_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Flask configuration
FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.getenv("FLASK_PORT", "5050"))
FLASK_DEBUG = os.getenv("FLASK_DEBUG", "false").lower() == "true"

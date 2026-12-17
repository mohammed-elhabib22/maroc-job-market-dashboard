"""Power BI star-schema CSV exporter."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from src.config import POWERBI_EXPORT_DIR, SQLITE_PATH

EXPORT_TABLES = [
    "dim_city",
    "dim_company",
    "dim_sector",
    "dim_contract",
    "dim_skill",
    "fact_job_offers",
    "bridge_offer_skills",
    "vw_job_offers_enriched",
]


def export_powerbi_csvs(
    db_path: Path | None = None,
    export_dir: Path | None = None,
) -> list[Path]:
    """Export all star-schema tables and enriched views to UTF-8-SIG CSVs for Power BI."""
    source_db = db_path or SQLITE_PATH
    out_dir = export_dir or POWERBI_EXPORT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    conn = sqlite3.connect(str(source_db))
    conn.row_factory = sqlite3.Row
    try:
        for table in EXPORT_TABLES:
            rows = conn.execute(f"SELECT * FROM {table}").fetchall()
            out_file = out_dir / f"{table}.csv"
            with out_file.open("w", encoding="utf-8-sig", newline="") as fh:
                if rows:
                    writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
                    writer.writeheader()
                    for row in rows:
                        writer.writerow(dict(row))
            written.append(out_file)
    finally:
        conn.close()

    return written

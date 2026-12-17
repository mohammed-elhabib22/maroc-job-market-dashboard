"""End-to-end ETL pipeline orchestrator."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import POWERBI_EXPORT_DIR, PROCESSED_DIR, RAW_DIR, SQLITE_PATH
from src.pipeline.cleaner import clean_offers
from src.pipeline.collectors import collect_raw_offers
from src.pipeline.exporter import export_powerbi_csvs
from src.pipeline.loader import load_into_warehouse


def run_etl_pipeline(
    live: bool = False,
    dataset_size: int = 360,
    seed: int = 2026,
    db_path: Path | None = None,
    export_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute the full Collect -> Clean -> Load -> Export pipeline."""
    started_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    raw_offers, raw_path = collect_raw_offers(
        live=live,
        dataset_size=dataset_size,
        seed=seed,
        output_path=RAW_DIR / "raw_job_offers.json",
    )

    cleaned_offers, report, clean_path = clean_offers(
        raw_offers,
        output_path=PROCESSED_DIR / "clean_job_offers.json",
    )

    finished_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    target_db = db_path or SQLITE_PATH
    load_stats = load_into_warehouse(
        cleaned_offers,
        report=report,
        started_at=started_at,
        finished_at=finished_at,
        mode="live+dataset" if live else "dataset",
        db_path=target_db,
        replace_existing=True,
    )

    exported_files = export_powerbi_csvs(
        db_path=target_db,
        export_dir=export_dir or POWERBI_EXPORT_DIR,
    )

    return {
        "status": "SUCCESS",
        "started_at": started_at,
        "finished_at": finished_at,
        "mode": "live+dataset" if live else "dataset",
        "raw_snapshot": str(raw_path),
        "clean_snapshot": str(clean_path),
        "database_path": str(target_db),
        "exported_csvs": [str(p) for p in exported_files],
        "report": asdict(report),
        "load_stats": load_stats,
    }

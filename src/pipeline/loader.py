"""Star-schema warehouse loader for SQLite (default) and MySQL."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.config import SQLITE_PATH
from src.pipeline.cleaner import CleaningReport, CleanJobOffer

SCHEMA_SQLITE_PATH = Path(__file__).resolve().parent.parent / "db" / "schema_sqlite.sql"


def init_sqlite_db(db_path: Path | None = None) -> sqlite3.Connection:
    """Initialize SQLite database and apply the star schema DDL."""
    target = db_path or SQLITE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    ddl = SCHEMA_SQLITE_PATH.read_text(encoding="utf-8")
    conn.executescript(ddl)
    return conn


def _get_or_create_city(conn: sqlite3.Connection, offer: CleanJobOffer) -> int:
    conn.execute(
        """
        INSERT OR IGNORE INTO dim_city (city_name, region_name, latitude, longitude)
        VALUES (?, ?, ?, ?)
        """,
        (offer.city, offer.region, offer.latitude, offer.longitude),
    )
    row = conn.execute(
        "SELECT city_id FROM dim_city WHERE city_name = ?", (offer.city,)
    ).fetchone()
    return int(row["city_id"])


def _get_or_create_simple(
    conn: sqlite3.Connection, table: str, id_col: str, name_col: str, value: str
) -> int:
    conn.execute(f"INSERT OR IGNORE INTO {table} ({name_col}) VALUES (?)", (value,))
    row = conn.execute(
        f"SELECT {id_col} FROM {table} WHERE {name_col} = ?", (value,)
    ).fetchone()
    return int(row[id_col])


def _get_or_create_skill(conn: sqlite3.Connection, name: str, category: str) -> int:
    conn.execute(
        "INSERT OR IGNORE INTO dim_skill (skill_name, skill_category) VALUES (?, ?)",
        (name, category),
    )
    row = conn.execute(
        "SELECT skill_id FROM dim_skill WHERE skill_name = ?", (name,)
    ).fetchone()
    return int(row["skill_id"])


def load_into_warehouse(
    offers: list[CleanJobOffer],
    report: CleaningReport,
    started_at: str,
    finished_at: str,
    mode: str = "dataset",
    db_path: Path | None = None,
    replace_existing: bool = True,
) -> dict[str, int]:
    """Load cleaned job offers into the SQLite star schema and record ETL audit log."""
    conn = init_sqlite_db(db_path)
    try:
        with conn:
            if replace_existing:
                conn.execute("DELETE FROM bridge_offer_skills")
                conn.execute("DELETE FROM fact_job_offers")

            loaded = 0
            skill_links = 0
            for offer in offers:
                city_id = _get_or_create_city(conn, offer)
                company_id = _get_or_create_simple(
                    conn, "dim_company", "company_id", "company_name", offer.company
                )
                sector_id = _get_or_create_simple(
                    conn, "dim_sector", "sector_id", "sector_name", offer.sector
                )
                contract_id = _get_or_create_simple(
                    conn, "dim_contract", "contract_id", "contract_type", offer.contract_type
                )

                cur = conn.execute(
                    """
                    INSERT OR REPLACE INTO fact_job_offers (
                        offer_hash, external_id, source, title,
                        company_id, city_id, sector_id, contract_id,
                        experience_level, work_mode, education_level,
                        salary_min_mad, salary_max_mad, salary_avg_mad,
                        posted_date, posted_month, description, url
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        offer.offer_hash,
                        offer.external_id,
                        offer.source,
                        offer.title,
                        company_id,
                        city_id,
                        sector_id,
                        contract_id,
                        offer.experience_level,
                        offer.work_mode,
                        offer.education_level,
                        offer.salary_min_mad,
                        offer.salary_max_mad,
                        offer.salary_avg_mad,
                        offer.posted_date,
                        offer.posted_month,
                        offer.description,
                        offer.url,
                    ),
                )
                offer_id = cur.lastrowid
                loaded += 1

                for skill in offer.skills:
                    skill_id = _get_or_create_skill(conn, skill["name"], skill["category"])
                    conn.execute(
                        "INSERT OR IGNORE INTO bridge_offer_skills (offer_id, skill_id) VALUES (?, ?)",
                        (offer_id, skill_id),
                    )
                    skill_links += 1

            conn.execute(
                """
                INSERT INTO etl_pipeline_runs (
                    started_at, finished_at, mode,
                    raw_count, clean_count, duplicates_removed,
                    salaries_parsed, cities_normalized, total_skill_links, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    started_at,
                    finished_at,
                    mode,
                    report.raw_count,
                    report.clean_count,
                    report.duplicates_removed,
                    report.salaries_parsed,
                    report.cities_normalized,
                    skill_links,
                    "SUCCESS",
                ),
            )

        return {"loaded_offers": loaded, "skill_links": skill_links}
    finally:
        conn.close()

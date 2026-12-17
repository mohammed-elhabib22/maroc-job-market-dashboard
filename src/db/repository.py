"""Analytical SQL repository for the Moroccan Job Market Dashboard."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from src.config import SQLITE_PATH


class JobMarketRepository:
    """Executes analytical SQL queries against the star-schema warehouse."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or SQLITE_PATH

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _build_where(filters: dict[str, str | None]) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        mapping = {
            "city": "city_name = ?",
            "region": "region_name = ?",
            "sector": "sector_name = ?",
            "contract": "contract_type = ?",
            "experience": "experience_level = ?",
            "work_mode": "work_mode = ?",
            "source": "source = ?",
        }
        for key, clause in mapping.items():
            val = (filters.get(key) or "").strip()
            if val and val.lower() != "all":
                clauses.append(clause)
                params.append(val)

        search = (filters.get("search") or "").strip()
        if search:
            like = f"%{search}%"
            clauses.append("(title LIKE ? OR company_name LIKE ? OR description LIKE ?)")
            params.extend([like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return where_sql, params

    def get_filter_options(self) -> dict[str, list[str]]:
        conn = self._connect()
        try:
            def _col(sql: str) -> list[str]:
                return [r[0] for r in conn.execute(sql).fetchall()]

            return {
                "cities": _col("SELECT city_name FROM dim_city ORDER BY city_name"),
                "regions": _col("SELECT DISTINCT region_name FROM dim_city ORDER BY region_name"),
                "sectors": _col("SELECT sector_name FROM dim_sector ORDER BY sector_name"),
                "contracts": _col("SELECT contract_type FROM dim_contract ORDER BY contract_type"),
                "experiences": _col(
                    "SELECT DISTINCT experience_level FROM fact_job_offers ORDER BY experience_level"
                ),
                "work_modes": _col(
                    "SELECT DISTINCT work_mode FROM fact_job_offers ORDER BY work_mode"
                ),
                "sources": _col("SELECT DISTINCT source FROM fact_job_offers ORDER BY source"),
            }
        finally:
            conn.close()

    def get_dashboard_summary(self, filters: dict[str, str | None]) -> dict[str, Any]:
        where_sql, params = self._build_where(filters)
        conn = self._connect()
        try:
            kpi_row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS total_offers,
                    COUNT(DISTINCT company_name) AS active_companies,
                    COUNT(DISTINCT city_name) AS active_cities,
                    ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad,
                    MIN(salary_min_mad) AS min_salary_mad,
                    MAX(salary_max_mad) AS max_salary_mad,
                    ROUND(
                        100.0 * SUM(CASE WHEN work_mode IN ('Hybride', 'Télétravail') THEN 1 ELSE 0 END)
                        / NULLIF(COUNT(*), 0),
                        1
                    ) AS flexible_pct,
                    ROUND(
                        100.0 * SUM(CASE WHEN contract_type = 'CDI' THEN 1 ELSE 0 END)
                        / NULLIF(COUNT(*), 0),
                        1
                    ) AS cdi_pct
                FROM vw_job_offers_enriched
                {where_sql}
                """,
                params,
            ).fetchone()

            by_city = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        city_name AS city,
                        region_name AS region,
                        latitude,
                        longitude,
                        COUNT(*) AS count,
                        ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY city_name, region_name, latitude, longitude
                    ORDER BY count DESC
                    """,
                    params,
                ).fetchall()
            ]

            by_sector = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        sector_name AS sector,
                        COUNT(*) AS count,
                        ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY sector_name
                    ORDER BY count DESC
                    """,
                    params,
                ).fetchall()
            ]

            by_contract = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        contract_type AS contract,
                        COUNT(*) AS count,
                        ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY contract_type
                    ORDER BY count DESC
                    """,
                    params,
                ).fetchall()
            ]

            by_work_mode = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        work_mode AS mode,
                        COUNT(*) AS count
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY work_mode
                    ORDER BY count DESC
                    """,
                    params,
                ).fetchall()
            ]

            by_month = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        posted_month AS month,
                        COUNT(*) AS count,
                        ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY posted_month
                    ORDER BY posted_month ASC
                    """,
                    params,
                ).fetchall()
            ]

            by_experience = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        experience_level AS experience,
                        COUNT(*) AS count,
                        ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY experience_level
                    ORDER BY avg_salary_mad ASC
                    """,
                    params,
                ).fetchall()
            ]

            top_skills = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        sk.skill_name AS skill,
                        sk.skill_category AS category,
                        COUNT(*) AS count,
                        ROUND(AVG(v.salary_avg_mad), 0) AS avg_salary_mad
                    FROM bridge_offer_skills b
                    JOIN dim_skill sk ON b.skill_id = sk.skill_id
                    JOIN vw_job_offers_enriched v ON b.offer_id = v.offer_id
                    {where_sql}
                    GROUP BY sk.skill_name, sk.skill_category
                    ORDER BY count DESC
                    LIMIT 15
                    """,
                    params,
                ).fetchall()
            ]

            top_companies = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT
                        company_name AS company,
                        COUNT(*) AS count,
                        ROUND(AVG(salary_avg_mad), 0) AS avg_salary_mad
                    FROM vw_job_offers_enriched
                    {where_sql}
                    GROUP BY company_name
                    ORDER BY count DESC
                    LIMIT 10
                    """,
                    params,
                ).fetchall()
            ]

            kpis = dict(kpi_row) if kpi_row else {}
            kpis["top_skill"] = top_skills[0]["skill"] if top_skills else "—"
            kpis["top_city"] = by_city[0]["city"] if by_city else "—"

            return {
                "kpis": kpis,
                "by_city": by_city,
                "by_sector": by_sector,
                "by_contract": by_contract,
                "by_work_mode": by_work_mode,
                "by_month": by_month,
                "by_experience": by_experience,
                "top_skills": top_skills,
                "top_companies": top_companies,
            }
        finally:
            conn.close()

    def get_offers(
        self,
        filters: dict[str, str | None],
        page: int = 1,
        per_page: int = 15,
    ) -> dict[str, Any]:
        where_sql, params = self._build_where(filters)
        offset = max(0, (page - 1) * per_page)
        conn = self._connect()
        try:
            total = conn.execute(
                f"SELECT COUNT(*) FROM vw_job_offers_enriched {where_sql}", params
            ).fetchone()[0]

            rows = conn.execute(
                f"""
                SELECT *
                FROM vw_job_offers_enriched
                {where_sql}
                ORDER BY posted_date DESC, offer_id DESC
                LIMIT ? OFFSET ?
                """,
                [*params, per_page, offset],
            ).fetchall()

            offers: list[dict[str, Any]] = []
            for r in rows:
                item = dict(r)
                skills = [
                    s["skill_name"]
                    for s in conn.execute(
                        """
                        SELECT sk.skill_name
                        FROM bridge_offer_skills b
                        JOIN dim_skill sk ON b.skill_id = sk.skill_id
                        WHERE b.offer_id = ?
                        ORDER BY sk.skill_name
                        """,
                        (item["offer_id"],),
                    ).fetchall()
                ]
                item["skills"] = skills
                offers.append(item)

            return {
                "total": total,
                "page": page,
                "per_page": per_page,
                "pages": max(1, (total + per_page - 1) // per_page),
                "items": offers,
            }
        finally:
            conn.close()

    def get_pipeline_runs(self, limit: int = 10) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM etl_pipeline_runs ORDER BY run_id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

"""Flask routes: dashboard UI, analytical REST API, pipeline trigger, and CSV exports."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, render_template, request, send_from_directory

from src.config import POWERBI_EXPORT_DIR
from src.db.repository import JobMarketRepository
from src.pipeline.exporter import EXPORT_TABLES
from src.pipeline.orchestrator import run_etl_pipeline

web_bp = Blueprint("web", __name__)


def _repo() -> JobMarketRepository:
    return JobMarketRepository(db_path=Path(current_app.config["DB_PATH"]))


def _extract_filters() -> dict[str, str | None]:
    return {
        "city": request.args.get("city"),
        "region": request.args.get("region"),
        "sector": request.args.get("sector"),
        "contract": request.args.get("contract"),
        "experience": request.args.get("experience"),
        "work_mode": request.args.get("work_mode"),
        "source": request.args.get("source"),
        "search": request.args.get("search"),
    }


@web_bp.route("/")
def index() -> str:
    return render_template("index.html")


@web_bp.route("/api/health")
def api_health():
    return jsonify({"status": "ok", "service": "maroc-job-market-dashboard"})


@web_bp.route("/api/filters")
def api_filters():
    return jsonify(_repo().get_filter_options())


@web_bp.route("/api/summary")
def api_summary():
    return jsonify(_repo().get_dashboard_summary(_extract_filters()))


@web_bp.route("/api/offers")
def api_offers():
    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(5, request.args.get("per_page", default=15, type=int)))
    return jsonify(_repo().get_offers(_extract_filters(), page=page, per_page=per_page))


@web_bp.route("/api/pipeline/runs")
def api_pipeline_runs():
    return jsonify({"runs": _repo().get_pipeline_runs(limit=15), "powerbi_tables": EXPORT_TABLES})


@web_bp.route("/api/pipeline/run", methods=["POST"])
def api_pipeline_run():
    payload = request.get_json(silent=True) or {}
    live = bool(payload.get("live", False))
    count = int(payload.get("count", 360))
    seed = int(payload.get("seed", 2026))
    result = run_etl_pipeline(
        live=live,
        dataset_size=max(50, min(1000, count)),
        seed=seed,
        db_path=Path(current_app.config["DB_PATH"]),
    )
    return jsonify(result)


@web_bp.route("/api/export/csv")
def api_export_filtered_csv():
    data = _repo().get_offers(_extract_filters(), page=1, per_page=5000)["items"]
    buf = io.StringIO()
    fieldnames = [
        "offer_id",
        "title",
        "company_name",
        "city_name",
        "region_name",
        "sector_name",
        "contract_type",
        "experience_level",
        "work_mode",
        "salary_min_mad",
        "salary_max_mad",
        "salary_avg_mad",
        "posted_date",
        "source",
        "skills",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in data:
        writer.writerow(
            {
                **{k: row.get(k, "") for k in fieldnames if k != "skills"},
                "skills": ", ".join(row.get("skills", [])),
            }
        )
    return Response(
        "\ufeff" + buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=offres_emploi_maroc.csv"},
    )


@web_bp.route("/api/export/powerbi/<table_name>")
def api_export_powerbi_table(table_name: str):
    if table_name not in EXPORT_TABLES:
        return jsonify({"error": "Table Power BI inconnue"}), 404
    return send_from_directory(
        POWERBI_EXPORT_DIR,
        f"{table_name}.csv",
        as_attachment=True,
    )

"""End-to-end tests for the ETL pipeline and Power BI star-schema exports."""

from src.db.repository import JobMarketRepository
from src.pipeline.exporter import EXPORT_TABLES
from src.pipeline.orchestrator import run_etl_pipeline


def test_full_etl_pipeline_and_exports(tmp_path):
    db_path = tmp_path / "test_maroc_jobs.db"
    export_dir = tmp_path / "powerbi"

    result = run_etl_pipeline(
        live=False,
        dataset_size=120,
        seed=42,
        db_path=db_path,
        export_dir=export_dir,
    )

    assert result["status"] == "SUCCESS"
    assert result["report"]["clean_count"] == 120
    assert result["report"]["duplicates_removed"] >= 5
    assert db_path.exists()

    for table in EXPORT_TABLES:
        csv_file = export_dir / f"{table}.csv"
        assert csv_file.exists()
        assert csv_file.stat().st_size > 0

    repo = JobMarketRepository(db_path=db_path)
    summary = repo.get_dashboard_summary({})
    assert summary["kpis"]["total_offers"] == 120
    assert len(summary["by_city"]) >= 5
    assert len(summary["top_skills"]) >= 5
    assert len(repo.get_pipeline_runs()) == 1

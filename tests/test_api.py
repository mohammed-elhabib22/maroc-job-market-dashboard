"""Tests for the Flask REST API and dashboard routes."""

from src.pipeline.orchestrator import run_etl_pipeline
from src.web import create_app


def test_dashboard_and_api_endpoints(tmp_path):
    db_path = tmp_path / "api_test.db"
    run_etl_pipeline(live=False, dataset_size=80, seed=7, db_path=db_path, export_dir=tmp_path / "pbi")

    app = create_app(db_path=db_path, auto_seed=False)
    client = app.test_client()

    # Main page
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Observatoire de l'Emploi" in resp.data

    # Health check
    assert client.get("/api/health").get_json()["status"] == "ok"

    # Filters
    filters = client.get("/api/filters").get_json()
    assert "Casablanca" in filters["cities"]
    assert "IT & Data" in filters["sectors"]

    # Summary with filter
    summary = client.get("/api/summary?sector=IT+%26+Data").get_json()
    assert summary["kpis"]["total_offers"] > 0

    # Paginated offers
    offers = client.get("/api/offers?page=1&per_page=10").get_json()
    assert offers["total"] == 80
    assert len(offers["items"]) == 10
    assert "skills" in offers["items"][0]

    # CSV export
    csv_resp = client.get("/api/export/csv?city=Casablanca")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type

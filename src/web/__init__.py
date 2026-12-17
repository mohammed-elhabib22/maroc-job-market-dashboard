"""Flask web application factory for the Moroccan Job Market Dashboard."""

from __future__ import annotations

from pathlib import Path

from flask import Flask

from src.config import SQLITE_PATH
from src.pipeline.orchestrator import run_etl_pipeline
from src.web.routes import web_bp


def create_app(db_path: Path | None = None, auto_seed: bool = True) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    target_db = db_path or SQLITE_PATH
    app.config["DB_PATH"] = target_db

    if auto_seed and not target_db.exists():
        run_etl_pipeline(live=False, db_path=target_db)

    app.register_blueprint(web_bp)
    return app

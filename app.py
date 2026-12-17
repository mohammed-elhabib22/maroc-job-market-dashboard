#!/usr/bin/env python3
"""Flask entry point for the Moroccan Job Market Dashboard."""

from __future__ import annotations

from src.config import FLASK_DEBUG, FLASK_HOST, FLASK_PORT
from src.web import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host=FLASK_HOST, port=FLASK_PORT, debug=FLASK_DEBUG)

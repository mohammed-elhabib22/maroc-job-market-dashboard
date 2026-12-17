#!/usr/bin/env python3
"""CLI entry point to execute the Moroccan Job Market ETL pipeline."""

from __future__ import annotations

import argparse
import json

from src.pipeline.orchestrator import run_etl_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Exécute le pipeline ETL du marché de l'emploi marocain."
    )
    parser.add_argument(
        "--live",
        action="store_true",
        help="Tente la collecte en direct depuis Rekrute.com et Emploi.ma avant le jeu de données complet.",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=360,
        help="Nombre d'offres à générer pour le jeu de données du marché marocain (défaut: 360).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=2026,
        help="Graine aléatoire pour la reproductibilité (défaut: 2026).",
    )
    args = parser.parse_args()

    result = run_etl_pipeline(live=args.live, dataset_size=args.count, seed=args.seed)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

# Tableau de bord du marché de l'emploi marocain

Pipeline de données de bout en bout couvrant la **collecte**, le **nettoyage**, le **stockage en modèle en étoile (SQL)** et la **visualisation interactive** (Flask + Chart.js + exports Power BI) des offres d'emploi au Maroc.

---

## Aperçu du Tableau de Bord

### Vue d'ensemble (KPIs & Tendances du marché)
![Vue d'ensemble du marché de l'emploi marocain](docs/screenshots/dashboard-overview.png)

### Explorateur d'offres (Filtres dynamiques & Compétences)
![Explorateur des offres d'emploi](docs/screenshots/offers-explorer.png)

### Pipeline ETL & Exports Power BI (Star Schema)
![Architecture Pipeline ETL et exports Power BI](docs/screenshots/pipeline-etl.png)

---

## Architecture du Pipeline (ETL)

```
[1. Collecte]                    [2. Nettoyage & Enrichissement]        [3. Entrepôt SQL (Étoile)]        [4. Visualisation & BI]
Rekrute.com / Emploi.ma   --->   Déduplication (SHA-256)         --->   fact_job_offers            --->   Tableau de bord Flask
+ Jeu de données Maroc           Normalisation villes/régions           dim_city, dim_company             API REST JSON (/api/*)
(data/raw/*.json)                Parsing salaires (MAD/mois)            dim_sector, dim_contract          Exports CSV Power BI
                                 Extraction des compétences             dim_skill, bridge_skills          (data/exports/powerbi/)
```

### Modèle de Données (Star Schema)

- **Table de faits** : `fact_job_offers` (offres nettoyées, salaires min/max/moyen en MAD, dates, mode de travail, expérience)
- **Dimensions** : `dim_city` (avec région officielle marocaine & coordonnées GPS), `dim_company`, `dim_sector`, `dim_contract`, `dim_skill`
- **Table de liaison (N-N)** : `bridge_offer_skills`
- **Vues analytiques SQL** : `vw_job_offers_enriched`, `vw_city_market_summary`, `vw_skill_demand`
- **Journal d'audit ETL** : `etl_pipeline_runs`

Les schémas SQL sont fournis pour **SQLite** ([schema_sqlite.sql](src/db/schema_sqlite.sql)) et **MySQL 8.0** ([schema_mysql.sql](src/db/schema_mysql.sql)).

---

## Démarrage Rapide

### 1. Installation locale (Python)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Exécuter le pipeline ETL

```bash
# Mode reproductible (jeu de données réaliste du marché marocain)
python run_pipeline.py

# Mode collecte live (Rekrute.com + Emploi.ma) avec complétion automatique
python run_pipeline.py --live --count 360
```

### 3. Lancer le tableau de bord Flask

```bash
python app.py
```

Le tableau de bord est accessible sur `http://localhost:5050`.

### 4. Lancer avec Docker & MySQL 8.0

```bash
docker compose up --build
```

---

## Intégration Power BI Desktop

À chaque exécution du pipeline ETL, les tables du schéma en étoile sont exportées au format CSV UTF-8 dans `data/exports/powerbi/` :

- `fact_job_offers.csv`
- `dim_city.csv`, `dim_company.csv`, `dim_sector.csv`, `dim_contract.csv`, `dim_skill.csv`
- `bridge_offer_skills.csv`
- `vw_job_offers_enriched.csv`

Il suffit d'importer ce dossier dans **Power BI Desktop** (*Obtenir les données → Texte/CSV*) ou de connecter Power BI directement à la base **MySQL** (`maroc_jobs_dw`).

---

## Endpoints API REST

| Méthode | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Vérification de l'état du service |
| `GET` | `/api/filters` | Listes des villes, secteurs, contrats, expériences et modes de travail |
| `GET` | `/api/summary` | KPIs globaux et agrégations pour les graphiques (supporte tous les filtres) |
| `GET` | `/api/offers` | Liste paginée et filtrable des offres enrichies avec leurs compétences |
| `GET` | `/api/pipeline/runs` | Historique et métriques qualité des exécutions ETL |
| `POST` | `/api/pipeline/run` | Déclenche une nouvelle exécution du pipeline ETL |
| `GET` | `/api/export/csv` | Téléchargement CSV des offres filtrées |
| `GET` | `/api/export/powerbi/<table>` | Téléchargement CSV d'une table du star schema pour Power BI |

---

## Tests Automatisés

```bash
pytest -v
```

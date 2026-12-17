-- Star Schema for Moroccan Job Market Data Warehouse (SQLite)

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS dim_city (
    city_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    city_name   TEXT NOT NULL UNIQUE,
    region_name TEXT NOT NULL,
    latitude    REAL NOT NULL,
    longitude   REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_company (
    company_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    company_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_sector (
    sector_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    sector_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_contract (
    contract_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_type TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS dim_skill (
    skill_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_name     TEXT NOT NULL UNIQUE,
    skill_category TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fact_job_offers (
    offer_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    offer_hash       TEXT NOT NULL UNIQUE,
    external_id      TEXT NOT NULL,
    source           TEXT NOT NULL,
    title            TEXT NOT NULL,
    company_id       INTEGER NOT NULL REFERENCES dim_company(company_id),
    city_id          INTEGER NOT NULL REFERENCES dim_city(city_id),
    sector_id        INTEGER NOT NULL REFERENCES dim_sector(sector_id),
    contract_id      INTEGER NOT NULL REFERENCES dim_contract(contract_id),
    experience_level TEXT NOT NULL,
    work_mode        TEXT NOT NULL,
    education_level  TEXT NOT NULL,
    salary_min_mad   INTEGER,
    salary_max_mad   INTEGER,
    salary_avg_mad   REAL,
    posted_date      TEXT NOT NULL,
    posted_month     TEXT NOT NULL,
    description      TEXT NOT NULL,
    url              TEXT NOT NULL,
    ingested_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS bridge_offer_skills (
    offer_id INTEGER NOT NULL REFERENCES fact_job_offers(offer_id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES dim_skill(skill_id) ON DELETE CASCADE,
    PRIMARY KEY (offer_id, skill_id)
);

CREATE TABLE IF NOT EXISTS etl_pipeline_runs (
    run_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at         TEXT NOT NULL,
    finished_at        TEXT NOT NULL,
    mode               TEXT NOT NULL,
    raw_count          INTEGER NOT NULL,
    clean_count        INTEGER NOT NULL,
    duplicates_removed INTEGER NOT NULL,
    salaries_parsed    INTEGER NOT NULL,
    cities_normalized  INTEGER NOT NULL,
    total_skill_links  INTEGER NOT NULL,
    status             TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_fact_posted_month ON fact_job_offers(posted_month);
CREATE INDEX IF NOT EXISTS idx_fact_city_id ON fact_job_offers(city_id);
CREATE INDEX IF NOT EXISTS idx_fact_sector_id ON fact_job_offers(sector_id);
CREATE INDEX IF NOT EXISTS idx_fact_contract_id ON fact_job_offers(contract_id);

CREATE VIEW IF NOT EXISTS vw_job_offers_enriched AS
SELECT
    f.offer_id,
    f.offer_hash,
    f.external_id,
    f.source,
    f.title,
    co.company_name,
    ci.city_name,
    ci.region_name,
    ci.latitude,
    ci.longitude,
    se.sector_name,
    ct.contract_type,
    f.experience_level,
    f.work_mode,
    f.education_level,
    f.salary_min_mad,
    f.salary_max_mad,
    f.salary_avg_mad,
    f.posted_date,
    f.posted_month,
    f.description,
    f.url
FROM fact_job_offers f
JOIN dim_company co ON f.company_id = co.company_id
JOIN dim_city ci ON f.city_id = ci.city_id
JOIN dim_sector se ON f.sector_id = se.sector_id
JOIN dim_contract ct ON f.contract_id = ct.contract_id;

CREATE VIEW IF NOT EXISTS vw_city_market_summary AS
SELECT
    ci.city_name,
    ci.region_name,
    ci.latitude,
    ci.longitude,
    COUNT(f.offer_id) AS total_offers,
    ROUND(AVG(f.salary_avg_mad), 0) AS avg_salary_mad,
    COUNT(DISTINCT f.company_id) AS active_companies
FROM fact_job_offers f
JOIN dim_city ci ON f.city_id = ci.city_id
GROUP BY ci.city_id, ci.city_name, ci.region_name, ci.latitude, ci.longitude;

CREATE VIEW IF NOT EXISTS vw_skill_demand AS
SELECT
    sk.skill_name,
    sk.skill_category,
    COUNT(b.offer_id) AS offer_count,
    ROUND(AVG(f.salary_avg_mad), 0) AS avg_salary_mad
FROM bridge_offer_skills b
JOIN dim_skill sk ON b.skill_id = sk.skill_id
JOIN fact_job_offers f ON b.offer_id = f.offer_id
GROUP BY sk.skill_id, sk.skill_name, sk.skill_category;

-- Star Schema for Moroccan Job Market Data Warehouse (MySQL 8.0)

CREATE DATABASE IF NOT EXISTS maroc_jobs_dw
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE maroc_jobs_dw;

CREATE TABLE IF NOT EXISTS dim_city (
    city_id     INT AUTO_INCREMENT PRIMARY KEY,
    city_name   VARCHAR(100) NOT NULL UNIQUE,
    region_name VARCHAR(150) NOT NULL,
    latitude    DECIMAL(9, 6) NOT NULL,
    longitude   DECIMAL(9, 6) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_company (
    company_id   INT AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(180) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_sector (
    sector_id   INT AUTO_INCREMENT PRIMARY KEY,
    sector_name VARCHAR(120) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_contract (
    contract_id   INT AUTO_INCREMENT PRIMARY KEY,
    contract_type VARCHAR(60) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS dim_skill (
    skill_id       INT AUTO_INCREMENT PRIMARY KEY,
    skill_name     VARCHAR(100) NOT NULL UNIQUE,
    skill_category VARCHAR(100) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fact_job_offers (
    offer_id         INT AUTO_INCREMENT PRIMARY KEY,
    offer_hash       CHAR(16) NOT NULL UNIQUE,
    external_id      VARCHAR(80) NOT NULL,
    source           VARCHAR(80) NOT NULL,
    title            VARCHAR(255) NOT NULL,
    company_id       INT NOT NULL,
    city_id          INT NOT NULL,
    sector_id        INT NOT NULL,
    contract_id      INT NOT NULL,
    experience_level VARCHAR(80) NOT NULL,
    work_mode        VARCHAR(40) NOT NULL,
    education_level  VARCHAR(100) NOT NULL,
    salary_min_mad   INT NULL,
    salary_max_mad   INT NULL,
    salary_avg_mad   DECIMAL(10, 2) NULL,
    posted_date      DATE NOT NULL,
    posted_month     CHAR(7) NOT NULL,
    description      TEXT NOT NULL,
    url              VARCHAR(500) NOT NULL,
    ingested_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_fact_company FOREIGN KEY (company_id) REFERENCES dim_company(company_id),
    CONSTRAINT fk_fact_city FOREIGN KEY (city_id) REFERENCES dim_city(city_id),
    CONSTRAINT fk_fact_sector FOREIGN KEY (sector_id) REFERENCES dim_sector(sector_id),
    CONSTRAINT fk_fact_contract FOREIGN KEY (contract_id) REFERENCES dim_contract(contract_id),
    INDEX idx_fact_posted_month (posted_month),
    INDEX idx_fact_city (city_id),
    INDEX idx_fact_sector (sector_id),
    INDEX idx_fact_contract (contract_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bridge_offer_skills (
    offer_id INT NOT NULL,
    skill_id INT NOT NULL,
    PRIMARY KEY (offer_id, skill_id),
    CONSTRAINT fk_bridge_offer FOREIGN KEY (offer_id) REFERENCES fact_job_offers(offer_id) ON DELETE CASCADE,
    CONSTRAINT fk_bridge_skill FOREIGN KEY (skill_id) REFERENCES dim_skill(skill_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS etl_pipeline_runs (
    run_id             INT AUTO_INCREMENT PRIMARY KEY,
    started_at         VARCHAR(32) NOT NULL,
    finished_at        VARCHAR(32) NOT NULL,
    mode               VARCHAR(32) NOT NULL,
    raw_count          INT NOT NULL,
    clean_count        INT NOT NULL,
    duplicates_removed INT NOT NULL,
    salaries_parsed    INT NOT NULL,
    cities_normalized  INT NOT NULL,
    total_skill_links  INT NOT NULL,
    status             VARCHAR(32) NOT NULL
) ENGINE=InnoDB;

CREATE OR REPLACE VIEW vw_job_offers_enriched AS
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

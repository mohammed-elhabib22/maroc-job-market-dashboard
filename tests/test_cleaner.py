"""Unit tests for data cleaning, city normalization, MAD salary parsing, and skill extraction."""

from src.pipeline.cleaner import (
    clean_offers,
    extract_skills,
    normalize_city,
    normalize_contract,
    parse_salary_mad,
)
from src.pipeline.collectors import RawJobOffer


def test_normalize_city_aliases():
    city, region, _, _, changed = normalize_city("Casa")
    assert city == "Casablanca"
    assert region == "Casablanca-Settat"
    assert changed is True

    city2, region2, _, _, changed2 = normalize_city("Tanger Med")
    assert city2 == "Tanger"
    assert region2 == "Tanger-Tétouan-Al Hoceïma"
    assert changed2 is True


def test_parse_salary_mad_formats():
    assert parse_salary_mad("12 000 - 15 000 MAD") == (12000, 15000, 13500.0)
    assert parse_salary_mad("9500 DH/mois") == (9500, 9500, 9500.0)
    assert parse_salary_mad("Entre 10000 et 14000 DHS") == (10000, 14000, 12000.0)
    assert parse_salary_mad("À négocier") == (None, None, None)
    assert parse_salary_mad("Indemnité de stage") == (None, None, None)


def test_normalize_contract():
    assert normalize_contract("Stage PFE 6 mois") == "Stage PFE"
    assert normalize_contract("CDI temps plein") == "CDI"
    assert normalize_contract("Mission Freelance") == "Freelance"


def test_extract_skills():
    skills = extract_skills(
        "Data Engineer Python / PySpark",
        "Maîtrise de SQL, MySQL, Power BI, Docker et Airflow recommandée.",
    )
    names = {s["name"] for s in skills}
    assert {"Python", "PySpark", "SQL", "MySQL", "Power BI", "Docker", "Airflow"}.issubset(names)


def test_clean_offers_deduplication(tmp_path):
    base = RawJobOffer(
        external_id="id-1",
        source="Rekrute.com",
        title="Data Analyst (H/F)",
        company="OCP Digital Solutions",
        location_raw="Casa",
        sector_raw="IT & Data",
        contract_raw="CDI",
        experience_raw="Junior (1-3 ans)",
        work_mode_raw="Hybride",
        salary_raw="11 000 - 14 000 MAD",
        posted_date="2026-12-01",
        education_level="Bac+5",
        description="Python, SQL, Power BI",
        url="https://example.com/1",
    )
    dup = RawJobOffer(
        **{**base.__dict__, "external_id": "id-2", "title": "  DATA ANALYST (H/F) ", "source": "Emploi.ma"}
    )
    cleaned, report, _ = clean_offers([base, dup], output_path=tmp_path / "clean.json")
    assert report.raw_count == 2
    assert report.clean_count == 1
    assert report.duplicates_removed == 1
    assert cleaned[0].city == "Casablanca"
    assert cleaned[0].salary_avg_mad == 12500.0

"""Data cleaning, normalization, deduplication, and feature extraction layer.

Transforms raw Moroccan job offers into structured, analytics-ready records:
- Normalizes Moroccan cities and maps each city to its official Moroccan region
  and geographic coordinates (lat/lon) for map & regional BI analysis.
- Parses heterogeneous MAD/DH salary strings into numeric min/max/avg monthly MAD.
- Standardizes contract types, experience levels, and work modes.
- Extracts technical and business skills from title + description.
- Deduplicates cross-posted job offers using a normalized fingerprint.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

from src.config import PROCESSED_DIR
from src.pipeline.collectors import RawJobOffer

# Canonical Moroccan city metadata: (canonical_city, region, latitude, longitude)
CITY_METADATA: dict[str, tuple[str, str, float, float]] = {
    "casablanca": ("Casablanca", "Casablanca-Settat", 33.5731, -7.5898),
    "casa": ("Casablanca", "Casablanca-Settat", 33.5731, -7.5898),
    "casablanca-settat": ("Casablanca", "Casablanca-Settat", 33.5731, -7.5898),
    "casablanca technopark": ("Casablanca", "Casablanca-Settat", 33.5731, -7.5898),
    "casablanca finance city": ("Casablanca", "Casablanca-Settat", 33.5731, -7.5898),
    "rabat": ("Rabat", "Rabat-Salé-Kénitra", 34.0209, -6.8416),
    "rabat-sale": ("Rabat", "Rabat-Salé-Kénitra", 34.0209, -6.8416),
    "rabat technopolis": ("Rabat", "Rabat-Salé-Kénitra", 34.0209, -6.8416),
    "sale": ("Rabat", "Rabat-Salé-Kénitra", 34.0209, -6.8416),
    "tanger": ("Tanger", "Tanger-Tétouan-Al Hoceïma", 35.7595, -5.8340),
    "tangier": ("Tanger", "Tanger-Tétouan-Al Hoceïma", 35.7595, -5.8340),
    "tanger med": ("Tanger", "Tanger-Tétouan-Al Hoceïma", 35.7595, -5.8340),
    "tanger-tetouan": ("Tanger", "Tanger-Tétouan-Al Hoceïma", 35.7595, -5.8340),
    "marrakech": ("Marrakech", "Marrakech-Safi", 31.6295, -7.9811),
    "marrakesh": ("Marrakech", "Marrakech-Safi", 31.6295, -7.9811),
    "marrakech-safi": ("Marrakech", "Marrakech-Safi", 31.6295, -7.9811),
    "agadir": ("Agadir", "Souss-Massa", 30.4278, -9.5981),
    "agadir souss-massa": ("Agadir", "Souss-Massa", 30.4278, -9.5981),
    "fes": ("Fès", "Fès-Meknès", 34.0181, -5.0078),
    "fes-meknes": ("Fès", "Fès-Meknès", 34.0181, -5.0078),
    "kenitra": ("Kénitra", "Rabat-Salé-Kénitra", 34.2610, -6.5802),
    "kenitra atlantic free zone": ("Kénitra", "Rabat-Salé-Kénitra", 34.2610, -6.5802),
    "oujda": ("Oujda", "Oriental", 34.6814, -1.9086),
    "oujda oriental": ("Oujda", "Oriental", 34.6814, -1.9086),
    "meknes": ("Meknès", "Fès-Meknès", 33.8935, -5.5473),
    "tetouan": ("Tétouan", "Tanger-Tétouan-Al Hoceïma", 35.5889, -5.3626),
    "el jadida": ("El Jadida", "Casablanca-Settat", 33.2316, -8.5007),
    "jorf lasfar": ("El Jadida", "Casablanca-Settat", 33.2316, -8.5007),
    "settat": ("Settat", "Casablanca-Settat", 33.0010, -7.6166),
    "benguerir": ("Benguerir", "Marrakech-Safi", 32.2359, -7.9538),
}

# Controlled skill taxonomy: (canonical_name, category, regex_pattern)
SKILL_TAXONOMY: list[tuple[str, str, str]] = [
    ("Python", "Data & Programmation", r"\bpython\b"),
    ("SQL", "Data & Programmation", r"\bsql\b"),
    ("MySQL", "Bases de Données", r"\bmysql\b"),
    ("Power BI", "BI & Visualisation", r"\bpower\s*bi\b"),
    ("Tableau", "BI & Visualisation", r"\btableau\b"),
    ("Excel", "BI & Bureautique", r"\bexcel\b"),
    ("Pandas", "Data & Programmation", r"\bpandas\b"),
    ("Scikit-learn", "Machine Learning", r"\bscikit[- ]?learn\b"),
    ("Machine Learning", "Machine Learning", r"\bmachine\s*learning\b"),
    ("PySpark", "Big Data", r"\bpyspark\b"),
    ("Hadoop", "Big Data", r"\bhadoop\b"),
    ("Airflow", "Data Engineering", r"\bairflow\b"),
    ("ETL", "Data Engineering", r"\betl\b"),
    ("DAX", "BI & Visualisation", r"\bdax\b"),
    ("Flask", "Développement Web", r"\bflask\b"),
    ("REST API", "Développement Web", r"\brest\s*api\b"),
    ("Docker", "DevOps & Cloud", r"\bdocker\b"),
    ("Kubernetes", "DevOps & Cloud", r"\bkubernetes\b"),
    ("AWS", "DevOps & Cloud", r"\baws\b"),
    ("Linux", "DevOps & Cloud", r"\blinux\b"),
    ("CI/CD", "DevOps & Cloud", r"\bci/cd\b"),
    ("Git", "DevOps & Cloud", r"\bgit\b"),
    ("Java", "Développement Web", r"\bjava\b"),
    ("Spring Boot", "Développement Web", r"\bspring\s*boot\b"),
    ("Angular", "Développement Web", r"\bangular\b"),
    ("React", "Développement Web", r"\breact\b"),
    ("JavaScript", "Développement Web", r"\bjavascript\b"),
    ("TypeScript", "Développement Web", r"\btypescript\b"),
    ("HTML/CSS", "Développement Web", r"\bhtml/css\b"),
    ("SAP", "ERP & Finance", r"\bsap\b"),
    ("Comptabilité", "ERP & Finance", r"\bcomptabilit[eé]\b"),
    ("Analyse Financière", "ERP & Finance", r"\banalyse\s+financi[eè]re\b"),
    ("SAS", "Data & Programmation", r"\bsas\b"),
    ("Sage", "ERP & Finance", r"\bsage\b"),
    ("Lean Manufacturing", "Industrie", r"\blean\s+manufacturing\b"),
    ("Six Sigma", "Industrie", r"\bsix\s+sigma\b"),
    ("ISO 9001", "Industrie", r"\biso\s*9001\b"),
    ("Supply Chain", "Logistique", r"\bsupply\s+chain\b"),
    ("Gestion de Projet", "Management", r"\bgestion\s+de\s+projet\b"),
    ("Cybersécurité", "Réseaux & Sécurité", r"\bcybers[eé]curit[eé]\b"),
    ("Cisco", "Réseaux & Sécurité", r"\bcisco\b"),
    ("Google Analytics", "Marketing Digital", r"\bgoogle\s+analytics\b"),
    ("SEO/SEA", "Marketing Digital", r"\bseo/sea\b"),
    ("CRM", "Relation Client", r"\bcrm\b"),
    ("AutoCAD", "Ingénierie BTP", r"\bautocad\b"),
    ("BIM", "Ingénierie BTP", r"\bbim\b"),
    ("VBA", "BI & Bureautique", r"\bvba\b"),
]

_COMPILED_SKILLS = [
    (name, cat, re.compile(pattern, re.IGNORECASE))
    for name, cat, pattern in SKILL_TAXONOMY
]


@dataclass
class CleanJobOffer:
    """Cleaned, normalized, analytics-ready job offer."""

    offer_hash: str
    external_id: str
    source: str
    title: str
    company: str
    city: str
    region: str
    latitude: float
    longitude: float
    sector: str
    contract_type: str
    experience_level: str
    work_mode: str
    education_level: str
    salary_min_mad: int | None
    salary_max_mad: int | None
    salary_avg_mad: float | None
    posted_date: str
    posted_month: str
    skills: list[dict[str, str]]
    description: str
    url: str


@dataclass
class CleaningReport:
    """Data-quality metrics produced during the cleaning stage."""

    raw_count: int
    clean_count: int
    duplicates_removed: int
    salaries_parsed: int
    cities_normalized: int
    total_skill_links: int


def strip_accents(text: str) -> str:
    """Remove diacritics for accent-insensitive matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def normalize_city(location_raw: str) -> tuple[str, str, float, float, bool]:
    """Map raw location string to canonical (city, region, lat, lon, was_normalized)."""
    cleaned = normalize_whitespace(location_raw)
    key = strip_accents(cleaned).lower()
    if key in CITY_METADATA:
        city, region, lat, lon = CITY_METADATA[key]
        return city, region, lat, lon, (cleaned != city)

    # Fallback substring match
    for alias, meta in CITY_METADATA.items():
        if alias in key:
            city, region, lat, lon = meta
            return city, region, lat, lon, (cleaned != city)

    return "Casablanca", "Casablanca-Settat", 33.5731, -7.5898, True


def parse_salary_mad(salary_raw: str) -> tuple[int | None, int | None, float | None]:
    """Parse raw Moroccan salary strings into (min_mad, max_mad, avg_mad)."""
    if not salary_raw:
        return None, None, None
    normalized = strip_accents(salary_raw).lower()
    if any(token in normalized for token in ("negocier", "profil", "non precise", "indemnite")):
        return None, None, None

    # Merge space-separated thousands like "12 000" -> "12000"
    compact = re.sub(r"(\d)\s+(\d{3})\b", r"\1\2", normalized)
    numbers = [int(n) for n in re.findall(r"\b\d{4,6}\b", compact)]
    # Keep plausible monthly MAD salaries (1,500 - 100,000 MAD)
    numbers = [n for n in numbers if 1500 <= n <= 100000]
    if not numbers:
        return None, None, None
    if len(numbers) == 1:
        val = numbers[0]
        return val, val, float(val)
    low, high = min(numbers[0], numbers[1]), max(numbers[0], numbers[1])
    return low, high, round((low + high) / 2.0, 2)


def normalize_contract(contract_raw: str) -> str:
    key = strip_accents(normalize_whitespace(contract_raw)).lower()
    if "stage" in key or "pfe" in key:
        return "Stage PFE"
    if "cdi" in key:
        return "CDI"
    if "cdd" in key:
        return "CDD"
    if "freelance" in key or "independant" in key:
        return "Freelance"
    if "interim" in key:
        return "Intérim"
    return "CDI"


def normalize_work_mode(work_mode_raw: str) -> str:
    key = strip_accents(normalize_whitespace(work_mode_raw)).lower()
    if "teletravail" in key or "remote" in key or "distance" in key:
        return "Télétravail"
    if "hybride" in key or "hybrid" in key:
        return "Hybride"
    return "Présentiel"


def extract_skills(title: str, description: str) -> list[dict[str, str]]:
    """Extract canonical skills and categories from title and description."""
    haystack = f"{title} {description}"
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for name, category, pattern in _COMPILED_SKILLS:
        if name not in seen and pattern.search(haystack):
            seen.add(name)
            found.append({"name": name, "category": category})
    return found


def compute_offer_hash(title: str, company: str, city: str, posted_date: str) -> str:
    """Compute a stable deduplication fingerprint."""
    canonical = "|".join(
        [
            strip_accents(normalize_whitespace(title)).lower(),
            strip_accents(normalize_whitespace(company)).lower(),
            strip_accents(city).lower(),
            posted_date.strip(),
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def clean_offers(
    raw_offers: list[RawJobOffer],
    output_path: Path | None = None,
) -> tuple[list[CleanJobOffer], CleaningReport, Path]:
    """Clean, normalize, enrich, and deduplicate raw offers."""
    cleaned: list[CleanJobOffer] = []
    seen_hashes: set[str] = set()
    duplicates = 0
    salaries_parsed = 0
    cities_normalized = 0
    total_skill_links = 0

    for raw in raw_offers:
        title = normalize_whitespace(raw.title)
        if title.isupper():
            title = title.title()
        company = normalize_whitespace(raw.company)
        city, region, lat, lon, was_norm = normalize_city(raw.location_raw)
        if was_norm:
            cities_normalized += 1

        posted_date = raw.posted_date.strip()[:10]
        posted_month = posted_date[:7]
        offer_hash = compute_offer_hash(title, company, city, posted_date)
        if offer_hash in seen_hashes:
            duplicates += 1
            continue
        seen_hashes.add(offer_hash)

        sal_min, sal_max, sal_avg = parse_salary_mad(raw.salary_raw)
        if sal_avg is not None:
            salaries_parsed += 1

        skills = extract_skills(title, raw.description)
        total_skill_links += len(skills)

        cleaned.append(
            CleanJobOffer(
                offer_hash=offer_hash,
                external_id=raw.external_id,
                source=normalize_whitespace(raw.source),
                title=title,
                company=company,
                city=city,
                region=region,
                latitude=lat,
                longitude=lon,
                sector=normalize_whitespace(raw.sector_raw),
                contract_type=normalize_contract(raw.contract_raw),
                experience_level=normalize_whitespace(raw.experience_raw),
                work_mode=normalize_work_mode(raw.work_mode_raw),
                education_level=normalize_whitespace(raw.education_level),
                salary_min_mad=sal_min,
                salary_max_mad=sal_max,
                salary_avg_mad=sal_avg,
                posted_date=posted_date,
                posted_month=posted_month,
                skills=skills,
                description=normalize_whitespace(raw.description),
                url=raw.url.strip(),
            )
        )

    target = output_path or (PROCESSED_DIR / "clean_job_offers.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as fh:
        json.dump([asdict(item) for item in cleaned], fh, ensure_ascii=False, indent=2)

    report = CleaningReport(
        raw_count=len(raw_offers),
        clean_count=len(cleaned),
        duplicates_removed=duplicates,
        salaries_parsed=salaries_parsed,
        cities_normalized=cities_normalized,
        total_skill_links=total_skill_links,
    )
    return cleaned, report, target

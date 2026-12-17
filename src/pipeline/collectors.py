"""Data collection layer for Moroccan job postings.

Supports:
1. Live HTML scraping from Moroccan job portals (Rekrute.com, Emploi.ma) when
   explicitly enabled with ``live=True``.
2. A deterministic, realistic Moroccan job market dataset collector representing
   postings from Rekrute, Emploi.ma, Dreamjob, and LinkedIn Maroc — including
   realistic raw-data imperfections (city aliases, mixed salary formats,
   duplicates) so the downstream cleaning pipeline exercises real ETL logic.
"""

from __future__ import annotations

import json
import logging
import random
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable

import requests
from bs4 import BeautifulSoup

from src.config import RAW_DIR, SCRAPE_TIMEOUT_SECONDS, SCRAPE_USER_AGENT

logger = logging.getLogger(__name__)


@dataclass
class RawJobOffer:
    """Raw job offer record as extracted from a source portal."""

    external_id: str
    source: str
    title: str
    company: str
    location_raw: str
    sector_raw: str
    contract_raw: str
    experience_raw: str
    work_mode_raw: str
    salary_raw: str
    posted_date: str
    education_level: str
    description: str
    url: str


# Realistic Moroccan market catalog for deterministic collection & offline testing
_COMPANIES_BY_SECTOR: dict[str, list[str]] = {
    "IT & Data": [
        "Capgemini Engineering Maroc",
        "CGI Maroc",
        "SQLI Maroc",
        "OCP Digital Solutions",
        "HPS (Hightech Payment Systems)",
        "DXC Technology Maroc",
        "Atos Maroc",
        "Oracle Maroc R&D",
        "Norsys Afrique",
        "Leyton Maroc",
    ],
    "Banque & Finance": [
        "Attijariwafa Bank",
        "Bank of Africa (BMCE)",
        "CDG Capital",
        "CIH Bank",
        "Banque Populaire",
        "Société Générale Maroc",
        "Wafa Assurance",
    ],
    "Industrie & Automobile": [
        "Renault Group Tanger",
        "Stellantis Kénitra",
        "OCP Group",
        "Safran Nacelles Maroc",
        "Lear Corporation Maroc",
        "Yazaki Morocco",
        "Cosumar",
    ],
    "Télécommunications": [
        "Maroc Telecom",
        "Inwi",
        "Orange Maroc",
        "Ericsson Maroc",
    ],
    "Conseil & Audit": [
        "Deloitte Maroc",
        "PwC Maroc",
        "EY Maroc",
        "Mazars Maroc",
        "KPMG Maroc",
        "BearingPoint Maroc",
    ],
    "Logistique & Supply Chain": [
        "Tanger Med Port Authority",
        "Marsa Maroc",
        "DHL Maroc",
        "CMA CGM Maroc",
        "CTM Messagerie",
    ],
    "Commerce & Distribution": [
        "Marjane Holding",
        "Label'Vie",
        "Jumia Maroc",
        "Aksal Group",
        "Electroplanet",
    ],
    "BTP & Immobilier": [
        "TGCC",
        "Jet Contractors",
        "Addoha",
        "Alliances Développement",
        "Novec",
    ],
    "Relation Client & BPO": [
        "Intelcia",
        "Majorel Maroc",
        "Webhelp Maroc",
        "Foundever Maroc",
    ],
}

_ROLE_TEMPLATES: dict[str, list[dict]] = {
    "IT & Data": [
        {
            "title": "Data Analyst",
            "skills": ["Python", "SQL", "Power BI", "Excel", "Pandas", "MySQL"],
            "base_salary": (9500, 16000),
            "education": "Bac+3 / Bac+5",
        },
        {
            "title": "Data Engineer",
            "skills": ["Python", "SQL", "PySpark", "Docker", "Airflow", "MySQL", "Hadoop", "Git"],
            "base_salary": (13000, 22000),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Data Scientist",
            "skills": ["Python", "Scikit-learn", "SQL", "Pandas", "Machine Learning", "Power BI", "Git"],
            "base_salary": (14000, 24000),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Consultant BI / Power BI",
            "skills": ["Power BI", "SQL", "DAX", "MySQL", "Excel", "ETL"],
            "base_salary": (10500, 18000),
            "education": "Bac+3 / Bac+5",
        },
        {
            "title": "Développeur Python / Flask",
            "skills": ["Python", "Flask", "SQL", "MySQL", "Docker", "Git", "REST API"],
            "base_salary": (10000, 17500),
            "education": "Bac+3 / Bac+5",
        },
        {
            "title": "Développeur Full Stack Java / Angular",
            "skills": ["Java", "Spring Boot", "Angular", "SQL", "Docker", "Git"],
            "base_salary": (11500, 19500),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Ingénieur DevOps / Cloud",
            "skills": ["Docker", "Kubernetes", "Linux", "AWS", "CI/CD", "Git", "Python"],
            "base_salary": (14500, 25000),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Développeur Front-End React",
            "skills": ["JavaScript", "React", "TypeScript", "HTML/CSS", "Git", "REST API"],
            "base_salary": (9500, 16500),
            "education": "Bac+3 / Bac+5",
        },
    ],
    "Banque & Finance": [
        {
            "title": "Analyste Financier & Reporting BI",
            "skills": ["Excel", "Power BI", "SQL", "Comptabilité", "Analyse Financière"],
            "base_salary": (10000, 17000),
            "education": "Bac+5 (Master / Grande École)",
        },
        {
            "title": "Contrôleur de Gestion",
            "skills": ["Excel", "SAP", "Power BI", "Comptabilité", "SQL"],
            "base_salary": (10500, 18000),
            "education": "Bac+5 (Master / Grande École)",
        },
        {
            "title": "Risk & Credit Data Analyst",
            "skills": ["Python", "SQL", "SAS", "Power BI", "Machine Learning", "Excel"],
            "base_salary": (12000, 20000),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Comptable Confirmé",
            "skills": ["Comptabilité", "Excel", "SAP", "Sage"],
            "base_salary": (7500, 12500),
            "education": "Bac+3 / Bac+5",
        },
    ],
    "Industrie & Automobile": [
        {
            "title": "Ingénieur Qualité Automobile",
            "skills": ["Lean Manufacturing", "Six Sigma", "ISO 9001", "Excel", "Power BI"],
            "base_salary": (11000, 18500),
            "education": "Bac+5 (Ingénieur)",
        },
        {
            "title": "Ingénieur Production & Data Industrielle",
            "skills": ["Python", "Power BI", "SQL", "Lean Manufacturing", "SAP"],
            "base_salary": (11500, 19000),
            "education": "Bac+5 (Ingénieur)",
        },
        {
            "title": "Ingénieur Automatisme & Maintenance",
            "skills": ["Automates PLC", "SCADA", "Maintenance", "Excel"],
            "base_salary": (10500, 17000),
            "education": "Bac+5 (Ingénieur)",
        },
    ],
    "Télécommunications": [
        {
            "title": "Ingénieur Réseaux & Cybersécurité",
            "skills": ["Linux", "Cisco", "Cybersécurité", "Python", "Docker"],
            "base_salary": (12500, 21000),
            "education": "Bac+5 (Ingénieur)",
        },
        {
            "title": "Data Analyst Marketing Telecom",
            "skills": ["SQL", "Python", "Power BI", "Tableau", "Excel"],
            "base_salary": (10500, 17500),
            "education": "Bac+5 (Ingénieur / Master)",
        },
    ],
    "Conseil & Audit": [
        {
            "title": "Consultant Data & Analytics",
            "skills": ["Python", "SQL", "Power BI", "Tableau", "ETL", "Excel"],
            "base_salary": (11500, 19500),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Auditeur Financier Junior",
            "skills": ["Comptabilité", "Excel", "Analyse Financière", "SAP"],
            "base_salary": (9000, 14500),
            "education": "Bac+5 (Master / Grande École)",
        },
        {
            "title": "Consultant SAP / ERP",
            "skills": ["SAP", "SQL", "Gestion de Projet", "Excel"],
            "base_salary": (13000, 22000),
            "education": "Bac+5 (Ingénieur / Master)",
        },
    ],
    "Logistique & Supply Chain": [
        {
            "title": "Responsable Supply Chain & KPI",
            "skills": ["SAP", "Excel", "Power BI", "Supply Chain", "SQL"],
            "base_salary": (11000, 18500),
            "education": "Bac+5 (Ingénieur / Master)",
        },
        {
            "title": "Planificateur Logistique",
            "skills": ["Excel", "SAP", "Supply Chain", "Power BI"],
            "base_salary": (8000, 13000),
            "education": "Bac+3 / Bac+5",
        },
    ],
    "Commerce & Distribution": [
        {
            "title": "Business Analyst E-Commerce",
            "skills": ["SQL", "Power BI", "Excel", "Python", "Google Analytics"],
            "base_salary": (9500, 15500),
            "education": "Bac+3 / Bac+5",
        },
        {
            "title": "Responsable Marketing Digital",
            "skills": ["SEO/SEA", "Google Analytics", "Excel", "Power BI", "CRM"],
            "base_salary": (9000, 15000),
            "education": "Bac+3 / Bac+5",
        },
    ],
    "BTP & Immobilier": [
        {
            "title": "Ingénieur Génie Civil / Conducteur de Travaux",
            "skills": ["AutoCAD", "Gestion de Projet", "Excel", "BIM"],
            "base_salary": (10500, 18000),
            "education": "Bac+5 (Ingénieur)",
        },
        {
            "title": "Chargé d'Études Prix & Planning",
            "skills": ["Excel", "AutoCAD", "Gestion de Projet", "Power BI"],
            "base_salary": (9000, 14500),
            "education": "Bac+3 / Bac+5",
        },
    ],
    "Relation Client & BPO": [
        {
            "title": "Analyste WFM & Reporting Call Center",
            "skills": ["Excel", "Power BI", "SQL", "VBA"],
            "base_salary": (7000, 11500),
            "education": "Bac+2 / Bac+3",
        },
        {
            "title": "Superviseur Opérations Client",
            "skills": ["CRM", "Excel", "Gestion de Projet", "Power BI"],
            "base_salary": (7500, 12000),
            "education": "Bac+3",
        },
    ],
}

# Weighted Moroccan city distribution with realistic raw location aliases
_CITY_POOL: list[tuple[list[str], float]] = [
    (["Casablanca", "Casa", "Casablanca-Settat", "Casablanca Technopark", "Casablanca Finance City"], 0.34),
    (["Rabat", "Rabat-Salé", "Rabat Technopolis", "Salé"], 0.19),
    (["Tanger", "Tanger Med", "Tanger-Tétouan", "Tangier"], 0.13),
    (["Marrakech", "Marrakech-Safi", "Marrakesh"], 0.09),
    (["Agadir", "Agadir Souss-Massa"], 0.06),
    (["Fès", "Fes", "Fès-Meknès"], 0.05),
    (["Kénitra", "Kenitra", "Kénitra Atlantic Free Zone"], 0.05),
    (["Oujda", "Oujda Oriental"], 0.03),
    (["Meknès", "Meknes"], 0.025),
    (["Tétouan", "Tetouan"], 0.015),
    (["El Jadida", "Jorf Lasfar"], 0.012),
    (["Settat", "Benguerir"], 0.008),
]

_SOURCES = ["Rekrute.com", "Emploi.ma", "Dreamjob.ma", "LinkedIn Maroc"]
_CONTRACTS = [
    ("CDI", 0.56),
    ("Stage PFE", 0.16),
    ("CDD", 0.15),
    ("Freelance", 0.08),
    ("Intérim", 0.05),
]
_EXPERIENCE_LEVELS = [
    ("Débutant / 0-1 an", 0.24, 0.78),
    ("Junior (1-3 ans)", 0.34, 0.95),
    ("Confirmé (3-5 ans)", 0.27, 1.22),
    ("Senior (5+ ans)", 0.15, 1.52),
]
_WORK_MODES = [
    ("Présentiel", 0.58),
    ("Hybride", 0.31),
    ("Télétravail", 0.11),
]


def _weighted_choice(rng: random.Random, items: list[tuple]) -> tuple:
    weights = [item[1] for item in items]
    return rng.choices(items, weights=weights, k=1)[0]


def _format_messy_salary(rng: random.Random, low: int, high: int, contract: str) -> str:
    """Produce realistic varied Moroccan salary strings for the cleaner to parse."""
    if contract == "Stage PFE":
        if rng.random() < 0.35:
            return "Indemnité de stage"
        stipend = rng.choice([2500, 3000, 3500, 4000, 4500, 5000])
        return rng.choice([f"{stipend} DH/mois", f"{stipend} MAD", f"{stipend - 500} - {stipend} MAD"])

    if rng.random() < 0.22:
        return rng.choice(["À négocier", "Selon profil", "Non précisé"])

    low_r = int(round(low / 500.0) * 500)
    high_r = int(round(high / 500.0) * 500)
    fmt = rng.choice([0, 1, 2, 3])
    if fmt == 0:
        return f"{low_r:,} - {high_r:,} MAD".replace(",", " ")
    if fmt == 1:
        return f"{low_r} à {high_r} DH/mois"
    if fmt == 2:
        mid = int(round(((low_r + high_r) / 2) / 500.0) * 500)
        return f"{mid} MAD net"
    return f"Entre {low_r} et {high_r} DHS"


class RekruteScraper:
    """Live scraper for Rekrute.com Moroccan job listings."""

    BASE_URL = "https://www.rekrute.com/offres.html"

    def collect(self, max_pages: int = 2) -> list[RawJobOffer]:
        offers: list[RawJobOffer] = []
        headers = {"User-Agent": SCRAPE_USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"}
        for page in range(1, max_pages + 1):
            url = f"{self.BASE_URL}?p={page}&s=1&o=1"
            try:
                resp = requests.get(url, headers=headers, timeout=SCRAPE_TIMEOUT_SECONDS)
                resp.raise_for_status()
            except requests.RequestException as exc:
                logger.warning("Rekrute.com unreachable on page %s: %s", page, exc)
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select("li.post-id")
            for idx, card in enumerate(cards):
                title_el = card.select_one("a.titreJob")
                if not title_el:
                    continue
                title_text = title_el.get_text(" ", strip=True)
                href = title_el.get("href", "")
                full_url = f"https://www.rekrute.com{href}" if href.startswith("/") else href
                company_el = card.select_one("img.photo")
                company = (company_el.get("alt") if company_el else None) or "Entreprise Confidentielle"
                desc_el = card.select_one("div.info")
                desc = desc_el.get_text(" ", strip=True) if desc_el else title_text
                offers.append(
                    RawJobOffer(
                        external_id=f"rekrute-p{page}-{idx}",
                        source="Rekrute.com",
                        title=title_text.split("|")[0].strip(),
                        company=company.strip(),
                        location_raw=title_text.split("|")[1].strip() if "|" in title_text else "Casablanca",
                        sector_raw="IT & Data",
                        contract_raw="CDI",
                        experience_raw="Junior (1-3 ans)",
                        work_mode_raw="Présentiel",
                        salary_raw="Selon profil",
                        posted_date=date.today().isoformat(),
                        education_level="Bac+5",
                        description=desc,
                        url=full_url,
                    )
                )
        return offers


class EmploiMaScraper:
    """Live scraper for Emploi.ma Moroccan job listings."""

    BASE_URL = "https://www.emploi.ma/recherche-jobs-maroc"

    def collect(self, max_pages: int = 2) -> list[RawJobOffer]:
        offers: list[RawJobOffer] = []
        headers = {"User-Agent": SCRAPE_USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9"}
        for page in range(max_pages):
            url = f"{self.BASE_URL}?page={page}"
            try:
                resp = requests.get(url, headers=headers, timeout=SCRAPE_TIMEOUT_SECONDS)
                resp.raise_for_status()
            except requests.RequestException as exc:
                logger.warning("Emploi.ma unreachable on page %s: %s", page, exc)
                break

            soup = BeautifulSoup(resp.text, "html.parser")
            cards = soup.select("div.card-job")
            for idx, card in enumerate(cards):
                title_el = card.select_one("h3 a")
                if not title_el:
                    continue
                company_el = card.select_one("a.card-job-company")
                desc_el = card.select_one("div.card-job-description")
                href = title_el.get("href", "")
                offers.append(
                    RawJobOffer(
                        external_id=f"emploima-p{page}-{idx}",
                        source="Emploi.ma",
                        title=title_el.get_text(" ", strip=True),
                        company=company_el.get_text(" ", strip=True) if company_el else "Entreprise Marocaine",
                        location_raw="Casablanca",
                        sector_raw="IT & Data",
                        contract_raw="CDI",
                        experience_raw="Confirmé (3-5 ans)",
                        work_mode_raw="Présentiel",
                        salary_raw="À négocier",
                        posted_date=date.today().isoformat(),
                        education_level="Bac+3 / Bac+5",
                        description=desc_el.get_text(" ", strip=True) if desc_el else "",
                        url=href,
                    )
                )
        return offers


class MoroccanMarketDatasetCollector:
    """Deterministic collector generating realistic Moroccan job market offers.

    Includes controlled raw-data noise (aliases, casing variations, ~5% duplicate
    cross-postings) so the ETL cleaning step performs genuine deduplication and
    standardization.
    """

    def __init__(self, count: int = 360, seed: int = 2026) -> None:
        self.count = count
        self.seed = seed

    def collect(self, reference_date: date | None = None) -> list[RawJobOffer]:
        rng = random.Random(self.seed)
        ref_date = reference_date or date.today()
        sectors = list(_ROLE_TEMPLATES.keys())
        sector_weights = [0.34, 0.14, 0.12, 0.08, 0.10, 0.07, 0.06, 0.05, 0.04]

        offers: list[RawJobOffer] = []
        for idx in range(1, self.count + 1):
            sector = rng.choices(sectors, weights=sector_weights, k=1)[0]
            role = rng.choice(_ROLE_TEMPLATES[sector])
            company = rng.choice(_COMPANIES_BY_SECTOR[sector])
            source = rng.choices(_SOURCES, weights=[0.35, 0.30, 0.15, 0.20], k=1)[0]

            city_aliases, _ = _weighted_choice(rng, _CITY_POOL)
            location_raw = rng.choice(city_aliases)
            # Tailor industrial roles slightly toward Tanger / Kénitra / El Jadida
            if sector == "Industrie & Automobile" and rng.random() < 0.45:
                location_raw = rng.choice(["Tanger Med", "Kénitra", "Casablanca", "El Jadida"])

            contract, _ = _weighted_choice(rng, _CONTRACTS)
            if contract == "Stage PFE":
                exp_label, exp_mult = "Débutant / 0-1 an", 0.5
            else:
                exp_label, _, exp_mult = _weighted_choice(rng, _EXPERIENCE_LEVELS)

            work_mode, _ = _weighted_choice(rng, _WORK_MODES)
            if sector == "IT & Data" and rng.random() < 0.45:
                work_mode = rng.choice(["Hybride", "Télétravail"])
            elif sector in ("Industrie & Automobile", "BTP & Immobilier"):
                work_mode = "Présentiel"

            low_s = int(role["base_salary"][0] * exp_mult)
            high_s = int(role["base_salary"][1] * exp_mult)
            salary_raw = _format_messy_salary(rng, low_s, high_s, contract)

            # Spread dates over last 180 days with realistic recency growth
            days_ago = int(rng.triangular(0, 180, 35))
            posted_dt = ref_date - timedelta(days=days_ago)

            # Pick subset of skills to embed naturally in the French job description
            num_skills = min(len(role["skills"]), rng.randint(3, min(6, len(role["skills"]))))
            chosen_skills = rng.sample(role["skills"], k=num_skills)
            title_suffix = " (H/F)" if rng.random() < 0.55 else ""
            if contract == "Stage PFE" and "Stage" not in role["title"]:
                title = f"Stage PFE — {role['title']}{title_suffix}"
            else:
                title = f"{role['title']}{title_suffix}"

            description = (
                f"{company} recrute un(e) {role['title']} basé(e) à {location_raw}. "
                f"Rattaché(e) à la direction {sector}, vous interviendrez sur l'analyse, "
                f"la conception et le suivi des projets métiers. "
                f"Compétences clés recherchées : {', '.join(chosen_skills)}. "
                f"Contrat : {contract} ({work_mode}). Profil {role['education']}."
            )

            slug = f"ma-{idx:04d}"
            offers.append(
                RawJobOffer(
                    external_id=slug,
                    source=source,
                    title=title,
                    company=company,
                    location_raw=location_raw,
                    sector_raw=sector,
                    contract_raw=contract,
                    experience_raw=exp_label,
                    work_mode_raw=work_mode,
                    salary_raw=salary_raw,
                    posted_date=posted_dt.isoformat(),
                    education_level=role["education"],
                    description=description,
                    url=f"https://www.{source.lower().replace(' ', '').replace('.com', '')}.example/offres/{slug}",
                )
            )

        # Inject ~5% realistic cross-portal duplicates for ETL deduplication testing
        dup_count = max(5, int(self.count * 0.05))
        for i in range(dup_count):
            original = rng.choice(offers[: self.count])
            offers.append(
                RawJobOffer(
                    external_id=f"dup-{i:03d}-{original.external_id}",
                    source=rng.choice(_SOURCES),
                    title=original.title.upper() if i % 2 == 0 else f"  {original.title}  ",
                    company=original.company,
                    location_raw=original.location_raw,
                    sector_raw=original.sector_raw,
                    contract_raw=original.contract_raw,
                    experience_raw=original.experience_raw,
                    work_mode_raw=original.work_mode_raw,
                    salary_raw=original.salary_raw,
                    posted_date=original.posted_date,
                    education_level=original.education_level,
                    description=original.description,
                    url=original.url + "?ref=crosspost",
                )
            )

        return offers


def collect_raw_offers(
    live: bool = False,
    dataset_size: int = 360,
    seed: int = 2026,
    output_path: Path | None = None,
) -> tuple[list[RawJobOffer], Path]:
    """Collect job offers from configured sources and persist raw JSON snapshot."""
    collected: list[RawJobOffer] = []

    if live:
        logger.info("Attempting live collection from Moroccan job portals...")
        collected.extend(RekruteScraper().collect(max_pages=2))
        collected.extend(EmploiMaScraper().collect(max_pages=2))
        logger.info("Live scrapers returned %d offers.", len(collected))

    # Always ensure rich dataset coverage (or fallback if live sites block/timeout)
    if len(collected) < 50:
        dataset_offers = MoroccanMarketDatasetCollector(count=dataset_size, seed=seed).collect()
        collected.extend(dataset_offers)

    target = output_path or (RAW_DIR / "raw_job_offers.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as fh:
        json.dump([asdict(item) for item in collected], fh, ensure_ascii=False, indent=2)

    return collected, target


def load_raw_offers(path: Path) -> list[RawJobOffer]:
    """Read raw offers back from a JSON snapshot."""
    with path.open("r", encoding="utf-8") as fh:
        payload: Iterable[dict] = json.load(fh)
    return [RawJobOffer(**row) for row in payload]

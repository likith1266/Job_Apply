"""
Streamlit Easy Apply JobFinder
Sources:
- LinkedIn via JobSpy
- Indeed via JobSpy

No browser automation.
No Glassdoor.
Outputs filtered CSVs only.

Local run:
    pip install -r requirements.txt
    streamlit run streamlit_easy_apply_app.py

Streamlit Community Cloud:
    Push these files to GitHub:
        streamlit_easy_apply_app.py
        requirements.txt
        logo.svg
"""

from __future__ import annotations

import base64
import csv
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
from datetime import date, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st
import requests
from bs4 import BeautifulSoup

try:
    from jobspy import scrape_jobs
except Exception:
    scrape_jobs = None


# -----------------------------
# Defaults
# -----------------------------

APP_TITLE = "Easy Apply JobFinder"
LOGO_PATH = "logo.svg"

DEFAULT_SEARCH_TERMS = [
    "⁠Data Engineer", 
     ⁠⁠⁠"Cloud Data Engineer",
     ⁠⁠⁠"ETL Developer",
     ⁠⁠⁠"Data Platform Engineer",
    ⁠⁠⁠"Data Warehouse Engineer",
    ⁠⁠⁠"Big Data Engineer",
    ⁠⁠⁠"Analytics Engineer",
]

DEFAULT_SELECTED_SEARCH_TERMS = DEFAULT_SEARCH_TERMS.copy()

DEFAULT_LOCATION = "United States"
DEFAULT_MAX_AGE_DAYS = 1
DEFAULT_RESULTS_WANTED = 100
RAW_BATCH_SIZE = 20
MAX_RAW_FETCH_LIMIT = 10000
MAX_FINAL_RESULTS_LIMIT = 5000
DEFAULT_DATE_TIMEZONE = "America/Chicago"
DEFAULT_FETCH_DESCRIPTION = False
DEFAULT_ENRICH_LINKEDIN_FROM_URL = True
DEFAULT_LINKEDIN_EASY_APPLY = True
DEFAULT_INDEED_EASY_APPLY = True
DEFAULT_INDEED_EASY_APPLY_VERIFY_MODE = "JobSpy filter only"
DEFAULT_MIN_STRONG_KEYWORD_HITS = 3

# High-match override:
# If a job strongly matches one of the resume personas, it can pass even when
# Python / SQL+dbt / Power BI/Tableau core rule does not pass.
HIGH_MATCH_OVERRIDE_MIN_KEYWORDS = 10
HIGH_MATCH_OVERRIDE_PERCENT_OF_DETECTED_SKILLS = 0.75
HIGH_MATCH_OVERRIDE_MIN_PROFILE_SCORE = 4

# User requested only these options, no part-time/internship/etc.
DEFAULT_ALLOWED_JOB_TYPES = ["fulltime", "contract"]

DEFAULT_MAX_EXPERIENCE_YEARS = 5
DEFAULT_EXCLUDE_UNKNOWN_EXPERIENCE = False

EXCLUDE_COMPANIES_DEFAULT = [
    "DataAnnotation",
    "Indeed",
    "Humana",
    "TCS",
    "Infosys",
    "Cognizant",
    "Capgemini",
    "Tata Consultancy Services",
    "NavitasPartners",
    "FutureSight",
    "CLEAR",
    "Tiger Analytics",
    "Polaris Wireless",
    "TherapyNotes.com",
    "Robert Half",
    "Bright Vision Technologies",
    "EXL",
    "EXL Service",
    "Visa",
    "Walmart",
    "CVS",
    "CVS Health",
    "Ford Motor Company",
    "Amazon.com",
    "Upstart",
    "Wayfair",
    "Affinity",
    "Optum",
    "Rippling",
    "Cotiviti",
    "The Hartford",
    "LTM Limited",
    "UST",
    "CSAA Insurance Group, a AAA Insurer",
    "AT&T",
    "UnitedHealthcare",
    "DHL",
    "Intone Networks",
    "Fractal Analytics",
    "NTT Data",
    "Whatnot",
    "Deloitte",
    "Jerry",
    "Jerry.AI",
]

CORE_BI_KEYWORDS = ["power bi", "powerbi", "tableau"]

STRONG_KEYWORDS_DEFAULT = [
    "python",
    "sql",
    "dbt",
    "power bi",
    "powerbi",
    "tableau",
    "machine learning",
    "ml",
    "ai",
    "ai/ml",
    "genai",
    "generative ai",
    "llm",
    "large language model",
    "rag",
    "retrieval augmented generation",
    "langchain",
    "langgraph",
    "llamaindex",
    "prompt engineering",
    "openai",
    "anthropic",
    "bedrock",
    "hugging face",
    "transformers",
    "pytorch",
    "tensorflow",
    "scikit-learn",
    "xgboost",
    "lightgbm",
    "bert",
    "lstm",
    "prophet",
    "isolation forest",
    "optuna",
    "mlflow",
    "model serving",
    "sagemaker",
    "fastapi",
    "flask",
    "django",
    "pydantic",
    "rest",
    "api",
    "websocket",
    "oauth",
    "jwt",
    "rbac",
    "pyspark",
    "spark",
    "databricks",
    "delta lake",
    "airflow",
    "great expectations",
    "kafka",
    "kinesis",
    "snowflake",
    "redshift",
    "bigquery",
    "postgresql",
    "postgres",
    "mongodb",
    "redis",
    "looker",
    "dax",
    "etl",
    "elt",
    "data pipeline",
    "data warehouse",
    "analytics engineer",
    "business intelligence",
    "aws",
    "ecs",
    "lambda",
    "s3",
    "rds",
    "docker",
    "kubernetes",
    "terraform",
    "github actions",
    "ci/cd",
    "healthcare",
    "claims",
    "hipaa",
    "phi",
    "hl7",
    "fhir",
    "edi",
    "x12",
    "rcm",
    "cpt",
    "icd-10",
    "agentic ai",
    "agentic",
    "agents",
    "ai agent",
    "ai agents",
    "typescript",
    "javascript",
    "node",
    "node.js",
    "react",
    "next.js",
    "frontend",
    "full stack",
    "full-stack",
    "microservices",
    "spring boot",
    "java",
    "claude",
    "cursor",
    "mcp",
    "model context protocol",
    "semantic layer",
    "dashboard",
    "dashboards",
    "reporting",
    "a/b testing",
    "ab testing",
    "experimentation",
    "statistics",
    "pandas",
    "numpy",
    "feature engineering",
    "model training",
    "fine tuning",
    "fine-tuning",
    "drift monitoring",
    "mlops",
    "nlp",
    "model deployment",
    "model inference",
    "azure",
    "azure openai",
    "azure ml",
    "gcp",
    "vertex ai",
    "data platform",
    "database",
    "sql server",
    "entity framework",
    "cloud",
    "architecture",
    "database architecture",
    "data platforms",
    "cloud data platform",
    "cloud data platforms",
    "analytics",
]

EXCLUDE_JOB_KEYWORDS_DEFAULT = [
    # Keep this very small.
    # Most role exclusions should be title-only to avoid false rejects from descriptions.
    "clinical nurse",
]

TITLE_EXCLUDE_KEYWORDS_DEFAULT = [
    "staff",
    "principal",
    "director",
    "vp",
    "manager",
    "lead",
    "mechanical engineer",
    "electrical engineer",
    "civil engineer",
    "hardware engineer",
    "security engineer",
    "mechanical",
    "electrical",
    "security",
    "sales",
    "silicon engineer",
    "silicon validation",
    "silicon design",
    "physical design",
    "asic",
    "fpga",
    "devops",
    "sre",
    "site reliability engineer",
    "reliability",
    "Forward Deployed Engineer",
    "intern",
    "internship",
    "leader",
    "leadership",
    "team leader",
    "head of",
    "chief",
    "architect",
    "research",
    "researcher",
    "research scientist",
    "network",
    "network engineer",
    "firmware",
    "embedded",
    "aerospace",
    "defense",
    "defence",
    "qa",
    "qa engineer",
    "qa analyst",
    "quality",
    "quality assurance",
    "quality engineer",
    "tester",
    "test",
    "testing",
    "test engineer",
    "automation tester",
    "robotics",
    "robotic",
    "robot",
    "supply chain",
    "salesforce",
    "solution consultant",
    "solutions consultant",
    "solution architect",
    "solutions architect",
    "technical account manager",
    "customer success",
    "system admin",
    "systems admin",
    "system administrator",
    "systems administrator",
    "sysadmin",
    "instructor",
    "teacher",
    "teaching",
    "trainer",
    "tutor",
    "educator",
    "faculty",
    "account executive",
    "executive assistant",
    "technical recruiter",
    "recruiter",
    "technical sourcer",
    "sourcer",
    "technical writer",
    "technical support",
    "support engineer",
    "marketing",
    "product marketer",
    "product marketing",
    "gtm",
    "go-to-market",
    "revenue operations",
    "supervisor",
    "technician",
    "technical artist",
    "wordpress",
    "php",
    "servicenow",
    "sailpoint",
    "legal engineer",
    "coordinator",
    "dev ops",
    "site reliability",
    "devsecops",
    "founding",
    "co-founder",
    "cofounder",
    "cpto",
    "r&d",
    "research and development",
    "sdet",
    "system engineer",
    "systems engineer",
    "it systems engineer",
    "implementation specialist",
    "customer engineer",
    "revenue engineer",
    "fellow",
    "observability",
    "cloud operations",
    "operations engineer",
    "mobile engineer",
    "frontend engineer",
    "front-end engineer",
    "bio",
    "bioinformatics",
    "bioinformatician",
    "infrastructure",
    "admin",
    "administrator",
    "support",
    "designer",
    "mobile",
    "mobile app",
    "server engineer",
]

DESCRIPTION_EXCLUDE_KEYWORDS_DEFAULT = [
    # Keep description-wide exclusions very specific.
    "active security clearance",
    "ts/sci",
    "secret clearance",
    "top secret",
    "public trust clearance",
    "palantir",
]

EXCLUDE_VISA_KEYWORDS_DEFAULT = [
    "no sponsorship",
    "not sponsor",
    "unable to sponsor",
    "cannot sponsor",
    "will not sponsor",
    "without sponsorship",
    "sponsorship is not available",
    "visa sponsorship is not available",
    "we do not sponsor",
    "no visa sponsorship",
    "must be authorized to work in the u.s. without sponsorship",
    "must be authorized to work in the united states without sponsorship",
    "must be legally authorized to work in the u.s. without sponsorship",
    "must be legally authorized to work in the united states without sponsorship",
    "now or in the future require sponsorship",
    "no visa holders",
    "only us citizens or green card holders",
    "only u.s. citizens or green card holders",
    "us citizens or green card holders",
    "u.s. citizens or green card holders",
    "no visa holders or sponsorship",
    "work authorization : only us citizens or green card holders",
    "work authorization: only us citizens or green card holders",
]

HARD_REJECT_VISA_KEYWORDS = [
    "no opt",
    "opt not accepted",
    "no cpt",
    "cpt not accepted",
    "no stem opt",
    "stem opt not accepted",
    "f1 not accepted",
    "f-1 not accepted",
    "must be us citizen",
    "us citizen only",
    "green card only",
    "citizens only",
    "no visa holders",
]

POSITIVE_OPT_KEYWORDS = []

POSITIVE_WORK_AUTH_KEYWORDS = [
    "visa sponsorship: available",
    "visa sponsorship available",
    "sponsorship: available",
    "work authorization: us citizenship/visa not required",
    "work authorization: u.s. citizenship/visa not required",
    "us citizenship/visa not required",
    "u.s. citizenship/visa not required",
    "citizenship/visa not required",
    "us citizenship is not required",
    "u.s. citizenship is not required",
    "visa not required",
    "will sponsor",
    "we sponsor",
    "sponsorship may be considered",
    "sponsorship considered",
]

SOFT_SPONSORSHIP_REJECTS = [
    "no sponsorship",
    "sponsorship unavailable",
    "will not sponsor",
]

EXCLUDE_CLEARANCE_KEYWORDS_DEFAULT = [
    "security clearance",
    "secret clearance",
    "top secret",
    "ts/sci",
    "public trust",
    "dod clearance",
    "active clearance",
    "clearance required",
    "u.s. citizen",
    "us citizen",
    "u.s. citizenship required",
    "us citizenship required",
    "citizenship required",
    "green card required",
    "green card only",
    "permanent resident only",
    "usc/gc only",
    "usc gc only",
    "citizen/gc only",
    "citizen or green card",
]

ALLOW_SPONSORSHIP_KEYWORDS_DEFAULT = [
    "sponsorship available",
    "visa sponsorship available",
    "will sponsor",
    "h1b sponsorship",
    "h-1b sponsorship",]

EXCLUDED_LOCATION_KEYWORDS_DEFAULT = [
    "washington, dc",
    "washington dc",
    "district of columbia",
    ", dc",
    "maryland",
    ", md",
    "virginia",
    ", va",
    "arlington, va",
    "alexandria, va",
    "mclean, va",
    "tysons, va",
    "reston, va",
    "herndon, va",
    "fairfax, va",
    "bethesda, md",
    "rockville, md",
    "silver spring, md",
    "college park, md",
]


@dataclass
class JobRecord:
    source: str
    search_term: str
    title: str
    company: str
    location: str
    date_posted: str
    job_url: str
    description: str
    is_remote: str = ""
    job_type: str = ""
    compensation: str = ""
    easy_apply_status: str = "UNKNOWN"
    raw_date_posted: str = ""
    strong_keyword_hits: int = 0
    strong_keywords_found: str = ""
    sponsorship_status: str = "UNKNOWN"
    sponsorship_reason: str = ""
    experience_years_detected: str = ""
    rejection_reason: str = ""


# -----------------------------
# Logo Helpers
# -----------------------------

def get_logo_data_uri(path: str = LOGO_PATH) -> str | None:
    logo = Path(path)
    if not logo.exists():
        return None

    suffix = logo.suffix.lower()
    data = logo.read_bytes()

    if suffix == ".svg":
        mime = "image/svg+xml"
    elif suffix == ".png":
        mime = "image/png"
    elif suffix in {".jpg", ".jpeg"}:
        mime = "image/jpeg"
    else:
        mime = "image/svg+xml"

    return f"data:{mime};base64,{base64.b64encode(data).decode('utf-8')}"


def render_header():
    logo_uri = get_logo_data_uri()
    if logo_uri:
        st.markdown(
            f"""
            <div style="display:flex; align-items:center; gap:14px; margin-bottom:8px;">
                <img src="{logo_uri}" style="height:54px; width:54px; object-fit:contain;" />
                <div>
                    <h1 style="margin:0; padding:0;">{APP_TITLE}</h1>
                    <p style="margin:0; color:#6b7280;">LinkedIn + Indeed through JobSpy. Filtered CSV output only.</p>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.title(APP_TITLE)
        st.caption("LinkedIn + Indeed through JobSpy. Filtered CSV output only.")


# -----------------------------
# Helpers
# -----------------------------

def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def norm(value: Any) -> str:
    return clean_text(value).lower()


def split_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def normalize_custom_terms(raw: str) -> list[str]:
    # Supports both newline and comma separated entries.
    parts = re.split(r"[\n,]+", raw)
    return [p.strip() for p in parts if p.strip()]


def contains_any_raw(text: str, keywords: list[str]) -> str:
    t = norm(text)
    for keyword in keywords:
        if keyword.lower() in t:
            return keyword
    return ""


def found_keywords(text: str, keywords: list[str]) -> list[str]:
    t = norm(text)
    return [keyword for keyword in keywords if keyword.lower() in t]


def has_strong_python_signal(text: str) -> tuple[bool, str]:
    """
    Python should count as a core match only when it is a real requirement/skill,
    not when it appears under 'not required', 'preferred', 'nice to have', etc.
    """
    t = norm(text)

    if "python" not in t:
        return False, "Python not found"

    negative_or_weak_patterns = [
        r"not required.{0,120}python",
        r"python.{0,120}not required",
        r"not a requirement.{0,120}python",
        r"python.{0,120}not a requirement",
        r"preferred.{0,120}python",
        r"python.{0,120}preferred",
        r"nice to have.{0,120}python",
        r"python.{0,120}nice to have",
        r"plus.{0,120}python",
        r"python.{0,120}plus",
        r"familiarity.{0,120}python",
        r"python.{0,120}familiarity",
        r"exposure.{0,120}python",
        r"python.{0,120}exposure",
        r"bonus.{0,120}python",
        r"python.{0,120}bonus",
        r"optional.{0,120}python",
        r"python.{0,120}optional",
    ]

    for pattern in negative_or_weak_patterns:
        if re.search(pattern, t):
            return False, f"Python weak/negative context: {pattern}"

    strong_patterns = [
        r"required.{0,120}python",
        r"python.{0,120}required",
        r"must have.{0,120}python",
        r"python.{0,120}must have",
        r"experience.{0,120}python",
        r"python.{0,120}experience",
        r"proficiency.{0,120}python",
        r"python.{0,120}proficiency",
        r"proficient.{0,120}python",
        r"python.{0,120}proficient",
        r"strong.{0,120}python",
        r"python.{0,120}strong",
        r"develop.{0,120}python",
        r"python.{0,120}develop",
        r"building.{0,120}python",
        r"python.{0,120}building",
        r"hands-on.{0,120}python",
        r"python.{0,120}hands-on",
    ]

    for pattern in strong_patterns:
        if re.search(pattern, t):
            return True, f"Strong Python signal: {pattern}"

    # If Python appears in the title, treat it as strong.
    # The title is included at the beginning of combined text in this app.
    first_250_chars = t[:250]
    if "python" in first_250_chars:
        return True, "Python found in title/top summary"

    return True, "Python found"



def contains_visa_rejection_phrase(text: str, keywords: list[str]) -> str:
    """
    Safer visa rejection matching.

    Do not reject for plain:
    - "must be authorized to work in the United States"

    Reject when the posting clearly says sponsorship is unavailable:
    - "authorized to work ... without sponsorship"
    - "will not sponsor"
    - "no sponsorship"
    - "now or in the future require sponsorship"
    """
    t = norm(text)

    # Remove explanatory/negative phrases that are not actual job restrictions.
    harmless_phrases = [
        "does not say without sponsorship",
        "doesn't say without sponsorship",
        "not say without sponsorship",
        "posting does not say without sponsorship",
    ]
    for phrase in harmless_phrases:
        t = t.replace(phrase, "")

    contextual_without_sponsorship_patterns = [
        r"authorized.{0,120}without sponsorship",
        r"authorized.{0,120}without employer sponsorship",
        r"legally authorized.{0,120}without sponsorship",
        r"work authorization.{0,120}without sponsorship",
        r"work in the united states.{0,120}without sponsorship",
        r"work in the u\.s\.{0,120}without sponsorship",
        r"now or in the future.{0,120}sponsorship",
        r"require sponsorship.{0,80}now or in the future",
    ]

    for pattern in contextual_without_sponsorship_patterns:
        if re.search(pattern, t):
            return "without sponsorship"

    for keyword in keywords:
        k = norm(keyword)
        if not k:
            continue

        # Skip standalone "without sponsorship"; handled only contextually above.
        if k == "without sponsorship":
            continue

        if k in t:
            return keyword

    return ""
def classify_sponsorship(
    text: str,
    allow_keywords: list[str],
    exclude_visa_keywords: list[str],
    exclude_clearance_keywords: list[str],
) -> tuple[str, str]:
    t = norm(text)

    # 1. HARD reject: always reject, even if other positive words exist.
    # Examples: "OPT not accepted", "no visa holders", "green card only".
    hard_reject = contains_any_raw(t, HARD_REJECT_VISA_KEYWORDS)
    if hard_reject:
        return "REJECTED", f"hard visa restriction: {hard_reject}"

    # 2. Positive work authorization / sponsorship override.
    # This fixes false rejects like:
    # "Visa sponsorship: available"
    # "Work authorization: US citizenship/visa not required"
    positive_work_auth = contains_any_raw(t, POSITIVE_WORK_AUTH_KEYWORDS)
    if positive_work_auth:
        return "ELIGIBLE_SIGNAL", f"positive work authorization phrase: {positive_work_auth}"

    # 3. Positive OPT/CPT/F1 signal.
    # If OPT/CPT is explicitly accepted, do not reject for generic no-sponsorship language.
    positive_opt = contains_any_raw(t, POSITIVE_OPT_KEYWORDS)
    if positive_opt:
        return "ELIGIBLE_SIGNAL", f"positive OPT/CPT phrase: {positive_opt}"

    # 4. Clearance / citizenship restrictions.
    # Important: this happens AFTER positive work-auth override so
    # "US citizenship/visa not required" is not falsely rejected.
    clearance = contains_any_raw(t, exclude_clearance_keywords)
    if clearance:
        return "REJECTED", f"clearance/citizenship restriction: {clearance}"

    # 5. Soft sponsorship reject.
    soft_reject = contains_any_raw(t, SOFT_SPONSORSHIP_REJECTS)
    if soft_reject:
        return "REJECTED", f"soft sponsorship restriction: {soft_reject}"

    # 6. Existing generic visa rejection keywords, with safer contextual matching.
    bad = contains_visa_rejection_phrase(t, exclude_visa_keywords)
    if bad:
        return "REJECTED", f"visa/sponsorship restriction: {bad}"

    # 7. Existing positive sponsorship keywords.
    positive = contains_any_raw(t, allow_keywords)
    if positive:
        return "ELIGIBLE_SIGNAL", f"positive phrase: {positive}"

    return "UNKNOWN", ""

def split_description_into_sections(text: str) -> list[tuple[str, str]]:
    """
    Best-effort section parser for job descriptions.

    User-approved Python rule:
    - Accept Python if it appears in required/responsibility/main/preferred/plus body.
    - Reject Python core match only if Python appears ONLY in not-required sections.
    """
    raw = clean_text(text)
    if not raw:
        return []

    heading_patterns = [
        "required qualifications",
        "minimum qualifications",
        "basic qualifications",
        "requirements",
        "required skills",
        "must have",
        "responsibilities",
        "what you'll do",
        "what you will do",
        "preferred qualifications",
        "preferred skills",
        "nice to have",
        "bonus points",
        "plus",
        "not required",
        "not mandatory",
        "optional",
    ]

    working = raw
    for heading in heading_patterns:
        working = re.sub(
            rf"(?i)\b({re.escape(heading)})\b\s*:?",
            r"\n\1:\n",
            working,
        )

    lines = [line.strip() for line in working.splitlines() if line.strip()]

    sections: list[tuple[str, str]] = []
    current_heading = "main"
    buffer: list[str] = []

    heading_regex = re.compile(
        r"(?i)^(required qualifications|minimum qualifications|basic qualifications|requirements|"
        r"required skills|must have|responsibilities|what you'll do|what you will do|"
        r"preferred qualifications|preferred skills|nice to have|bonus points|plus|"
        r"not required|not mandatory|optional)\s*:?\s*$"
    )

    for line in lines:
        if heading_regex.match(line):
            if buffer:
                sections.append((current_heading, " ".join(buffer)))
                buffer = []
            current_heading = norm(line).rstrip(":")
        else:
            buffer.append(line)

    if buffer:
        sections.append((current_heading, " ".join(buffer)))

    if not sections:
        sections = [("main", raw)]

    return sections


def is_not_required_section(heading: str, body: str) -> bool:
    h = norm(heading)
    b_start = norm(body[:400])

    negative_markers = [
        "not required",
        "not mandatory",
        "not needed",
        "not necessary",
        "not a requirement",
        "optional not required",
        "optional",
    ]

    return any(marker in h or marker in b_start for marker in negative_markers)


def has_python_core_match(text: str) -> tuple[bool, str]:
    """
    Python core rule:
    - Accept if Python appears anywhere except exclusively in a not-required section.
    - Reject only when Python appears only in not-required / not-mandatory sections.
    """
    t = norm(text)
    if "python" not in t:
        return False, "Python not found"

    sections = split_description_into_sections(text)

    python_in_allowed_section = False
    python_in_not_required_section = False
    allowed_headings_found: list[str] = []
    not_required_headings_found: list[str] = []

    for heading, body in sections:
        if "python" not in norm(body):
            continue

        if is_not_required_section(heading, body):
            python_in_not_required_section = True
            not_required_headings_found.append(heading)
        else:
            python_in_allowed_section = True
            allowed_headings_found.append(heading)

    if python_in_allowed_section:
        unique_headings = ", ".join(sorted(set(allowed_headings_found))) or "main"
        return True, f"Python found in allowed section: {unique_headings}"

    if python_in_not_required_section:
        unique_headings = ", ".join(sorted(set(not_required_headings_found))) or "not required"
        return False, f"Python only found in not-required section: {unique_headings}"

    return True, "Python found in main body"


def evaluate_core_match(text: str) -> tuple[bool, str]:
    t = norm(text)

    python_ok, python_reason = has_python_core_match(text)
    if python_ok:
        return True, python_reason

    if "sql" in t and "dbt" in t:
        return True, "SQL + dbt found"

    bi = contains_any_raw(t, CORE_BI_KEYWORDS)
    if bi:
        return True, f"BI keyword found: {bi}"

    if "python" in t and not python_ok:
        return False, python_reason

    return False, "missing core rule: Python OR SQL+dbt OR Power BI/Tableau"

def normalize_job_type(value: Any) -> str:
    if value is None or pd.isna(value):
        return "unknown"

    t = norm(value)

    if not t or t in {"nan", "none", "null"}:
        return "unknown"

    if "full" in t:
        return "fulltime"
    if "contract" in t:
        return "contract"
    if "part" in t:
        return "parttime"
    if "intern" in t:
        return "internship"
    if "temporary" in t or "temp" in t:
        return "temporary"

    return t



def get_today_in_timezone(timezone_name: str = DEFAULT_DATE_TIMEZONE) -> date:
    """
    "Today" is calculated using this timezone.
    Default is America/Chicago, which handles CST/CDT automatically.
    """
    try:
        tz = ZoneInfo(timezone_name)
    except Exception:
        tz = ZoneInfo(DEFAULT_DATE_TIMEZONE)
    return pd.Timestamp.now(tz=tz).date()


def parse_posted_date_to_date(value: Any, today: date) -> date | None:
    raw = clean_text(value)
    if not raw or norm(raw) in {"nan", "none", "null", "unknown"}:
        return None

    t = norm(raw)

    if any(x in t for x in ["just posted", "just now", "today", "now", "moments ago"]):
        return today

    if "yesterday" in t:
        return today - timedelta(days=1)

    if re.search(r"\b\d+\s*(hour|hours|hr|hrs|minute|minutes|min|mins)\s+ago\b", t):
        return today

    m = re.search(r"\b(\d+)\s*\+?\s*(day|days)\s+ago\b", t)
    if m:
        return today - timedelta(days=int(m.group(1)))

    m = re.search(r"\b(\d+)\s*\+?\s*(week|weeks)\s+ago\b", t)
    if m:
        return today - timedelta(days=int(m.group(1)) * 7)

    try:
        parsed = pd.to_datetime(raw, errors="coerce", utc=False)
        if pd.isna(parsed):
            return None
        if hasattr(parsed, "date"):
            return parsed.date()
        return pd.Timestamp(parsed).date()
    except Exception:
        return None


def passes_posted_date_filter(
    date_posted: Any,
    days_old: int,
    timezone_name: str = DEFAULT_DATE_TIMEZONE,
) -> tuple[bool, str]:
    """
    Calendar-day filtering:
    - days_old = 0 => today only
    - days_old = 1 => today + previous 1 calendar day
    - days_old = 3 => today + previous 3 calendar days
    """
    today = get_today_in_timezone(timezone_name)
    start_date = today - timedelta(days=max(int(days_old), 0))
    posted_date = parse_posted_date_to_date(date_posted, today)

    if posted_date is None:
        return False, f"posted date unknown; allowed range {start_date} to {today} {timezone_name}"

    if posted_date < start_date:
        return False, f"posted date too old: {posted_date}; allowed range {start_date} to {today} {timezone_name}"

    if posted_date > today:
        return False, f"posted date in future: {posted_date}; today is {today} {timezone_name}"

    return True, f"{posted_date}"


def detect_easy_apply_from_row(row: pd.Series) -> str:
    """
    Best-effort Easy Apply detector from JobSpy row metadata.
    Returns TRUE, FALSE, or UNKNOWN.
    """
    true_tokens = {
        "true", "yes", "y", "1", "easy apply", "easily apply",
        "indeed apply", "linkedin easy apply", "quick apply",
        "apply with indeed", "apply now with indeed", "indeed easily apply",
    }
    false_tokens = {
        "false", "no", "n", "0", "external apply", "company site",
        "apply on company site", "apply externally",
    }

    likely_columns = [
        "easy_apply", "is_easy_apply", "has_easy_apply",
        "quick_apply", "is_quick_apply",
        "indeed_apply", "linkedin_easy_apply",
        "apply_type", "application_type", "job_apply_type", "apply_method", "apply with indeed",
    ]

    for col in likely_columns:
        if col in row.index:
            val = row.get(col)
            if pd.isna(val):
                continue

            if isinstance(val, bool):
                return "TRUE" if val else "FALSE"

            txt = norm(val)
            if txt in true_tokens or any(token in txt for token in true_tokens if len(token) > 2):
                return "TRUE"
            if txt in false_tokens or any(token in txt for token in false_tokens if len(token) > 2):
                return "FALSE"

    all_text = " ".join(clean_text(v) for v in row.to_dict().values() if not pd.isna(v))
    all_text_norm = norm(all_text)

    if any(token in all_text_norm for token in [
        "easy apply", "easily apply", "indeed apply", "linkedin easy apply", "quick apply",
        "apply on indeed", "apply with indeed", "apply now with indeed", "indeed easily apply",
    ]):
        return "TRUE"

    if any(token in all_text_norm for token in ["apply on company site", "external apply", "apply externally"]):
        return "FALSE"

    return "UNKNOWN"


def passes_easy_apply_filter(
    record: JobRecord,
    require_easy_apply: bool,
    indeed_verify_mode: str = DEFAULT_INDEED_EASY_APPLY_VERIFY_MODE,
) -> tuple[bool, str]:
    """
    Easy Apply handling.

    Important Indeed limitation:
    JobSpy can search Indeed with easy_apply=True, but the returned dataframe
    often does not include a reliable row-level Easy Apply column. That means
    UNKNOWN does not always mean "not Easy Apply"; it often means "JobSpy did
    not return the flag."

    Modes for Indeed:
    - "JobSpy filter only": trust the request-level easy_apply=True filter when
      row metadata is UNKNOWN. This avoids rejecting real Apply-with-Indeed jobs,
      but may allow some Indeed leakage if JobSpy/Indeed returns bad rows.
    - "Strict metadata only": keep only rows where metadata explicitly says TRUE.
      This avoids leakage but may reject real Apply-with-Indeed jobs when JobSpy
      omits row-level metadata.
    """
    if not require_easy_apply:
        return True, ""

    if record.easy_apply_status == "TRUE":
        return True, "easy apply verified"

    if record.easy_apply_status == "FALSE":
        return False, "not easy apply"

    if record.source == "indeed":
        if indeed_verify_mode == "JobSpy filter only":
            record.easy_apply_status = "ASSUMED_FROM_JOBSPY_EASY_APPLY_FILTER"
            return True, "assumed from JobSpy easy_apply=True search filter"

        return False, "easy apply not verified by row metadata"

    return False, "easy apply not verified"


def record_from_row(row: pd.Series, source: str, search_term: str) -> JobRecord:
    raw_date_posted = clean_text(row.get("date_posted", "") or row.get("interval", ""))

    return JobRecord(
        source=source,
        search_term=search_term,
        title=clean_text(row.get("title", "")),
        company=clean_text(row.get("company", "")),
        location=clean_text(row.get("location", "")),
        date_posted=raw_date_posted,
        job_url=clean_text(row.get("job_url", "") or row.get("job_url_direct", "")),
        description=clean_text(row.get("description", "")),
        is_remote=clean_text(row.get("is_remote", "")),
        job_type=clean_text(row.get("job_type", "")),
        compensation=clean_text(row.get("compensation", "")),
        easy_apply_status=detect_easy_apply_from_row(row),
        raw_date_posted=raw_date_posted,
    )


def extract_year_numbers_from_text(text: str) -> list[int]:
    t = norm(text).replace("\\+", "+").replace("\\-", "-")
    years: list[int] = []

    patterns = [
        r"(\d+)\s*\+\s*years?",
        r"(\d+)\s*-\s*(\d+)\s*years?",
        r"(\d+)\s*to\s*(\d+)\s*years?",
        r"minimum\s+of\s+(\d+)\s+years?",
        r"minimum\s+(\d+)\s+years?",
        r"at\s+least\s+(\d+)\s+years?",
        r"(\d+)\s+years?\s+of\s+experience",
        r"(\d+)\s+yrs?\s+of\s+experience",
        r"(\d+)\s*\+\s*yrs?",
        r"bachelor'?s.{0,80}(\d+)\s+years?",
        r"master'?s.{0,80}(\d+)\s+years?",
    ]

    for pattern in patterns:
        for match in re.finditer(pattern, t):
            for group in match.groups():
                if group and group.isdigit():
                    years.append(int(group))

    return years


def detect_experience_years(text: str) -> list[int]:
    """
    Backward-compatible helper used by PhD logic.
    """
    return extract_year_numbers_from_text(text)


def split_experience_contexts(text: str) -> list[str]:
    """
    Split text into experience contexts while preserving section labels.

    Important fix:
    Required: 3+ years ...
    Preferred: 8+ years ...

    The parser should count 3 as required and ignore 8 as preferred.
    """
    cleaned = clean_text(text).replace("\\+", "+").replace("\\-", "-")

    # Normalize labels so they become their own context markers.
    labeled = re.sub(
        r"(?i)\b(required|requirements|minimum qualifications|basic qualifications|preferred|preferred qualifications|nice to have|bonus|plus)\s*:",
        r"@@SECTION:\1@@ ",
        cleaned,
    )

    parts: list[str] = []
    current_label = ""

    for chunk in re.split(r"(@@SECTION:[^@]+@@)", labeled):
        chunk = chunk.strip()
        if not chunk:
            continue

        if chunk.startswith("@@SECTION:") and chunk.endswith("@@"):
            current_label = chunk.replace("@@SECTION:", "").replace("@@", "").strip()
            continue

        # Split normal text into sentence-ish pieces, but prepend active section label.
        sentences = re.split(r"(?<=[.;])\s+|\n+", chunk)
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            if current_label:
                parts.append(f"{current_label}: {sentence}")
            else:
                parts.append(sentence)

    return [p.strip() for p in parts if p.strip()]

def is_ignored_experience_context(context: str) -> bool:
    c = norm(context)

    ignored_markers = [
        "preferred",
        "nice to have",
        "bonus",
        "plus",
        "company has",
        "team has",
        "we have",
        "our company has",
        "founded",
        "serving",
        "combined experience",
        "industry experience",
    ]

    return any(marker in c for marker in ignored_markers)


def is_candidate_requirement_context(context: str) -> bool:
    c = norm(context)

    requirement_markers = [
        "required",
        "requirement",
        "requirements",
        "minimum",
        "must have",
        "must-have",
        "at least",
        "looking for",
        "candidate",
        "you have",
        "you bring",
        "qualifications",
        "experience with",
        "years of experience",
        "yrs of experience",
        "bachelor",
        "master",
    ]

    return any(marker in c for marker in requirement_markers)


def detect_required_experience_years(text: str) -> list[int]:
    """
    Detect candidate-required experience only.

    Fixes:
    - Required 3 years + Preferred 8 years => use 3, not 8.
    - Company has 10 years experience => ignore 10.
    """
    contexts = split_experience_contexts(text)
    required_years: list[int] = []
    fallback_years: list[int] = []

    for context in contexts:
        years = extract_year_numbers_from_text(context)
        if not years:
            continue

        if is_ignored_experience_context(context):
            continue

        if is_candidate_requirement_context(context):
            required_years.extend(years)
        else:
            fallback_years.extend(years)

    if required_years:
        return required_years

    # If no requirement context exists, use fallback non-ignored years.
    return fallback_years


def passes_experience_filter(text: str, max_years: int, exclude_unknown: bool) -> tuple[bool, str]:
    years = detect_required_experience_years(text)

    if not years:
        if exclude_unknown:
            return False, "experience years unknown"
        return True, "unknown"

    highest = max(years)
    if highest > max_years:
        return False, f"requires {highest}+ years"

    return True, ", ".join(str(y) for y in sorted(set(years)))

def is_phd_restricted(description: str) -> tuple[bool, str]:
    d = norm(description)
    has_phd = bool(re.search(r"\bph\.?d\.?\b|\bdoctorate\b", d))
    if not has_phd:
        return False, ""

    years = detect_experience_years(description)
    if years and max(years) < 4:
        return False, "PhD mentioned but experience < 4 years"

    if not years:
        return True, "PhD mentioned; experience requirement unknown"

    return True, f"PhD mentioned with {max(years)} years requirement"


def is_excluded_location(location: str, excluded_location_keywords: list[str]) -> tuple[bool, str]:
    """
    Safer DMV location filter.

    Reject:
    - Washington, DC
    - Arlington, VA
    - Remote in VA only
    - VA only
    - Based in MD / Located in DC

    Do not reject:
    - Sunnyvale, CA
    - Seattle, WA
    - Washington State
    """
    loc = f" {norm(location)} "

    remote_state_patterns = [
        (r"\bremote\s+in\s+va\b", "remote in VA"),
        (r"\bremote\s+from\s+va\b", "remote from VA"),
        (r"\bva\s+only\b", "VA only"),
        (r"\bbased\s+in\s+va\b", "based in VA"),
        (r"\blocated\s+in\s+va\b", "located in VA"),
        (r"\bmust\s+reside\s+in\s+va\b", "must reside in VA"),
        (r"\bremote\s+in\s+md\b", "remote in MD"),
        (r"\bremote\s+from\s+md\b", "remote from MD"),
        (r"\bmd\s+only\b", "MD only"),
        (r"\bbased\s+in\s+md\b", "based in MD"),
        (r"\blocated\s+in\s+md\b", "located in MD"),
        (r"\bmust\s+reside\s+in\s+md\b", "must reside in MD"),
        (r"\bremote\s+in\s+dc\b", "remote in DC"),
        (r"\bdc\s+only\b", "DC only"),
        (r"\bbased\s+in\s+dc\b", "based in DC"),
        (r"\blocated\s+in\s+dc\b", "located in DC"),
    ]

    for pattern, reason in remote_state_patterns:
        if re.search(pattern, loc):
            return True, f"excluded location: {reason}"

    for keyword in excluded_location_keywords:
        k = norm(keyword)
        if not k:
            continue

        # State abbreviations must be comma-delimited.
        if k in {", va", ", md", ", dc"}:
            if re.search(rf"{re.escape(k)}\b", loc):
                return True, f"excluded location: {keyword}"
            continue

        # Do not reject Washington State as Washington DC.
        if k in {"washington dc", "washington, dc"}:
            if "washington state" in loc:
                continue

        if k in loc:
            return True, f"excluded location: {keyword}"

    return False, ""

def contains_title_exclude_phrase(title: str, title_exclude_keywords: list[str]) -> str:
    t = norm(title)

    for keyword in title_exclude_keywords:
        k = norm(keyword)
        if not k:
            continue

        if " " in k:
            if k in t:
                return keyword
            continue

        if re.search(rf"\b{re.escape(k)}\b", t):
            return keyword

    return ""


def is_csharp_dotnet_without_python(text: str) -> tuple[bool, str]:
    """
    Reject C#/.NET roles only when Python is not present.
    Keep if Python is also present.
    """
    t = norm(text)
    has_python = bool(re.search(r"\bpython\b", t))

    dotnet_patterns = [
        r"c#",
        r"\bc\s*sharp\b",
        r"\bc-sharp\b",
        r"\.net\b",
        r"\bdotnet\b",
        r"\basp\.net\b",
        r"\bvb\.net\b",
        r"\bblazor\b",
    ]

    for pattern in dotnet_patterns:
        if re.search(pattern, t):
            if not has_python:
                return True, "C#/.NET without Python"
            return False, ""

    return False, ""

def filter_records(
    records: list[JobRecord],
    min_strong_keyword_hits: int,
    allowed_job_types: list[str],
    strong_keywords: list[str],
    exclude_companies: list[str],
    exclude_job_keywords: list[str],
    title_exclude_keywords: list[str],
    description_exclude_keywords: list[str],
    exclude_visa_keywords: list[str],
    exclude_clearance_keywords: list[str],
    allow_sponsorship_keywords: list[str],
    excluded_location_keywords: list[str],
    max_experience_years: int,
    exclude_unknown_experience: bool,
    max_age_days: int,
    date_timezone: str,
    require_easy_apply: bool,
    indeed_verify_mode: str = DEFAULT_INDEED_EASY_APPLY_VERIFY_MODE,
) -> tuple[list[JobRecord], list[JobRecord]]:
    kept: list[JobRecord] = []
    rejected: list[JobRecord] = []
    seen = set()

    # Only fulltime and/or contract are possible in UI.
    allowed_job_types_norm = {normalize_job_type(x) for x in allowed_job_types}

    for record in records:
        combined = " ".join([
            record.title,
            record.company,
            record.location,
            record.description,
            record.job_type,
            record.compensation,
        ])

        # Use this for skill/core matching.
        # Do NOT include company/location/job_type here because they can create false positives.
        # Example: company name contains "Python" but the JD says Python is not required.
        match_text = " ".join([
            record.title,
            record.description,
        ])

        if record.job_url:
            key = ("url", norm(record.job_url))
        else:
            key = ("title_company", norm(record.title), norm(record.company))

        if key in seen:
            record.rejection_reason = "duplicate"
            rejected.append(record)
            continue
        seen.add(key)

        date_ok, date_reason = passes_posted_date_filter(record.date_posted, max_age_days, date_timezone)
        record.date_posted = date_reason if date_ok else clean_text(record.date_posted)
        if not date_ok:
            record.rejection_reason = date_reason
            rejected.append(record)
            continue

        loc_bad, loc_reason = is_excluded_location(record.location, excluded_location_keywords)
        if loc_bad:
            record.rejection_reason = loc_reason
            rejected.append(record)
            continue

        job_type_norm = normalize_job_type(record.job_type)

        # Important: unknown is allowed because JobSpy often does not return job_type.
        # But part-time/internship/etc are rejected if detected.
        if allowed_job_types_norm and job_type_norm != "unknown" and job_type_norm not in allowed_job_types_norm:
            record.rejection_reason = f"excluded job type: {record.job_type}"
            rejected.append(record)
            continue

        blocked_company = contains_any_raw(record.company, exclude_companies)
        if blocked_company:
            record.rejection_reason = f"excluded company: {blocked_company}"
            rejected.append(record)
            continue

        title_bad = contains_title_exclude_phrase(record.title, title_exclude_keywords)
        if title_bad:
            record.rejection_reason = f"title excluded keyword: {title_bad}"
            rejected.append(record)
            continue

        bad_role = contains_any_raw(combined, exclude_job_keywords)
        if bad_role:
            record.rejection_reason = f"excluded role keyword: {bad_role}"
            rejected.append(record)
            continue

        desc_bad = contains_any_raw(record.description, description_exclude_keywords)
        if desc_bad:
            record.rejection_reason = f"description excluded keyword: {desc_bad}"
            rejected.append(record)
            continue

        dotnet_bad, dotnet_reason = is_csharp_dotnet_without_python(match_text)
        if dotnet_bad:
            record.rejection_reason = dotnet_reason
            rejected.append(record)
            continue

        phd_bad, phd_reason = is_phd_restricted(record.description)
        if phd_bad:
            record.rejection_reason = phd_reason
            rejected.append(record)
            continue

        exp_ok, exp_reason = passes_experience_filter(combined, max_experience_years, exclude_unknown_experience)
        record.experience_years_detected = exp_reason
        if not exp_ok:
            record.rejection_reason = exp_reason
            rejected.append(record)
            continue

        sponsorship_status, sponsorship_reason = classify_sponsorship(
            combined,
            allow_sponsorship_keywords,
            exclude_visa_keywords,
            exclude_clearance_keywords,
        )
        record.sponsorship_status = sponsorship_status
        record.sponsorship_reason = sponsorship_reason

        if sponsorship_status == "REJECTED":
            record.rejection_reason = sponsorship_reason
            rejected.append(record)
            continue

        strong_found = found_keywords(match_text, strong_keywords)
        record.strong_keyword_hits = len(strong_found)
        record.strong_keywords_found = ", ".join(strong_found[:30])

        if record.strong_keyword_hits < min_strong_keyword_hits:
            record.rejection_reason = f"strong keyword hits too low: {record.strong_keyword_hits}"
            rejected.append(record)
            continue

        core_ok, core_reason = evaluate_core_match(match_text)

        if core_ok:
            easy_ok, easy_reason = passes_easy_apply_filter(
                record,
                require_easy_apply,
                indeed_verify_mode,
            )
            if not easy_ok:
                record.rejection_reason = easy_reason
                rejected.append(record)
                continue

            kept.append(record)
            continue

        record.rejection_reason = core_reason
        rejected.append(record)
        continue

    return kept, rejected


def records_to_df(records: list[JobRecord]) -> pd.DataFrame:
    df = pd.DataFrame([asdict(r) for r in records])

    preferred_cols = [
        "source",
        "search_term",
        "title",
        "company",
        "location",
        "date_posted",
        "job_type",
        "easy_apply_status",
        "experience_years_detected",
        "job_url",
        "strong_keyword_hits",
        "strong_keywords_found",
        "sponsorship_status",
        "sponsorship_reason",
        "is_remote",
        "rejection_reason",
        "description",
    ]

    if not df.empty:
        df = df[[c for c in preferred_cols if c in df.columns]]

    return df




@st.cache_data(show_spinner=False, ttl=3600)
def fetch_linkedin_public_description(job_url: str) -> dict[str, str]:
    """
    Fetch public LinkedIn job page text without browser automation.
    This is used only as a fallback when JobSpy returns empty description.
    """
    if not job_url:
        return {"description": "", "job_type": ""}

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        response = requests.get(job_url, headers=headers, timeout=15)
    except Exception:
        return {"description": "", "job_type": ""}

    if response.status_code != 200 or not response.text:
        return {"description": "", "job_type": ""}

    soup = BeautifulSoup(response.text, "html.parser")

    # Remove noisy elements.
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = clean_text(soup.get_text(" "))

    # Best effort extraction of employment type from public page text.
    job_type = ""
    lower = text.lower()
    if "employment type full-time" in lower or " full-time " in lower:
        job_type = "Full-time"
    elif "employment type contract" in lower or " contract " in lower:
        job_type = "Contract"
    elif "employment type part-time" in lower or " part-time " in lower:
        job_type = "Part-time"
    elif "employment type internship" in lower or " internship " in lower:
        job_type = "Internship"

    return {"description": text, "job_type": job_type}


def enrich_linkedin_records_from_url(records: list[JobRecord], enabled: bool) -> list[JobRecord]:
    if not enabled:
        return records

    enriched: list[JobRecord] = []
    progress = st.progress(0)
    status = st.empty()

    total = len(records)

    for idx, record in enumerate(records, start=1):
        needs_description = not clean_text(record.description)
        needs_job_type = not clean_text(record.job_type)

        if record.source == "linkedin" and record.job_url and (needs_description or needs_job_type):
            status.write(f"Enriching LinkedIn job page {idx}/{total}: {record.title}")
            extra = fetch_linkedin_public_description(record.job_url)

            if needs_description and extra.get("description"):
                record.description = extra["description"]

            if needs_job_type and extra.get("job_type"):
                record.job_type = extra["job_type"]

        enriched.append(record)
        if total:
            progress.progress(idx / total)

    status.empty()
    return enriched

def make_dedupe_key(record: JobRecord) -> tuple:
    """
    Primary dedupe: job_url.
    Fallback dedupe: title + company.
    Location is intentionally NOT included because same job can appear under many locations.
    """
    if clean_text(record.job_url):
        return ("url", norm(record.job_url))

    return ("title_company", norm(record.title), norm(record.company))


def scrape_source(
    source: str,
    search_terms: list[str],
    location: str,
    results_wanted: int,
    easy_apply: bool,
    fetch_description: bool,
    enrich_linkedin_from_url: bool,
    min_strong_keyword_hits: int,
    allowed_job_types: list[str],
    strong_keywords: list[str],
    exclude_companies: list[str],
    exclude_job_keywords: list[str],
    title_exclude_keywords: list[str],
    description_exclude_keywords: list[str],
    exclude_visa_keywords: list[str],
    exclude_clearance_keywords: list[str],
    allow_sponsorship_keywords: list[str],
    excluded_location_keywords: list[str],
    max_experience_years: int,
    exclude_unknown_experience: bool,
    max_age_days: int,
    date_timezone: str,
    indeed_verify_mode: str = DEFAULT_INDEED_EASY_APPLY_VERIFY_MODE,
) -> tuple[list[JobRecord], list[JobRecord], int]:
    """
    RESULTS_WANTED means filtered jobs wanted.

    Important duplicate fix:
    - Do NOT repeatedly call the same search term with the same params.
    - Each search term is fetched once.
    - Raw jobs are deduped before filtering.
    - Accepted and rejected outputs are deduped by URL first, then title+company.
    """

    if scrape_jobs is None:
        raise RuntimeError("python-jobspy is not installed. Add python-jobspy to requirements.txt.")

    all_kept: list[JobRecord] = []
    all_rejected: list[JobRecord] = []

    seen_raw_keys: set[tuple] = set()
    seen_kept_keys: set[tuple] = set()
    seen_rejected_keys: set[tuple] = set()

    progress = st.progress(0)
    status = st.empty()

    total_terms = len(search_terms)
    raw_fetch_total = 0
    unique_raw_total = 0

    # Fetch enough raw jobs per term, but fetch each term only ONCE.
    # Example: if target is 50 filtered jobs, ask JobSpy for up to 100 raw jobs for each term.
    raw_per_term = min(MAX_RAW_FETCH_LIMIT, max(results_wanted * 2, RAW_BATCH_SIZE))

    for term_index, term in enumerate(search_terms, start=1):
        if len(all_kept) >= results_wanted:
            break

        if raw_fetch_total >= MAX_RAW_FETCH_LIMIT:
            break

        current_batch_size = min(raw_per_term, MAX_RAW_FETCH_LIMIT - raw_fetch_total)

        status.write(
            f"Searching {source.title()}: `{term}` ({term_index}/{total_terms}) | "
            f"Filtered={len(all_kept)}/{results_wanted} | "
            f"Raw fetched={raw_fetch_total} | Unique raw={unique_raw_total}"
        )

        params: dict[str, Any] = {
            "site_name": [source],
            "search_term": term,
            "location": location,
            "results_wanted": current_batch_size,
            "verbose": 1,
            # Request-level date narrowing. Final app-level calendar filtering is the source of truth.
            "hours_old": max(24, (int(max_age_days) + 1) * 24),
        }

        if easy_apply:
            params["easy_apply"] = True

        if source == "linkedin" and fetch_description:
            params["linkedin_fetch_description"] = True

        if source == "indeed":
            params["country_indeed"] = "USA"

        try:
            df = scrape_jobs(**params)
        except Exception as exc:
            st.warning(f"{source.title()} failed for '{term}': {exc}")
            df = pd.DataFrame()

        if df is None or df.empty:
            progress.progress(term_index / total_terms)
            continue

        raw_fetch_total += len(df)

        batch_records: list[JobRecord] = []

        for _, row in df.iterrows():
            record = record_from_row(row, source, term)
            key = make_dedupe_key(record)

            # Raw dedupe before enrichment/filtering.
            if key in seen_raw_keys:
                continue

            seen_raw_keys.add(key)
            batch_records.append(record)

        unique_raw_total += len(batch_records)

        if not batch_records:
            progress.progress(term_index / total_terms)
            continue

        batch_records = enrich_linkedin_records_from_url(
            batch_records,
            enabled=(source == "linkedin" and enrich_linkedin_from_url),
        )

        kept, rejected = filter_records(
            records=batch_records,
            min_strong_keyword_hits=min_strong_keyword_hits,
            allowed_job_types=allowed_job_types,
            strong_keywords=strong_keywords,
            exclude_companies=exclude_companies,
            exclude_job_keywords=exclude_job_keywords,
            title_exclude_keywords=title_exclude_keywords,
            description_exclude_keywords=description_exclude_keywords,
            exclude_visa_keywords=exclude_visa_keywords,
            exclude_clearance_keywords=exclude_clearance_keywords,
            allow_sponsorship_keywords=allow_sponsorship_keywords,
            excluded_location_keywords=excluded_location_keywords,
            max_experience_years=max_experience_years,
            exclude_unknown_experience=exclude_unknown_experience,
            max_age_days=max_age_days,
            date_timezone=date_timezone,
            require_easy_apply=easy_apply,
            indeed_verify_mode=indeed_verify_mode,
        )

        # Final accepted dedupe.
        for record in kept:
            key = make_dedupe_key(record)

            if key in seen_kept_keys:
                continue

            seen_kept_keys.add(key)
            all_kept.append(record)

            if len(all_kept) >= results_wanted:
                break

        # Rejected dedupe too, so debug CSV does not explode with repeats.
        for record in rejected:
            key = make_dedupe_key(record)

            # If it was accepted already, do not add to rejected debug.
            if key in seen_kept_keys:
                continue

            if key in seen_rejected_keys:
                continue

            seen_rejected_keys.add(key)
            all_rejected.append(record)

        progress.progress(min(term_index / total_terms, 1.0))

    status.write(
        f"{source.title()} completed | "
        f"Filtered={len(all_kept)} | "
        f"Raw fetched={raw_fetch_total} | "
        f"Unique raw={unique_raw_total} | "
        f"Rejected unique={len(all_rejected)}"
    )

    return all_kept[:results_wanted], all_rejected, raw_fetch_total

def make_sidebar_config() -> dict[str, Any]:
    with st.sidebar:
        st.header("Global Filters")

        custom_terms_raw = st.text_area(
            "Add custom search terms, one per line or comma-separated",
            value="",
            height=100,
            key="global_custom_terms",
        )
        custom_terms = normalize_custom_terms(custom_terms_raw)

        # Fix: custom terms are added to options AND selected by default.
        search_options = list(dict.fromkeys(DEFAULT_SEARCH_TERMS + custom_terms))
        default_selected = list(dict.fromkeys(DEFAULT_SELECTED_SEARCH_TERMS + custom_terms))

        search_terms = st.multiselect(
            "SEARCH_TERMS",
            options=search_options,
            default=default_selected,
            help="All default terms are selected. Custom terms appear here automatically after you type them above.",
            key="global_search_terms",
        )

        location = st.text_input("Location", value=DEFAULT_LOCATION, key="global_location")

        results_wanted = st.number_input(
            "RESULTS_WANTED",
            min_value=1,
            max_value=MAX_FINAL_RESULTS_LIMIT,
            value=DEFAULT_RESULTS_WANTED,
            step=5,
            help="Maximum final filtered jobs to output. Hard max is 5000.",
            key="global_results_wanted",
        )

        max_age_days = st.number_input(
            "DAYS_OLD",
            min_value=0,
            max_value=30,
            value=DEFAULT_MAX_AGE_DAYS,
            step=1,
            help="0 = today only. 1 = today and previous 1 calendar day. Uses America/Chicago by default.",
            key="global_max_age_days",
        )

        date_timezone = st.text_input(
            "Date timezone",
            value=DEFAULT_DATE_TIMEZONE,
            help="Today is calculated using this timezone. America/Chicago handles CST/CDT automatically.",
            key="global_date_timezone",
        )

        remote_search_only = st.selectbox(
            "REMOTE_SEARCH_ONLY",
            options=[False, True],
            index=0,
            key="global_remote_search_only",
        )

        linkedin_easy_apply = st.selectbox(
            "LinkedIn easy_apply",
            options=[True, False],
            index=0,
            key="global_linkedin_easy_apply",
        )

        indeed_easy_apply = st.selectbox(
            "Indeed easy_apply",
            options=[True, False],
            index=0,
            key="global_indeed_easy_apply",
        )

        indeed_verify_mode = st.selectbox(
            "Indeed Easy Apply verification mode",
            options=["JobSpy filter only", "Strict metadata only"],
            index=0,
            help=(
                "JobSpy filter only: trusts Indeed easy_apply=True when row metadata is missing. "
                "Strict metadata only: rejects UNKNOWN rows; cleaner but may reject real Apply-with-Indeed jobs."
            ),
            key="global_indeed_verify_mode",
        )

        fetch_description = st.selectbox(
            "FETCH_DESCRIPTION",
            options=[False, True],
            index=0,
            help="Currently used for LinkedIn only. Slower but improves visa/clearance/experience filtering.",
            key="global_fetch_description",
        )

        enrich_linkedin_from_url = st.selectbox(
            "ENRICH_LINKEDIN_FROM_URL",
            options=[True, False],
            index=0,
            help="When LinkedIn descriptions are empty from JobSpy, fetch the public LinkedIn job URL text and filter using that content.",
            key="global_enrich_linkedin_from_url",
        )

        job_type_choice = st.radio(
            "Allowed job type",
            options=["Full-time or Contract", "Full-time only", "Contract only", "No Preference"],
            index=0,
            key="global_job_type_choice",
        )

        if job_type_choice == "Full-time only":
            allowed_job_types = ["fulltime"]
        elif job_type_choice == "Contract only":
            allowed_job_types = ["contract"]
        elif job_type_choice == "No Preference":
            allowed_job_types = []
        else: # Full-Time or Contract
            allowed_job_types = ["fulltime", "contract"]

        min_strong_keyword_hits = st.number_input(
            "MIN_STRONG_KEYWORD_HITS",
            min_value=1,
            max_value=20,
            value=DEFAULT_MIN_STRONG_KEYWORD_HITS,
            step=1,
            key="global_min_strong_keyword_hits",
        )

        max_experience_years = st.number_input(
            "Maximum required experience years",
            min_value=0,
            max_value=20,
            value=DEFAULT_MAX_EXPERIENCE_YEARS,
            step=1,
            help="Rejects jobs when detected required years are greater than this.",
            key="global_max_experience_years",
        )

        exclude_unknown_experience = st.selectbox(
            "Reject jobs when experience years are unknown?",
            options=[False, True],
            index=0,
            key="global_exclude_unknown_experience",
        )

    with st.expander("Advanced keyword filters", expanded=False):
        strong_keywords_text = st.text_area(
            "Strong keywords, one per line",
            value="\n".join(STRONG_KEYWORDS_DEFAULT),
            height=220,
            key="global_strong_keywords",
        )
        exclude_companies_text = st.text_area(
            "Exclude companies, one per line",
            value="\n".join(EXCLUDE_COMPANIES_DEFAULT),
            height=120,
            key="global_exclude_companies",
        )
        exclude_job_keywords_text = st.text_area(
            "Exclude job keywords, one per line",
            value="\n".join(EXCLUDE_JOB_KEYWORDS_DEFAULT),
            height=160,
            key="global_exclude_job_keywords",
        )
        title_exclude_keywords_text = st.text_area(
            "Title-only exclude keywords, one per line",
            value="\n".join(TITLE_EXCLUDE_KEYWORDS_DEFAULT),
            height=100,
            key="global_title_exclude_keywords",
        )
        description_exclude_keywords_text = st.text_area(
            "Description-only exclude keywords, one per line",
            value="\n".join(DESCRIPTION_EXCLUDE_KEYWORDS_DEFAULT),
            height=100,
            key="global_description_exclude_keywords",
        )
        excluded_location_keywords_text = st.text_area(
            "Excluded location keywords, one per line",
            value="\n".join(EXCLUDED_LOCATION_KEYWORDS_DEFAULT),
            height=160,
            key="global_excluded_locations",
        )
        exclude_visa_text = st.text_area(
            "Exclude visa/sponsorship phrases, one per line",
            value="\n".join(EXCLUDE_VISA_KEYWORDS_DEFAULT),
            height=160,
            key="global_exclude_visa",
        )
        exclude_clearance_text = st.text_area(
            "Exclude clearance/citizenship phrases, one per line",
            value="\n".join(EXCLUDE_CLEARANCE_KEYWORDS_DEFAULT),
            height=160,
            key="global_exclude_clearance",
        )
        allow_sponsorship_text = st.text_area(
            "Positive sponsorship phrases, one per line",
            value="\n".join(ALLOW_SPONSORSHIP_KEYWORDS_DEFAULT),
            height=120,
            key="global_allow_sponsorship",
        )

    return {
        "search_terms": search_terms,
        "location": location,
        "results_wanted": int(results_wanted),
        "max_age_days": int(max_age_days),
        "date_timezone": date_timezone,
        "remote_search_only": bool(remote_search_only),
        "linkedin_easy_apply": bool(linkedin_easy_apply),
        "indeed_easy_apply": bool(indeed_easy_apply),
        "indeed_verify_mode": indeed_verify_mode,
        "fetch_description": bool(fetch_description),
        "enrich_linkedin_from_url": bool(enrich_linkedin_from_url),
        "allowed_job_types": allowed_job_types,
        "min_strong_keyword_hits": int(min_strong_keyword_hits),
        "max_experience_years": int(max_experience_years),
        "exclude_unknown_experience": bool(exclude_unknown_experience),
        "strong_keywords": split_lines(strong_keywords_text),
        "exclude_companies": split_lines(exclude_companies_text),
        "exclude_job_keywords": split_lines(exclude_job_keywords_text),
        "title_exclude_keywords": split_lines(title_exclude_keywords_text),
        "description_exclude_keywords": split_lines(description_exclude_keywords_text),
        "excluded_location_keywords": split_lines(excluded_location_keywords_text),
        "exclude_visa_keywords": split_lines(exclude_visa_text),
        "exclude_clearance_keywords": split_lines(exclude_clearance_text),
        "allow_sponsorship_keywords": split_lines(allow_sponsorship_text),
    }


def run_source_tab(source: str, config: dict[str, Any]):
    source_title = source.title()
    st.subheader(f"{source_title} Easy Apply Filtered Jobs")

    st.markdown(
        """
        **Match strategy**

        Keep job if:

        1. Job type is **Full-time only**, **Contract only**, or **either** or **No Preference**, based on your global selection.
        2. Has **Python** OR has **SQL + dbt** OR has **Power BI/Tableau**.
        3. No high-keyword override is used; keyword hits are shown only as a score.
        4. Has at least the selected number of strong keyword hits.
        5. Required experience detected is **5 years or less** by default.
        6. Posted date must be within the selected DAYS_OLD calendar window.
        7. If Easy Apply is selected, LinkedIn must verify metadata. Indeed has two modes: trust JobSpy's easy_apply=True filter, or strict metadata-only verification.
        8. Does not contain visa, clearance, US-citizen-only, GC-only, excluded location, or excluded role phrases.
        """
    )

    if config["remote_search_only"]:
        st.info("REMOTE_SEARCH_ONLY=True selected. For JobSpy, use location='Remote' or keep 'United States' depending on testing.")

    if not config["search_terms"]:
        st.error("Please select or add at least one search term.")
        return

    st.write("Final search terms:", config["search_terms"])

    easy_apply = config["linkedin_easy_apply"] if source == "linkedin" else config["indeed_easy_apply"]

    if st.button(f"Run {source_title} Search", type="primary", key=f"{source}_run_button_v7"):
        kept, rejected, raw_fetch_total = scrape_source(
            source=source,
            search_terms=config["search_terms"],
            location=config["location"],
            results_wanted=config["results_wanted"],
            easy_apply=easy_apply,
            fetch_description=config["fetch_description"],
            enrich_linkedin_from_url=config["enrich_linkedin_from_url"],
            min_strong_keyword_hits=config["min_strong_keyword_hits"],
            allowed_job_types=config["allowed_job_types"],
            strong_keywords=config["strong_keywords"],
            exclude_companies=config["exclude_companies"],
            exclude_job_keywords=config["exclude_job_keywords"],
            title_exclude_keywords=config["title_exclude_keywords"],
            description_exclude_keywords=config["description_exclude_keywords"],
            exclude_visa_keywords=config["exclude_visa_keywords"],
            exclude_clearance_keywords=config["exclude_clearance_keywords"],
            allow_sponsorship_keywords=config["allow_sponsorship_keywords"],
            excluded_location_keywords=config["excluded_location_keywords"],
            max_experience_years=config["max_experience_years"],
            exclude_unknown_experience=config["exclude_unknown_experience"],
            max_age_days=config["max_age_days"],
            date_timezone=config["date_timezone"],
            indeed_verify_mode=config["indeed_verify_mode"],
        )

        filtered_df = records_to_df(kept)
        rejected_df = records_to_df(rejected)

        st.success(f"{source_title}: {len(filtered_df)} filtered jobs found. Raw jobs fetched: {raw_fetch_total}. Rejected: {len(rejected_df)}")

        if not filtered_df.empty:
            st.dataframe(filtered_df.drop(columns=["description"], errors="ignore"), use_container_width=True)

            csv_bytes = filtered_df.to_csv(index=False, quoting=csv.QUOTE_NONNUMERIC).encode("utf-8")
            st.download_button(
                label=f"Download {source_title} Filtered CSV",
                data=csv_bytes,
                file_name=f"{source}_easy_apply_filtered.csv",
                mime="text/csv",
                key=f"{source}_download_filtered_v7",
            )
        else:
            st.warning("No filtered jobs found. Try reducing MIN_STRONG_KEYWORD_HITS, raising max experience years, or enabling FETCH_DESCRIPTION.")

        with st.expander("Rejected debug preview"):
            if not rejected_df.empty:
                st.dataframe(rejected_df.drop(columns=["description"], errors="ignore"), use_container_width=True)
                rejected_csv = rejected_df.to_csv(index=False, quoting=csv.QUOTE_NONNUMERIC).encode("utf-8")
                st.download_button(
                    label=f"Download {source_title} Rejected Debug CSV",
                    data=rejected_csv,
                    file_name=f"{source}_rejected_debug.csv",
                    mime="text/csv",
                    key=f"{source}_download_rejected_v7",
                )


def main():
    # Streamlit page_icon support for SVG varies by environment.
    # If it does not render, the header logo still works.
    page_icon = LOGO_PATH if Path(LOGO_PATH).exists() else "💼"
    st.set_page_config(page_title=APP_TITLE, page_icon=page_icon, layout="wide")

    render_header()

    if scrape_jobs is None:
        st.error("python-jobspy is not installed. Install dependencies from requirements.txt.")
        st.stop()

    config = make_sidebar_config()

    tab_linkedin, tab_indeed = st.tabs(["LinkedIn", "Indeed"])

    with tab_linkedin:
        run_source_tab("linkedin", config)

    with tab_indeed:
        run_source_tab("indeed", config)


if __name__ == "__main__":
    main()

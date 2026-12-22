"""
Skill extraction from job titles and descriptions.

Unambiguous names match case-insensitively. Names that are also ordinary words
("Go", "R", "Spring", "Glue") must be written with their usual casing and have
technical context nearby.
"""
import re
from typing import Any, Dict, List, Optional

# canonical name -> spellings that identify it on their own
_SIMPLE = (
    "Azure", "Terraform", "Docker", "Linux", "CloudFormation", "Ansible", "CI/CD",
    "GitHub Actions", "GitLab", "PySpark", "Apache Iceberg", "Delta Lake", "Apache Flink",
    "Airflow", "dbt", "Hadoop", "Snowflake", "Databricks", "BigQuery", "MySQL", "MongoDB",
    "Cassandra", "DynamoDB", "Redis", "Elasticsearch", "SQL Server", "Python", "SQL",
    "Scala", "Java", "C++", "TypeScript", "JavaScript", "Bash", "Pandas", "NumPy",
    "PyTorch", "TensorFlow", "MLflow", "Tableau", "Power BI", "Looker", "Data Modeling",
    "ETL", "ELT", "Data Lakehouse", "Data Governance", "Data Warehousing", "Data Pipeline",
)
ALIASES: Dict[str, tuple] = {
    **{name: (name,) for name in _SIMPLE},
    "AWS": ("AWS", "Amazon Web Services"),
    "GCP": ("GCP", "Google Cloud"),
    "Kubernetes": ("Kubernetes", "k8s"),
    "PostgreSQL": ("PostgreSQL", "Postgres"),
    "Apache Kafka": ("Apache Kafka", "Kafka"),
    "Apache Spark": ("Apache Spark",),
    "Amazon Athena": ("Amazon Athena", "AWS Athena"),
    "Amazon Redshift": ("Amazon Redshift", "Redshift"),
    "Amazon S3": ("Amazon S3", "S3"),
    "Glue": ("AWS Glue",),
    "EMR": ("AWS EMR", "Amazon EMR"),
    "Hive": ("Apache Hive",),
    "Go": ("Golang",),
    "React": ("React.js", "ReactJS", "React Native"),
    "Spring": ("Spring Boot", "Spring Framework"),
    "Scikit-Learn": ("Scikit-Learn", "scikit learn", "sklearn"),
    "Shell": ("shell scripting", "shell script"),
}

# canonical name -> (exact-case pattern, words that make the technical sense likely)
_AMBIGUOUS = {
    "Go": (r"Go(?!-|\s+(?:to|above|live|ahead|beyond|the)\b)", r"programming|language|backend|written in|microservices"),
    "R": (r"R(?![&'.-])", r"programming|statistic\w*|tidyverse|RStudio"),
    "C": (r"(?<!Series )(?<!Grade )(?<!Vitamin )C(?![+#&'.-])", r"programming|firmware|embedded"),
    "Rust": (r"Rust", r"programming|language|systems|written in"),
    "Shell": (r"Shell", r"script\w*|unix"),
    "Apache Spark": (r"Spark", r"jobs?|cluster|streaming|data"),
    "EMR": (r"EMR", r"spark|cluster|hadoop"),
    "Glue": (r"Glue", r"catalog\w*|crawler|data|ETL"),
    "Hive": (r"Hive", r"hadoop|metastore|warehouse"),
    "Amazon Athena": (r"Athena", r"query|queries"),
    "Oracle": (r"Oracle", r"database|DBA|PL/SQL"),
    "Spring": (r"Spring", r"java|framework|microservices"),
    "React": (r"React", r"front-?end|redux|web app\w*|UI"),
}

TECH_SKILLS = set(ALIASES) | set(_AMBIGUOUS)

_BEFORE, _AFTER = r"(?<![A-Za-z0-9_])", r"(?![A-Za-z0-9_])"
_PATTERNS = {
    skill: re.compile(_BEFORE + "(?:" + "|".join(re.escape(s) for s in spellings) + ")" + _AFTER, re.IGNORECASE)
    for skill, spellings in ALIASES.items()
}
_AMBIGUOUS_PATTERNS = {
    skill: (re.compile(_BEFORE + "(?:" + pattern + ")" + _AFTER),
            re.compile(_BEFORE + "(?:" + cues + ")" + _AFTER, re.IGNORECASE))
    for skill, (pattern, cues) in _AMBIGUOUS.items()
}
# Plain substring checks are far cheaper than a regex search, so do them first
_NEEDLES = {skill: tuple(s.lower() for s in spellings) for skill, spellings in ALIASES.items()}
_LITERALS = {
    "Go": "Go", "R": "R", "C": "C", "Rust": "Rust", "Shell": "Shell", "Apache Spark": "Spark", "EMR": "EMR",
    "Glue": "Glue", "Hive": "Hive", "Amazon Athena": "Athena", "Oracle": "Oracle", "Spring": "Spring",
    "React": "React",
}
_CONTEXT_CHARS = 60
_PREFERRED_RE = re.compile(r"nice[- ]to[- ]have|good to have|preferred|bonus|a plus\b|desirable", re.IGNORECASE)
_REQUIRED_RE = re.compile(r"requirements|required|must[- ]have|responsibilities|what you.ll do|you have\b", re.IGNORECASE)


def _requirement(text: str, start: int, end: int) -> str:
    """'preferred' when the sentence or the latest section heading says so."""
    left = max(text.rfind(".", 0, start), text.rfind(";", 0, start)) + 1
    right = text.find(".", end)
    if _PREFERRED_RE.search(text[left:len(text) if right < 0 else right]):
        return "preferred"
    before = text[:start]
    preferred = max((m.start() for m in _PREFERRED_RE.finditer(before)), default=-1)
    required = max((m.start() for m in _REQUIRED_RE.finditer(before)), default=-1)
    return "preferred" if preferred > required else "required"


def extract_skill_mentions(text: Optional[str]) -> List[Dict[str, Any]]:
    """One entry per skill with confidence, an evidence snippet and required/preferred."""
    if not text:
        return []

    found: Dict[str, tuple] = {}
    lowered = text.lower()
    for skill, pattern in _PATTERNS.items():
        if not any(needle in lowered for needle in _NEEDLES[skill]):
            continue
        match = pattern.search(text)
        if match:
            found[skill] = (match, 0.95)

    anchors = [m.span() for m, _ in found.values()]
    for skill, (pattern, cues) in _AMBIGUOUS_PATTERNS.items():
        if skill in found or _LITERALS[skill] not in text:
            continue
        for match in pattern.finditer(text):
            start, end = match.span()
            window = text[max(0, start - _CONTEXT_CHARS):start] + " " + text[end:end + _CONTEXT_CHARS]
            near = any(a < end + _CONTEXT_CHARS and b > start - _CONTEXT_CHARS for a, b in anchors)
            if near or cues.search(window):
                found[skill] = (match, 0.75)
                break

    return [
        {
            "skill": skill,
            "confidence": confidence,
            "evidence": text[max(0, match.start() - 40):match.end() + 40].strip(),
            "requirement": _requirement(text, match.start(), match.end()),
        }
        for skill, (match, confidence) in sorted(found.items())
    ]


def extract_skills(text: str) -> List[str]:
    """Extract known technical skills from text."""
    return [mention["skill"] for mention in extract_skill_mentions(text)]


def canonical_skill(name: str) -> Optional[str]:
    """Map a provider tag to a taxonomy name, or None when it is not a known skill."""
    wanted = str(name).strip().lower()
    for skill in TECH_SKILLS:
        if wanted == skill.lower() or wanted in (s.lower() for s in ALIASES.get(skill, ())):
            return skill
    return None

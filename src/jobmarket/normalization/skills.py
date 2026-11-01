"""Skill taxonomy and extractor from job titles and descriptions."""
import re
from typing import List, Set

TECH_SKILLS = {
    # Cloud & Infrastructure
    "AWS", "GCP", "Azure", "Terraform", "Docker", "Kubernetes", "Linux",
    "CloudFormation", "Ansible", "CI/CD", "GitHub Actions", "GitLab",
    # Big Data & Streaming
    "Apache Spark", "PySpark", "Apache Iceberg", "Delta Lake", "Apache Flink",
    "Apache Kafka", "Kafka", "Airflow", "dbt", "Hadoop", "Hive", "Snowflake",
    "Databricks", "Amazon Athena", "Athena", "Amazon Redshift", "Redshift",
    "BigQuery", "Glue", "AWS Glue", "EMR", "AWS EMR",
    # Databases & Storage
    "PostgreSQL", "MySQL", "MongoDB", "Cassandra", "DynamoDB", "Redis",
    "Elasticsearch", "SQL Server", "Oracle", "S3", "Amazon S3",
    # Programming & Languages
    "Python", "SQL", "Scala", "Java", "Go", "Golang", "Rust", "C++",
    "TypeScript", "JavaScript", "Bash", "Shell",
    # Machine Learning & Analytics
    "Pandas", "NumPy", "Scikit-Learn", "PyTorch", "TensorFlow", "MLflow",
    "Tableau", "Power BI", "Looker",
    # Practices & Methods
    "Data Modeling", "ETL", "ELT", "Data Lakehouse", "Data Governance",
    "Data Warehousing", "Data Pipeline",
}

# Precompile regex boundaries for accurate matching
_SKILL_PATTERNS = {
    skill: re.compile(rf"(?<![a-zA-Z0-9_]){re.escape(skill)}(?![a-zA-Z0-9_])", re.IGNORECASE)
    for skill in TECH_SKILLS
}


def extract_skills(text: str) -> List[str]:
    """Extract known technical skills from text using word-boundary pattern matching."""
    if not text:
        return []
    found: Set[str] = set()
    for skill, pattern in _SKILL_PATTERNS.items():
        if pattern.search(text):
            found.add(skill)
    return sorted(list(found))


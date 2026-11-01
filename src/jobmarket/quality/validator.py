"""Data quality rules definitions and validator."""
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Set, Tuple
from urllib.parse import urlparse

from jobmarket.models.job import UnifiedJobPosting
from jobmarket.models.quality import (
    DatasetQualityReport,
    QualityRuleViolation,
    QualitySeverity,
)

_URL_PATTERN = re.compile(
    r"^https?://[a-zA-Z0-9.-]+(?:\:[0-9]+)?(?:/.*)?$",
    re.IGNORECASE
)


class DataQualityValidator:
    """Engine executing rule-based quality audits against ingested datasets."""

    def __init__(self):
        self.rules = [
            ("DQ-001", "Missing Source Identifier", self._check_missing_id),
            ("DQ-002", "Missing Job Title", self._check_missing_title),
            ("DQ-003", "Invalid Job URL", self._check_invalid_url),
            ("DQ-004", "Invalid Timestamps", self._check_invalid_timestamps),
            ("DQ-005", "Duplicate Source Job ID", self._check_duplicates),
            ("DQ-006", "Salary Inconsistencies", self._check_salary_range),
            ("DQ-007", "Invalid Currency Code", self._check_currency_code),
        ]

    def _check_missing_id(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        violations = []
        if not job.source_job_id or not job.source_job_id.strip():
            violations.append(QualityRuleViolation(
                rule_id="DQ-001",
                rule_name="Missing Source Identifier",
                severity=QualitySeverity.CRITICAL,
                field="source_job_id",
                message="source_job_id is null or empty"
            ))
        return violations

    def _check_missing_title(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        violations = []
        if not job.job_title or not job.job_title.strip():
            violations.append(QualityRuleViolation(
                rule_id="DQ-002",
                rule_name="Missing Job Title",
                severity=QualitySeverity.CRITICAL,
                field="job_title",
                source_job_id=job.source_job_id,
                message="job_title is null or empty"
            ))
        return violations

    def _check_invalid_url(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        violations = []
        for field, url in [("job_url", job.job_url), ("application_url", job.application_url)]:
            if url:
                parsed = urlparse(url)
                if not (parsed.scheme in ("http", "https") and parsed.netloc):
                    violations.append(QualityRuleViolation(
                        rule_id="DQ-003",
                        rule_name="Invalid Job URL",
                        severity=QualitySeverity.WARNING,
                        field=field,
                        source_job_id=job.source_job_id,
                        message=f"Malformed URL format: {url}",
                        raw_value=url
                    ))
        return violations

    def _check_invalid_timestamps(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        violations = []
        now_utc = datetime.now(timezone.utc)
        if job.posted_at and job.posted_at > now_utc:
            violations.append(QualityRuleViolation(
                rule_id="DQ-004",
                rule_name="Invalid Timestamps",
                severity=QualitySeverity.ERROR,
                field="posted_at",
                source_job_id=job.source_job_id,
                message="posted_at cannot be in the future",
                raw_value=job.posted_at.isoformat()
            ))
        return violations

    def _check_duplicates(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        # Evaluated at dataset level
        return []

    def _check_salary_range(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        violations = []
        if job.salary_min is not None and job.salary_min < 0:
            violations.append(QualityRuleViolation(
                rule_id="DQ-006",
                rule_name="Salary Inconsistencies",
                severity=QualitySeverity.ERROR,
                field="salary_min",
                source_job_id=job.source_job_id,
                message="salary_min cannot be negative",
                raw_value=job.salary_min
            ))
        if job.salary_max is not None and job.salary_max < 0:
            violations.append(QualityRuleViolation(
                rule_id="DQ-006",
                rule_name="Salary Inconsistencies",
                severity=QualitySeverity.ERROR,
                field="salary_max",
                source_job_id=job.source_job_id,
                message="salary_max cannot be negative",
                raw_value=job.salary_max
            ))
        if job.salary_min is not None and job.salary_max is not None and job.salary_min > job.salary_max:
            violations.append(QualityRuleViolation(
                rule_id="DQ-006",
                rule_name="Salary Inconsistencies",
                severity=QualitySeverity.ERROR,
                field="salary_range",
                source_job_id=job.source_job_id,
                message=f"salary_min ({job.salary_min}) exceeds salary_max ({job.salary_max})",
                raw_value={"min": job.salary_min, "max": job.salary_max}
            ))
        return violations

    def _check_currency_code(self, job: UnifiedJobPosting) -> List[QualityRuleViolation]:
        violations = []
        if job.salary_currency:
            if len(job.salary_currency) != 3 or not job.salary_currency.isalpha() or not job.salary_currency.isupper():
                violations.append(QualityRuleViolation(
                    rule_id="DQ-007",
                    rule_name="Invalid Currency Code",
                    severity=QualitySeverity.WARNING,
                    field="salary_currency",
                    source_job_id=job.source_job_id,
                    message=f"Currency '{job.salary_currency}' is not a standard ISO-4217 3-letter code",
                    raw_value=job.salary_currency
                ))
        return violations

    def validate_dataset(self, records: List[UnifiedJobPosting], run_id: str, source: str) -> DatasetQualityReport:
        """Execute full suite of checks against a batch of unified records."""
        report = DatasetQualityReport(
            run_id=run_id,
            source=source,
            total_records=len(records)
        )
        if not records:
            report.quality_score = 0.0
            report.pass_rate = 0.0
            return report

        seen_ids: Set[str] = set()
        failed_record_ids: Set[str] = set()

        for job in records:
            # Check duplicate ID
            if job.source_job_id in seen_ids:
                report.violations.append(QualityRuleViolation(
                    rule_id="DQ-005",
                    rule_name="Duplicate Source Job ID",
                    severity=QualitySeverity.ERROR,
                    field="source_job_id",
                    source_job_id=job.source_job_id,
                    message=f"Duplicate source_job_id '{job.source_job_id}' encountered in batch",
                    raw_value=job.source_job_id
                ))
                failed_record_ids.add(job.source_job_id)
            else:
                seen_ids.add(job.source_job_id)

            # Record-level rules
            record_violations: List[QualityRuleViolation] = []
            for rule_id, _, rule_fn in self.rules:
                if rule_id == "DQ-005":
                    continue
                record_violations.extend(rule_fn(job))

            if record_violations:
                report.violations.extend(record_violations)
                # Count record as failed if any ERROR or CRITICAL
                if any(v.severity in (QualitySeverity.ERROR, QualitySeverity.CRITICAL) for v in record_violations):
                    failed_record_ids.add(job.source_job_id)

        # Tabulate violation counts by rule
        for v in report.violations:
            report.violations_by_rule[v.rule_id] = report.violations_by_rule.get(v.rule_id, 0) + 1

        report.failed_records = len(failed_record_ids)
        report.passed_records = report.total_records - report.failed_records
        report.pass_rate = round((report.passed_records / report.total_records) * 100, 2)

        # Calculate weighted quality score
        penalty = 0.0
        for v in report.violations:
            if v.severity == QualitySeverity.CRITICAL:
                penalty += 10.0
            elif v.severity == QualitySeverity.ERROR:
                penalty += 3.0
            elif v.severity == QualitySeverity.WARNING:
                penalty += 0.5
        report.quality_score = max(0.0, round(100.0 - (penalty / max(1, report.total_records)), 2))

        return report


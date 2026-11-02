"""
dashboard/data/validator.py

Schema contracts, semantic validation, and integrity checks
for all ten Gold analytical datasets.
"""
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd

logger = logging.getLogger("dashboard.validator")

# Dataset expected schema definitions
GOLD_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "gold_daily_hiring_trends": {
        "required_columns": [
            "posting_date",
            "total_postings",
            "unique_companies_count",
            "remote_postings_count",
            "remote_share_pct",
        ],
        "numeric_non_negative": [
            "total_postings",
            "unique_companies_count",
            "remote_postings_count",
            "remote_share_pct",
        ],
    },
    "gold_company_hiring_volume": {
        "required_columns": [
            "company_name",
            "total_postings",
            "unique_roles_count",
            "active_sources",
            "remote_postings_count",
            "remote_pct",
        ],
        "numeric_non_negative": [
            "total_postings",
            "unique_roles_count",
            "remote_postings_count",
            "remote_pct",
        ],
    },
    "gold_source_posting_distribution": {
        "required_columns": [
            "source",
            "total_postings",
            "share_of_market_pct",
        ],
        "numeric_non_negative": [
            "total_postings",
            "share_of_market_pct",
        ],
    },
    "gold_remote_vs_onsite": {
        "required_columns": [
            "workplace_type",
            "job_count",
            "pct_of_total",
        ],
        "numeric_non_negative": [
            "job_count",
            "pct_of_total",
        ],
    },
    "gold_skill_demand": {
        "required_columns": [
            "rank",
            "skill_name",
            "skill_category",
            "demand_count",
            "job_penetration_pct",
        ],
        "numeric_non_negative": [
            "rank",
            "demand_count",
            "job_penetration_pct",
        ],
    },
    "gold_location_distribution": {
        "required_columns": [
            "location",
            "job_count",
            "pct_of_total",
        ],
        "numeric_non_negative": [
            "job_count",
            "pct_of_total",
        ],
    },
    "gold_seniority_distribution": {
        "required_columns": [
            "experience_level",
            "job_count",
            "pct_of_total",
        ],
        "numeric_non_negative": [
            "job_count",
            "pct_of_total",
        ],
    },
    "gold_salary_benchmarks": {
        "required_columns": [
            "experience_level",
            "currency",
            "sample_size",
            "avg_salary_min",
            "avg_salary_max",
            "median_salary",
        ],
        "numeric_non_negative": [
            "sample_size",
            "avg_salary_min",
            "avg_salary_max",
            "median_salary",
        ],
    },
    "gold_source_reliability": {
        "required_columns": [
            "source",
            "total_runs",
            "successful_runs",
            "uptime_pct",
            "total_records_ingested",
            "avg_duration_seconds",
        ],
        "numeric_non_negative": [
            "total_runs",
            "successful_runs",
            "uptime_pct",
            "total_records_ingested",
            "avg_duration_seconds",
        ],
    },
    "gold_data_quality_trends": {
        "required_columns": [
            "evaluation_date",
            "source",
            "quality_score",
            "missing_salary_pct",
            "missing_skills_pct",
            "duplicate_count",
            "pass_threshold",
        ],
        "numeric_non_negative": [
            "quality_score",
            "missing_salary_pct",
            "missing_skills_pct",
            "duplicate_count",
        ],
    },
}


@dataclass
class DatasetValidation:
    name: str
    is_valid: bool
    row_count: int
    column_count: int
    missing_columns: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    is_valid: bool
    generation_id: Optional[str]
    datasets_validated: int
    datasets_count: int
    dataset_results: Dict[str, DatasetValidation] = field(default_factory=dict)
    global_warnings: List[str] = field(default_factory=list)
    global_errors: List[str] = field(default_factory=list)

    @property
    def total_errors(self) -> int:
        return len(self.errors)

    @property
    def total_warnings(self) -> int:
        return len(self.warnings)

    @property
    def errors(self) -> List[str]:
        all_errs = list(self.global_errors)
        for r in self.dataset_results.values():
            all_errs.extend(r.errors)
        return all_errs

    @property
    def warnings(self) -> List[str]:
        all_warns = list(self.global_warnings)
        for r in self.dataset_results.values():
            all_warns.extend(r.warnings)
        return all_warns

    @property
    def dataset_summaries(self) -> Dict[str, Dict[str, Any]]:
        return {
            name: {
                "row_count": r.row_count,
                "col_count": r.column_count,
                "status": "PASSED" if r.is_valid else "FAILED",
                "errors": r.errors,
            }
            for name, r in self.dataset_results.items()
        }


def validate_dataset(name: str, df: pd.DataFrame) -> DatasetValidation:
    """Validate schema and data integrity of a single Gold dataset."""
    schema = GOLD_SCHEMAS.get(name)
    if not schema:
        return DatasetValidation(
            name=name,
            is_valid=True,
            row_count=len(df),
            column_count=len(df.columns),
            warnings=[f"No formal schema defined for dataset '{name}', passed unvalidated."]
        )

    required = schema["required_columns"]
    non_negative = schema.get("numeric_non_negative", [])
    
    missing_cols = [col for col in required if col not in df.columns]
    errors = []
    warnings = []

    if missing_cols:
        errors.append(f"Missing required columns: {', '.join(missing_cols)}")

    # Check non-negative constraints
    for col in non_negative:
        if col in df.columns:
            # Check for negative numbers
            neg_count = (df[col] < 0).sum()
            if neg_count > 0:
                errors.append(f"Column '{col}' has {neg_count} negative values.")

    # Dataset-specific semantic validations
    if name == "gold_salary_benchmarks":
        if "avg_salary_min" in df.columns and "avg_salary_max" in df.columns:
            invalid_ranges = (df["avg_salary_min"] > df["avg_salary_max"]).sum()
            if invalid_ranges > 0:
                errors.append(f"Found {invalid_ranges} salary rows where avg_salary_min > avg_salary_max.")
        if "sample_size" in df.columns:
            small_samples = (df["sample_size"] < 5).sum()
            if small_samples > 0:
                warnings.append(f"{small_samples} salary benchmark rows have small sample size (< 5).")

    if name == "gold_daily_hiring_trends":
        if "posting_date" in df.columns:
            try:
                pd.to_datetime(df["posting_date"])
            except Exception as e:
                warnings.append(f"Failed to parse some posting_date values as ISO dates: {e}")

    is_valid = len(errors) == 0
    return DatasetValidation(
        name=name,
        is_valid=is_valid,
        row_count=len(df),
        column_count=len(df.columns),
        missing_columns=missing_cols,
        warnings=warnings,
        errors=errors,
    )


def validate_gold_bundle(
    datasets: Dict[str, pd.DataFrame],
    manifest: Optional[Dict[str, Any]] = None,
    expected_silver_postings: Optional[int] = None
) -> ValidationReport:
    """Validate all ten Gold datasets as a cohesive generation bundle."""
    results: Dict[str, DatasetValidation] = {}
    global_errors: List[str] = []
    global_warnings: List[str] = []

    gen_id = manifest.get("generation_id") if manifest else None
    gen_status = manifest.get("status") if manifest else None

    if manifest:
        if gen_status != "COMMITTED":
            global_errors.append(f"Manifest status is '{gen_status}', expected 'COMMITTED'.")

    # Validate individual datasets
    for name, df in datasets.items():
        res = validate_dataset(name, df)
        results[name] = res

    # Check missing datasets
    for exp in GOLD_SCHEMAS.keys():
        if exp not in datasets:
            global_errors.append(f"Required Gold dataset '{exp}' is missing from loaded bundle.")

    # Cross-dataset reconciliation: SUM(gold_source_posting_distribution)
    expected_records = expected_silver_postings
    if expected_records is None and manifest:
        expected_records = manifest.get("expected_silver_postings") or manifest.get("total_records")

    if "gold_source_posting_distribution" in datasets:
        src_df = datasets["gold_source_posting_distribution"]
        if "total_postings" in src_df.columns:
            actual_sum = int(src_df["total_postings"].sum())
            if expected_records is not None:
                if actual_sum != expected_records:
                    global_errors.append(
                        f"Source postings sum ({actual_sum}) does not match expected Silver postings ({expected_records})."
                    )
            else:
                global_warnings.append(
                    f"Total source postings sum to {actual_sum}; expected Silver postings metadata not provided."
                )

    is_overall_valid = len(global_errors) == 0 and all(r.is_valid for r in results.values())

    return ValidationReport(
        is_valid=is_overall_valid,
        generation_id=gen_id,
        datasets_validated=len(results),
        datasets_count=len(datasets),
        dataset_results=results,
        global_warnings=global_warnings,
        global_errors=global_errors,
    )


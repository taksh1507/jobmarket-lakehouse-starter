"""Unified Job Schema for JobMarket Lakehouse (Silver Layer)."""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator, field_validator


class EmploymentType(str, Enum):
    """Standardized employment types."""
    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    CONTRACT = "CONTRACT"
    TEMPORARY = "TEMPORARY"
    INTERNSHIP = "INTERNSHIP"
    OTHER = "OTHER"


class WorkplaceType(str, Enum):
    """Standardized workplace types."""
    REMOTE = "REMOTE"
    HYBRID = "HYBRID"
    ON_SITE = "ON_SITE"
    UNSPECIFIED = "UNSPECIFIED"


class ExperienceLevel(str, Enum):
    """Standardized seniority levels."""
    ENTRY = "ENTRY"
    MID = "MID"
    SENIOR = "SENIOR"
    LEAD = "LEAD"
    DIRECTOR = "DIRECTOR"
    EXECUTIVE = "EXECUTIVE"


class JobPostingStatus(str, Enum):
    """Observation and lifecycle verification status of job posting."""
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    RECENTLY_OBSERVED = "RECENTLY_OBSERVED"
    NOT_VERIFIED = "NOT_VERIFIED"
    UNKNOWN = "UNKNOWN"


class UnifiedJobPosting(BaseModel):
    """Standardized, validated schema for all ingested job postings."""
    # Identification
    source: str = Field(..., description="Provider source identifier (e.g. greenhouse, lever)")
    source_job_id: str = Field(..., description="Unique job posting ID in source system")
    company_name: str = Field(..., description="Company or employer name")
    job_title: str = Field(..., description="Original or cleaned job title")
    job_description: Optional[str] = Field(None, description="Job description text (HTML stripped or preserved)")

    # Status & Availability
    posting_status: str = Field(
        default=JobPostingStatus.RECENTLY_OBSERVED.value,
        description="Observation or verified availability status (ACTIVE, CLOSED, RECENTLY_OBSERVED, NOT_VERIFIED, UNKNOWN)"
    )

    # Location
    location: Optional[str] = Field(None, description="Reported location string")
    country: Optional[str] = Field(None, description="ISO-3166-1 2-letter alpha code or country name")

    # Workplace & Engagement
    employment_type: Optional[str] = Field(None, description="Employment type (FULL_TIME, PART_TIME, CONTRACT, etc.)")
    workplace_type: Optional[str] = Field(None, description="Workplace modality (REMOTE, HYBRID, ON_SITE)")

    # Compensation - Original Values (Untouched Audit Trail)
    salary_min_original: Optional[float] = Field(None, description="Raw minimum salary reported by source")
    salary_max_original: Optional[float] = Field(None, description="Raw maximum salary reported by source")
    salary_currency: Optional[str] = Field(None, description="ISO 4217 3-letter currency code (e.g. USD, EUR)")
    salary_period: Optional[str] = Field(None, description="Pay period (ANNUAL, MONTHLY, WEEKLY, DAILY, HOURLY, UNSPECIFIED)")

    # Compensation - Annualized & Validated (For Analytics)
    salary_min_annualized: Optional[float] = Field(None, description="Normalized annual base salary minimum")
    salary_max_annualized: Optional[float] = Field(None, description="Normalized annual base salary maximum")
    salary_normalization_status: Optional[str] = Field(None, description="Audit status of annualization process")

    # Backwards-compatible aliases (always mirrors annualized values)
    salary_min: Optional[float] = Field(None, description="Annualized minimum salary (backwards compatible alias)")
    salary_max: Optional[float] = Field(None, description="Annualized maximum salary (backwards compatible alias)")

    # Skills & Requirements
    required_skills: List[str] = Field(default_factory=list, description="Extracted technology skills and competencies")
    experience_level: Optional[str] = Field(None, description="Seniority level (ENTRY, MID, SENIOR, etc.)")

    # Timestamps (UTC)
    posted_at: Optional[datetime] = Field(None, description="UTC timestamp when job was published")
    updated_at: Optional[datetime] = Field(None, description="UTC timestamp when job was last updated")
    collected_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when platform ingested this record"
    )

    # URLs
    job_url: Optional[str] = Field(None, description="Web URL to view the job posting")
    application_url: Optional[str] = Field(None, description="Web URL to apply for the job")

    # Lineage & Tracking
    source_metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Original unnormalized provider payload and headers"
    )
    is_inferred: Dict[str, bool] = Field(
        default_factory=dict,
        description="Map of field names indicating whether value was derived/inferred rather than explicit"
    )

    @field_validator("source_job_id", "job_title", "company_name")
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        """Ensure critical strings are non-blank."""
        if not v or not v.strip():
            raise ValueError("Field cannot be empty or blank")
        return v.strip()

    @field_validator("salary_currency")
    @classmethod
    def validate_currency_code(cls, v: Optional[str]) -> Optional[str]:
        """Validate currency code is 3 uppercase characters."""
        if v is None:
            return None
        cleaned = v.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            return None
        return cleaned

    @field_validator("posted_at", "updated_at", "collected_at")
    @classmethod
    def ensure_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        """Ensure all datetime values are timezone-aware UTC."""
        if v is None:
            return None
        if v.tzinfo is None:
            return v.replace(tzinfo=timezone.utc)
        return v.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_and_sync_salary(self) -> "UnifiedJobPosting":
        """Verify salary ranges and harmonize annualized values with backwards-compatible aliases."""
        # Sync annualized to aliases if aliases not provided
        if self.salary_min_annualized is not None and self.salary_min is None:
            self.salary_min = self.salary_min_annualized
        if self.salary_max_annualized is not None and self.salary_max is None:
            self.salary_max = self.salary_max_annualized

        # Sync aliases to annualized if annualized not provided
        if self.salary_min is not None and self.salary_min_annualized is None:
            self.salary_min_annualized = self.salary_min
        if self.salary_max is not None and self.salary_max_annualized is None:
            self.salary_max_annualized = self.salary_max

        # Populate original values if missing
        if self.salary_min_original is None and self.salary_min is not None:
            self.salary_min_original = self.salary_min
        if self.salary_max_original is None and self.salary_max is not None:
            self.salary_max_original = self.salary_max

        if self.salary_min_original is not None and self.salary_min_original < 0:
            raise ValueError("salary_min cannot be negative")
        if self.salary_max_original is not None and self.salary_max_original < 0:
            raise ValueError("salary_max cannot be negative")
        if self.salary_min_original is not None and self.salary_max_original is not None:
            if self.salary_min_original > self.salary_max_original:
                raise ValueError(f"salary_min ({self.salary_min_original}) cannot exceed salary_max ({self.salary_max_original})")
        return self

    def get_silver_record(self) -> Dict[str, Any]:
        """Convert to flattened dictionary optimized for Silver Parquet/Iceberg storage."""
        return {
            "source": self.source,
            "source_job_id": self.source_job_id,
            "company_name": self.company_name,
            "job_title": self.job_title,
            "job_description": self.job_description,
            "posting_status": self.posting_status,
            "location": self.location,
            "country": self.country,
            "employment_type": self.employment_type,
            "workplace_type": self.workplace_type,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "salary_min_original": self.salary_min_original,
            "salary_max_original": self.salary_max_original,
            "salary_period": self.salary_period,
            "salary_min_annualized": self.salary_min_annualized,
            "salary_max_annualized": self.salary_max_annualized,
            "salary_normalization_status": self.salary_normalization_status,
            "salary_currency": self.salary_currency,
            "required_skills": self.required_skills,
            "experience_level": self.experience_level,
            "posted_at": self.posted_at.isoformat() if self.posted_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "collected_at": self.collected_at.isoformat(),
            "job_url": self.job_url,
            "application_url": self.application_url,
            "has_description": bool(self.job_description),
            "is_inferred": self.is_inferred,
        }


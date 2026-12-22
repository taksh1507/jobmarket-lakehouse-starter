"""
api/schemas/analytics.py

Pydantic analytical response schemas reflecting the validated 10 Gold analytical datasets.
"""
from typing import List, Optional, Union
from pydantic import BaseModel, Field


class OverviewData(BaseModel):
    total_postings: int = Field(..., ge=0, description="Total deduplicated job postings across sources")
    unique_companies: int = Field(..., ge=0, description="Total active hiring organizations")
    unique_skills: int = Field(..., ge=0, description="Total unique tech competencies tracked")
    operational_sources: int = Field(..., ge=0, description="Number of operational ingestion connectors")
    remote_percentage: float = Field(..., ge=0.0, le=100.0, description="Overall remote work adoption percentage")
    quality_score: Optional[float] = Field(None, ge=0.0, le=100.0, description="Latest quality score; null when not evaluated")
    quality_status: str = Field(..., description="'HEALTHY', 'DEGRADED' or 'UNKNOWN'")
    freshness_status: str = Field(..., description="'FRESH', 'AGING', 'STALE', or 'UNKNOWN'")
    freshness_age_hours: Optional[float] = Field(None, ge=0.0, description="Hours since generation publication")
    top_in_demand_skill: Optional[str] = Field(None, description="Most demanded technology competency")
    dominant_source: Optional[str] = Field(None, description="Ingestion source with highest posting share")


class HiringTrendItem(BaseModel):
    posting_date: str = Field(..., description="Job posting date (YYYY-MM-DD)")
    total_postings: int = Field(..., ge=0, description="Postings published on this date")
    unique_companies_count: Optional[int] = Field(None, ge=0, description="Active companies hiring on this date")
    remote_postings_count: Optional[int] = Field(None, ge=0, description="Remote postings on this date")
    remote_share_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Percentage of postings that are remote")
    rolling_avg: Optional[float] = Field(None, ge=0.0, description="7-day rolling average posting volume")


class CompanyVolumeItem(BaseModel):
    company_name: str = Field(..., description="Organization name")
    total_postings: int = Field(..., ge=0, description="Total job postings published")
    unique_roles_count: Optional[int] = Field(None, ge=0, description="Unique job role titles")
    active_sources: Optional[Union[List[str], int, str]] = Field(None, description="Source platforms where company is active")
    remote_postings_count: Optional[int] = Field(None, ge=0, description="Number of remote postings")
    remote_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Remote posting ratio percentage")


class SkillDemandItem(BaseModel):
    rank: Optional[int] = Field(None, ge=1, description="Demand popularity rank")
    skill_name: str = Field(..., description="Skill or competency keyword")
    skill_category: str = Field(..., description="Domain category (e.g. Programming Languages, Cloud Platforms)")
    demand_count: int = Field(..., ge=0, description="Frequency of mentions across postings")
    job_penetration_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Percentage share of total job postings")
    demand_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Optional alias for penetration percentage")


class SalaryBenchmarkItem(BaseModel):
    experience_level: str = Field(..., description="Seniority level (ENTRY, MID, SENIOR, LEAD, EXECUTIVE, UNSPECIFIED)")
    currency: str = Field(..., description="ISO 4217 Currency Code (e.g. EUR, USD)")
    sample_size: int = Field(..., ge=0, description="Number of postings disclosing salary in this category")
    avg_salary_min: Optional[float] = Field(None, ge=0.0, description="Average minimum base compensation")
    avg_salary_max: Optional[float] = Field(None, ge=0.0, description="Average maximum base compensation")
    median_salary: Optional[float] = Field(None, ge=0.0, description="Median compensation benchmark")


class LocationItem(BaseModel):
    location: str = Field(..., description="Geographic city, region, or country identifier")
    job_count: int = Field(..., ge=0, description="Job postings in this location")
    pct_of_total: float = Field(..., ge=0.0, le=100.0, description="Percentage share of total postings")
    percentage: Optional[float] = Field(None, ge=0.0, le=100.0, description="Alias for pct_of_total")


class WorkArrangementItem(BaseModel):
    workplace_type: str = Field(..., description="Workplace model: REMOTE, HYBRID, ONSITE, or UNSPECIFIED")
    job_count: int = Field(..., ge=0, description="Total postings with this workplace arrangement")
    pct_of_total: float = Field(..., ge=0.0, le=100.0, description="Percentage share of total postings")
    percentage: Optional[float] = Field(None, ge=0.0, le=100.0, description="Alias for pct_of_total")


class SeniorityItem(BaseModel):
    experience_level: str = Field(..., description="Experience level tier")
    job_count: int = Field(..., ge=0, description="Job postings for this seniority tier")
    pct_of_total: float = Field(..., ge=0.0, le=100.0, description="Percentage share of total postings")
    percentage: Optional[float] = Field(None, ge=0.0, le=100.0, description="Alias for pct_of_total")


class SourceDistributionItem(BaseModel):
    source: str = Field(..., description="Upstream provider source identifier")
    total_postings: int = Field(..., ge=0, description="Total postings ingested from provider")
    share_of_market_pct: float = Field(..., ge=0.0, le=100.0, description="Percentage share of aggregate lakehouse postings")
    percentage: Optional[float] = Field(None, ge=0.0, le=100.0, description="Alias for share_of_market_pct")


class SourceReliabilityItem(BaseModel):
    source: str = Field(..., description="Upstream connector identifier")
    total_runs: int = Field(..., ge=0, description="Total ingestion runs")
    successful_runs: int = Field(..., ge=0, description="Total successful runs")
    uptime_pct: float = Field(..., ge=0.0, le=100.0, description="Uptime success percentage")
    total_records_ingested: int = Field(..., ge=0, description="Total records persisted")
    avg_duration_seconds: float = Field(..., ge=0.0, description="Average run duration in seconds")


class QualityTrendItem(BaseModel):
    evaluation_date: str = Field(..., description="Evaluation date (YYYY-MM-DD)")
    source: str = Field(..., description="Source evaluated")
    quality_score: float = Field(..., ge=0.0, le=100.0, description="Composite data quality score")
    missing_salary_pct: float = Field(..., ge=0.0, le=100.0, description="Percentage of postings missing salary")
    missing_skills_pct: float = Field(..., ge=0.0, le=100.0, description="Percentage of postings missing skills")
    duplicate_count: int = Field(..., ge=0, description="Deduplicated postings count")
    pass_threshold: bool = Field(..., description="Whether run met quality gate threshold")

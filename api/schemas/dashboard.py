"""Typed contracts for the web composition endpoint."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from api.schemas.analytics import (OverviewData, HiringTrendItem, CompanyVolumeItem, SkillDemandItem,
    SalaryBenchmarkItem, LocationItem, WorkArrangementItem, SeniorityItem, SourceReliabilityItem,
    SourceDistributionItem, QualityTrendItem)

class ReportingPeriod(BaseModel):
    start: Optional[str]
    end: Optional[str]

class DatasetSummary(BaseModel):
    status: str
    row_count: int
    col_count: int

class WebValidation(BaseModel):
    is_valid: bool
    datasets: dict[str, DatasetSummary]
    evaluations: int
    pass_rate: Optional[float]
    records_validated: Optional[int]

class DashboardResponse(BaseModel):
    generation_id: str
    data_mode: str
    generated_at: Optional[datetime]
    freshness_status: str
    freshness_age_hours: Optional[float]
    period: ReportingPeriod
    overview: OverviewData
    trends: list[HiringTrendItem]
    all_trends: list[HiringTrendItem]
    companies: list[CompanyVolumeItem]
    skills: list[SkillDemandItem]
    salaries: list[SalaryBenchmarkItem]
    currencies: list[str]
    locations: list[LocationItem]
    workplaces: list[WorkArrangementItem]
    seniority: list[SeniorityItem]
    sources: list[SourceReliabilityItem]
    distribution: list[SourceDistributionItem]
    quality: list[QualityTrendItem]
    validation: WebValidation
    limitations: list[str]

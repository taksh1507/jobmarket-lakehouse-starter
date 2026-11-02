"""Configuration settings for JobMarket Lakehouse."""
from pathlib import Path
from typing import Optional
from pydantic import Field, AliasChoices
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment variable overrides."""
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # General
    environment: str = "development"
    log_level: str = "INFO"
    request_timeout_seconds: float = 20.0
    max_concurrent_requests: int = 5
    max_retries: int = 3
    retry_backoff_factor: float = 0.5

    # Directory Paths
    base_dir: Path = Path(".")
    data_raw_dir: Path = Path("data/raw")
    data_silver_dir: Path = Path("data/silver")
    data_gold_dir: Path = Path("data/gold")
    reports_dir: Path = Path("reports")

    # Provider Default Board Slugs
    greenhouse_board: Optional[str] = "greenhouse"
    lever_board: Optional[str] = "leverdemo"
    ashby_board: Optional[str] = "Ashby"
    smartrecruiters_board: Optional[str] = "SmartRecruiters"
    breezy_board: Optional[str] = "breezy-hr"
    personio_company: Optional[str] = "personio"
    recruitee_company: Optional[str] = None
    workable_company: Optional[str] = None
    workday_tenant: Optional[str] = None
    workday_site: Optional[str] = None
    rippling_company: Optional[str] = None
    bamboohr_company: Optional[str] = None

    # Credentials
    workable_api_key: Optional[str] = None
    teamtailor_api_key: Optional[str] = None
    bamboohr_api_key: Optional[str] = None
    adzuna_app_id: Optional[str] = None
    adzuna_app_key: Optional[str] = None
    jooble_api_key: Optional[str] = None
    usajobs_api_key: Optional[str] = None
    usajobs_email: Optional[str] = None

    # AWS Settings (Stage 2)
    aws_region: str = "us-east-1"
    aws_profile: Optional[str] = "jobmarket"
    s3_lakehouse_bucket: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("s3_lakehouse_bucket", "s3_bucket_name")
    )
    s3_bronze_bucket: str = "jobmarket-bronze-lakehouse"
    s3_silver_bucket: str = "jobmarket-silver-lakehouse"
    s3_gold_bucket: str = "jobmarket-gold-lakehouse"

    @property
    def s3_bucket_name(self) -> Optional[str]:
        """Backward-compatible alias for canonical s3_lakehouse_bucket."""
        return self.s3_lakehouse_bucket


settings = Settings()


"""Target API provider metadata and integration contracts."""
from enum import Enum
from typing import Dict, Any, Optional
from pydantic import BaseModel


class AuthType(str, Enum):
    """Authentication classification."""
    NONE = "none"
    API_KEY = "api_key"
    BASIC = "basic"
    BEARER = "bearer"
    CUSTOM_HEADER = "custom_header"


class ProviderCategory(str, Enum):
    """Provider business model and API category."""
    ATS_JOB_BOARD = "ats_job_board"  # ATS candidate/postings API (e.g. Greenhouse, Lever)
    JOB_AGGREGATOR = "job_aggregator"  # Aggregators / Open search APIs (e.g. Adzuna, Jooble)
    GOVERNMENT_OPEN_DATA = "government_open_data"  # Official government feeds (USAJOBS)
    REMOTE_PORTAL = "remote_portal"  # Remote work portals (Remotive, Himalayas, Arbeitnow)


class ProviderMeta(BaseModel):
    """Static metadata and documentation contract for an API provider."""
    name: str
    display_name: str
    category: ProviderCategory
    documentation_url: str
    endpoint_template: str
    auth_type: AuthType
    auth_env_vars: list[str] = []
    requires_board_slug: bool = False
    board_env_var: Optional[str] = None
    default_sample_slug: Optional[str] = None
    pagination_supported: bool = False
    rate_limit_notes: str = ""
    description: str = ""


# Specifications for all 18 target integrations
PROVIDER_CATALOG: Dict[str, ProviderMeta] = {
    "greenhouse": ProviderMeta(
        name="greenhouse",
        display_name="Greenhouse Job Board API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://developers.greenhouse.io/job-board.html",
        endpoint_template="https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="GREENHOUSE_BOARD",
        default_sample_slug="greenhouse",
        pagination_supported=False,
        rate_limit_notes="50 requests/min per IP recommended",
        description="Public job board API for companies using Greenhouse ATS."
    ),
    "lever": ProviderMeta(
        name="lever",
        display_name="Lever Postings API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://github.com/lever/postings-api",
        endpoint_template="https://api.lever.co/v0/postings/{board}?mode=json",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="LEVER_BOARD",
        default_sample_slug="leverdemo",
        pagination_supported=True,
        rate_limit_notes="10 requests/sec per IP",
        description="Public postings API for Lever customers."
    ),
    "ashby": ProviderMeta(
        name="ashby",
        display_name="Ashby Job Board API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://developers.ashbyhq.com/reference/jobboard-api",
        endpoint_template="https://api.ashbyhq.com/posting-api/job-board/{board}",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="ASHBY_BOARD",
        default_sample_slug="Ashby",
        pagination_supported=False,
        rate_limit_notes="Standard CDN caching applies",
        description="Public job board API for Ashby ATS users."
    ),
    "smartrecruiters": ProviderMeta(
        name="smartrecruiters",
        display_name="SmartRecruiters Postings API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://dev.smartrecruiters.com/customer-api/posting-api/overview/",
        endpoint_template="https://api.smartrecruiters.com/v1/companies/{board}/postings?limit=10",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="SMARTRECRUITERS_BOARD",
        default_sample_slug="SmartRecruiters",
        pagination_supported=True,
        rate_limit_notes="10 requests/sec",
        description="Public candidate postings API for SmartRecruiters ATS."
    ),
    "workable": ProviderMeta(
        name="workable",
        display_name="Workable SPI API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://workable.readme.io/reference/jobs",
        endpoint_template="https://{board}.workable.com/spi/v3/jobs",
        auth_type=AuthType.BEARER,
        auth_env_vars=["WORKABLE_API_KEY"],
        requires_board_slug=True,
        board_env_var="WORKABLE_COMPANY",
        default_sample_slug=None,
        pagination_supported=True,
        rate_limit_notes="10 requests/second per API token",
        description="Workable Standard Partner Interface (SPI) REST API."
    ),
    "recruitee": ProviderMeta(
        name="recruitee",
        display_name="Recruitee Careers API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://support.recruitee.com/en/articles/1066265-careers-site-api",
        endpoint_template="https://{board}.recruitee.com/api/offers/",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="RECRUITEE_COMPANY",
        default_sample_slug=None,
        pagination_supported=False,
        rate_limit_notes="Standard CDN rate limits apply",
        description="Public careers site offers endpoint for Recruitee tenants."
    ),
    "personio": ProviderMeta(
        name="personio",
        display_name="Personio Career Feed & API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://developer.personio.de/docs",
        endpoint_template="https://{board}.jobs.personio.de/xml",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="PERSONIO_COMPANY",
        default_sample_slug="personio",
        pagination_supported=False,
        rate_limit_notes="Caching recommended",
        description="Public XML job feed and REST API for Personio European HR platform."
    ),
    "workday": ProviderMeta(
        name="workday",
        display_name="Workday CXS Career API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://community.workday.com/node/446219",
        endpoint_template="https://{tenant}.wd{instance}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="WORKDAY_TENANT",
        default_sample_slug=None,
        pagination_supported=True,
        rate_limit_notes="Tenant-specific rate controls and bot protection",
        description="Tenant-specific career experience service endpoint for enterprise Workday customers."
    ),
    "breezy": ProviderMeta(
        name="breezy",
        display_name="Breezy HR Feed API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://developer.breezy.hr/",
        endpoint_template="https://{board}.breezy.hr/json",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="BREEZY_BOARD",
        default_sample_slug="breezy-hr",
        pagination_supported=False,
        rate_limit_notes="Standard web traffic guidelines",
        description="JSON feed of open positions for Breezy HR customers."
    ),
    "teamtailor": ProviderMeta(
        name="teamtailor",
        display_name="Teamtailor REST API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://docs.teamtailor.com/",
        endpoint_template="https://api.teamtailor.com/v1/jobs",
        auth_type=AuthType.CUSTOM_HEADER,
        auth_env_vars=["TEAMTAILOR_API_KEY"],
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="500 requests per 10 seconds",
        description="Public-facing REST API for Teamtailor customer career sites."
    ),
    "rippling": ProviderMeta(
        name="rippling",
        display_name="Rippling ATS Board API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://developer.rippling.com/docs",
        endpoint_template="https://ats.rippling.com/api/public/jobs/{board}",
        auth_type=AuthType.NONE,
        requires_board_slug=True,
        board_env_var="RIPPLING_COMPANY",
        default_sample_slug=None,
        pagination_supported=False,
        rate_limit_notes="Standard web throttling",
        description="Job board API for companies using Rippling Recruiting."
    ),
    "bamboohr": ProviderMeta(
        name="bamboohr",
        display_name="BambooHR Applicant Tracking API",
        category=ProviderCategory.ATS_JOB_BOARD,
        documentation_url="https://documentation.bamboohr.com/reference/get-open-job-openings",
        endpoint_template="https://api.bamboohr.com/api/gateway.php/{board}/v1/applicant_tracking/jobs",
        auth_type=AuthType.BASIC,
        auth_env_vars=["BAMBOOHR_API_KEY"],
        requires_board_slug=True,
        board_env_var="BAMBOOHR_COMPANY",
        default_sample_slug=None,
        pagination_supported=False,
        rate_limit_notes="Limit: 1 request every 3 seconds for unauthenticated requests",
        description="ATS API for BambooHR cloud HR software."
    ),
    "adzuna": ProviderMeta(
        name="adzuna",
        display_name="Adzuna Job Search API",
        category=ProviderCategory.JOB_AGGREGATOR,
        documentation_url="https://developer.adzuna.com/docs/search",
        endpoint_template="https://api.adzuna.com/v1/api/jobs/us/search/1",
        auth_type=AuthType.API_KEY,
        auth_env_vars=["ADZUNA_APP_ID", "ADZUNA_APP_KEY"],
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="Free tier: 250 calls per day",
        description="Global search API with multi-country job index."
    ),
    "jooble": ProviderMeta(
        name="jooble",
        display_name="Jooble Job Search API",
        category=ProviderCategory.JOB_AGGREGATOR,
        documentation_url="https://jooble.org/api/about",
        endpoint_template="https://jooble.org/api/{api_key}",
        auth_type=AuthType.API_KEY,
        auth_env_vars=["JOOBLE_API_KEY"],
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="500 requests per day on standard key",
        description="International job aggregator REST API."
    ),
    "himalayas": ProviderMeta(
        name="himalayas",
        display_name="Himalayas Remote Jobs API",
        category=ProviderCategory.REMOTE_PORTAL,
        documentation_url="https://himalayas.app/jobs/api",
        endpoint_template="https://himalayas.app/jobs/api/search?country=IN&limit=10",
        auth_type=AuthType.NONE,
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="Reasonable non-automated rates",
        description="Public API for verified remote job postings worldwide."
    ),
    "remotive": ProviderMeta(
        name="remotive",
        display_name="Remotive Remote Jobs API",
        category=ProviderCategory.REMOTE_PORTAL,
        documentation_url="https://remotive.com/api/remote-jobs",
        endpoint_template="https://remotive.com/api/remote-jobs?limit=10",
        auth_type=AuthType.NONE,
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="Non-commercial usage; caching required",
        description="Curated remote developer and tech job opportunities."
    ),
    "arbeitnow": ProviderMeta(
        name="arbeitnow",
        display_name="Arbeitnow Job Board API",
        category=ProviderCategory.REMOTE_PORTAL,
        documentation_url="https://www.arbeitnow.com/api/job-board-api",
        endpoint_template="https://www.arbeitnow.com/api/job-board-api",
        auth_type=AuthType.NONE,
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="Free public API with pagination",
        description="European and remote tech job board API with visa sponsorship tags."
    ),
    "usajobs": ProviderMeta(
        name="usajobs",
        display_name="USAJOBS Search API",
        category=ProviderCategory.GOVERNMENT_OPEN_DATA,
        documentation_url="https://developer.usajobs.gov/api-reference",
        endpoint_template="https://data.usajobs.gov/api/search?Keyword=Software&ResultsPerPage=10",
        auth_type=AuthType.CUSTOM_HEADER,
        auth_env_vars=["USAJOBS_API_KEY", "USAJOBS_EMAIL"],
        requires_board_slug=False,
        pagination_supported=True,
        rate_limit_notes="Requires developer registration and User-Agent email header",
        description="Official United States Federal Government job search API."
    ),
}


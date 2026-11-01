"""Unit tests for all 18 source adapters using mocked fixtures."""
from jobmarket.adapters.registry import registry
from jobmarket.models.verification import VerificationStatus
from tests.fixtures.mock_responses import (
    MOCK_GREENHOUSE_PAYLOAD,
    MOCK_LEVER_PAYLOAD,
    MOCK_ASHBY_PAYLOAD,
    MOCK_SMARTRECRUITERS_PAYLOAD,
    MOCK_BREEZY_PAYLOAD,
    MOCK_HIMALAYAS_PAYLOAD,
    MOCK_REMOTIVE_PAYLOAD,
    MOCK_ARBEITNOW_PAYLOAD,
    MOCK_PERSONIO_XML,
    MOCK_WORKABLE_PAYLOAD,
    MOCK_RECRUITEE_PAYLOAD,
    MOCK_WORKDAY_PAYLOAD,
    MOCK_TEAMTAILOR_PAYLOAD,
    MOCK_RIPPLING_PAYLOAD,
    MOCK_BAMBOOHR_PAYLOAD,
    MOCK_ADZUNA_PAYLOAD,
    MOCK_JOOBLE_PAYLOAD,
    MOCK_USAJOBS_PAYLOAD,
)


def test_greenhouse_adapter():
    adapter = registry.get("greenhouse")
    jobs = adapter.parse_jobs(MOCK_GREENHOUSE_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0], company_name="Acme")
    assert norm.source == "greenhouse"
    assert norm.source_job_id == "123456"
    assert norm.job_title == "Senior Data Engineer"
    assert norm.company_name == "Acme"
    assert "AWS" in norm.required_skills
    assert "PySpark" in norm.required_skills
    assert norm.salary_min == 140000.0
    assert norm.salary_max == 180000.0
    assert norm.salary_currency == "USD"


def test_lever_adapter():
    adapter = registry.get("lever")
    jobs = adapter.parse_jobs(MOCK_LEVER_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0], company_name="LeverCo")
    assert norm.source == "lever"
    assert norm.source_job_id == "lever-uuid-001"
    assert norm.job_title == "Lead Analytics Engineer"
    assert norm.workplace_type == "HYBRID"
    assert norm.salary_min == 150000.0
    assert norm.salary_max == 200000.0
    assert norm.salary_currency == "USD"


def test_ashby_adapter():
    adapter = registry.get("ashby")
    jobs = adapter.parse_jobs(MOCK_ASHBY_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0], company_name="AshbyCo")
    assert norm.source == "ashby"
    assert norm.source_job_id == "ashby-job-1"
    assert norm.workplace_type == "REMOTE"
    assert norm.salary_min == 180000.0
    assert norm.salary_max == 230000.0


def test_smartrecruiters_adapter():
    adapter = registry.get("smartrecruiters")
    jobs = adapter.parse_jobs(MOCK_SMARTRECRUITERS_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "smartrecruiters"
    assert norm.source_job_id == "sr-job-101"
    assert norm.country == "US"


def test_breezy_adapter():
    adapter = registry.get("breezy")
    jobs = adapter.parse_jobs(MOCK_BREEZY_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "breezy"
    assert norm.source_job_id == "bz-101"
    assert norm.workplace_type == "REMOTE"
    assert norm.salary_min == 160000.0


def test_himalayas_adapter():
    adapter = registry.get("himalayas")
    jobs = adapter.parse_jobs(MOCK_HIMALAYAS_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "himalayas"
    assert norm.source_job_id.startswith("https://himalayas.app")
    assert norm.workplace_type == "REMOTE"
    assert norm.salary_min == 120000.0


def test_remotive_adapter():
    adapter = registry.get("remotive")
    jobs = adapter.parse_jobs(MOCK_REMOTIVE_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "remotive"
    assert norm.source_job_id == "88123"
    assert norm.workplace_type == "REMOTE"
    assert norm.salary_min == 130000.0


def test_arbeitnow_adapter():
    adapter = registry.get("arbeitnow")
    jobs = adapter.parse_jobs(MOCK_ARBEITNOW_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "arbeitnow"
    assert norm.source_job_id == "senior-data-architect-berlin"
    assert norm.workplace_type == "REMOTE"
    assert "Terraform" in norm.required_skills


def test_personio_adapter():
    adapter = registry.get("personio")
    jobs = adapter.parse_jobs({"xml_content": MOCK_PERSONIO_XML})
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "personio"
    assert norm.source_job_id == "personio-pos-1"
    assert norm.location == "Munich, Germany"
    assert "Python" in norm.required_skills


def test_workable_adapter():
    adapter = registry.get("workable")
    jobs = adapter.parse_jobs(MOCK_WORKABLE_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "workable"
    assert norm.source_job_id == "wk-123"
    assert norm.workplace_type == "REMOTE"
    assert "Kubernetes" in norm.required_skills


def test_recruitee_adapter():
    adapter = registry.get("recruitee")
    jobs = adapter.parse_jobs(MOCK_RECRUITEE_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "recruitee"
    assert norm.source_job_id == "7712"
    assert norm.country == "NL"


def test_workday_adapter():
    adapter = registry.get("workday")
    jobs = adapter.parse_jobs(MOCK_WORKDAY_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "workday"
    assert norm.source_job_id == "JR-100234"
    assert norm.job_title == "Principal Big Data Engineer"


def test_teamtailor_adapter():
    adapter = registry.get("teamtailor")
    jobs = adapter.parse_jobs(MOCK_TEAMTAILOR_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "teamtailor"
    assert norm.source_job_id == "tt-job-55"
    assert norm.workplace_type == "REMOTE"


def test_rippling_adapter():
    adapter = registry.get("rippling")
    jobs = adapter.parse_jobs(MOCK_RIPPLING_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "rippling"
    assert norm.source_job_id == "rip-99"


def test_bamboohr_adapter():
    adapter = registry.get("bamboohr")
    jobs = adapter.parse_jobs(MOCK_BAMBOOHR_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "bamboohr"
    assert norm.source_job_id == "bamboo-77"


def test_adzuna_adapter():
    adapter = registry.get("adzuna")
    jobs = adapter.parse_jobs(MOCK_ADZUNA_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "adzuna"
    assert norm.source_job_id == "adz-123456"
    assert norm.salary_min == 135000.0


def test_jooble_adapter():
    adapter = registry.get("jooble")
    jobs = adapter.parse_jobs(MOCK_JOOBLE_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "jooble"
    assert norm.source_job_id == "jooble-8821"
    assert norm.salary_min == 150000.0


def test_usajobs_adapter():
    adapter = registry.get("usajobs")
    jobs = adapter.parse_jobs(MOCK_USAJOBS_PAYLOAD)
    assert len(jobs) == 1
    norm = adapter.normalize_job(jobs[0])
    assert norm.source == "usajobs"
    assert norm.source_job_id == "usajobs-7001"
    assert norm.company_name == "Department of Energy"
    assert norm.salary_min == 115000.0


def test_prerequisite_checks_without_auth_or_board():
    # Board-scoped adapters without board slug
    recruitee = registry.get("recruitee")
    res = recruitee.check_prerequisites(board_slug=None)
    assert res is not None
    assert res.status == VerificationStatus.CONFIG_REQUIRED

    # Auth-required adapters without env credentials
    adzuna = registry.get("adzuna")
    res_adz = adzuna.check_prerequisites()
    assert res_adz is not None
    assert res_adz.status == VerificationStatus.AUTH_REQUIRED

    teamtailor = registry.get("teamtailor")
    res_tt = teamtailor.check_prerequisites()
    assert res_tt is not None
    assert res_tt.status == VerificationStatus.AUTH_REQUIRED


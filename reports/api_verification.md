# JobMarket Lakehouse — API Source Verification Report

**Generated:** 2026-11-01 10:38:42 UTC  
**Total Target Sources Evaluated:** 18  

## Executive Summary

| Verification Status | Provider Count | Description |
| :--- | :--- | :--- |
| `WORKING` | 8 | Live endpoints verified with usable job postings |
| `EMPTY` | 1 | Reachable endpoints returning 0 active postings |
| `CONFIG_REQUIRED` | 5 | Requires employer board slug or tenant ID |
| `AUTH_REQUIRED` | 4 | Requires registered API key or token credentials |
| `RESTRICTED` | 0 | Access restricted or protected |
| `RATE_LIMITED` | 0 | Provider rate limit exceeded |
| `FAILED` | 0 | HTTP errors or network failures |

## Provider Detailed Status

| Provider | Status | HTTP Status | Job Count | Board / Tenant | Notes & Details |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **greenhouse** | `WORKING` | 200 | 19 | `greenhouse` | Successfully ingested 19 jobs |
| **lever** | `WORKING` | 200 | 10 | `leverdemo` | Successfully ingested 10 jobs |
| **ashby** | `WORKING` | 200 | 74 | `Ashby` | Successfully ingested 74 jobs |
| **smartrecruiters** | `WORKING` | 200 | 2 | `SmartRecruiters` | Successfully ingested 2 jobs |
| **workable** | `CONFIG_REQUIRED` | - | - | `-` | Workable requires a company subdomain (set WORKABLE_COMPANY or in boards.json) |
| **recruitee** | `CONFIG_REQUIRED` | - | - | `-` | Recruitee requires a company subdomain slug (set RECRUITEE_COMPANY or in boards.json) |
| **personio** | `EMPTY` | 200 | 0 | `personio` | Endpoint reachable and responded HTTP 200, but returned 0 active job postings |
| **workday** | `CONFIG_REQUIRED` | - | - | `-` | Workday requires enterprise tenant and career site ID (set WORKDAY_TENANT and WORKDAY_SITE) |
| **breezy** | `WORKING` | 200 | 1 | `breezy-hr` | Successfully ingested 1 jobs |
| **teamtailor** | `AUTH_REQUIRED` | - | - | `-` | Teamtailor requires an API token (set TEAMTAILOR_API_KEY in environment) |
| **rippling** | `CONFIG_REQUIRED` | - | - | `-` | Rippling requires a company slug (set RIPPLING_COMPANY or in boards.json) |
| **bamboohr** | `CONFIG_REQUIRED` | - | - | `-` | BambooHR requires company subdomain (set BAMBOOHR_COMPANY or in boards.json) |
| **adzuna** | `AUTH_REQUIRED` | - | - | `-` | Adzuna requires developer credentials (set ADZUNA_APP_ID and ADZUNA_APP_KEY in environment) |
| **jooble** | `AUTH_REQUIRED` | - | - | `-` | Jooble requires an API key in URL path (set JOOBLE_API_KEY in environment) |
| **himalayas** | `WORKING` | 200 | 19 | `-` | Successfully ingested 19 jobs |
| **remotive** | `WORKING` | 200 | 12 | `-` | Successfully ingested 12 jobs |
| **arbeitnow** | `WORKING` | 200 | 300 | `-` | Successfully ingested 300 jobs |
| **usajobs** | `AUTH_REQUIRED` | - | - | `-` | USAJOBS requires developer key and email user-agent (set USAJOBS_API_KEY and USAJOBS_EMAIL) |

## Architecture Note

- **Honest Classification**: No mock or synthetic successful data is reported as `WORKING`.
- **Failure Isolation**: Each source runs independently with asynchronous timeouts.
- **Local Bronze Persistence**: Verified payloads are archived in `data/raw/` for downstream Lakehouse transformation.

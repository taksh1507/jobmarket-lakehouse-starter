# Recruitment API Catalog & Integration Matrix (18 Sources)

This catalog specifies the documented API contracts, authentication mechanisms, pagination support, rate limit policies, and live verification status for all 18 candidate integrations in the **JobMarket Lakehouse** platform.

---

## 1. Summary Integration Matrix

| Source | Category | Auth Type | Board Required | Pagination | Live Status | Sample Postings Verified |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Greenhouse** | ATS Job Board | None | Yes | No | `WORKING` | 19 jobs (sample: `greenhouse`) |
| **Lever** | ATS Job Board | None | Yes | Yes | `WORKING` | 10 jobs (sample: `leverdemo`) |
| **Ashby** | ATS Job Board | None | Yes | No | `WORKING` | 74 jobs (sample: `Ashby`) |
| **SmartRecruiters** | ATS Job Board | None | Yes | Yes | `WORKING` | 2 jobs (sample: `SmartRecruiters`) |
| **Himalayas** | Remote Portal | None | No | Yes | `WORKING` | 19 jobs |
| **Remotive** | Remote Portal | None | No | Yes | `WORKING` | 12 jobs |
| **Arbeitnow** | Remote Portal | None | No | Yes | `WORKING` | 300 jobs |
| **Breezy HR** | ATS Job Board | None | Yes | No | `WORKING` | 1 job (sample: `breezy-hr`) |
| **Personio** | ATS Job Board | None (feed) / Bearer (API) | Yes | No | `EMPTY` | Reachable (200), 0 jobs |
| **Workable** | ATS Job Board | Bearer Token | Yes | Yes | `CONFIG_REQUIRED` | Requires `WORKABLE_COMPANY` & `WORKABLE_API_KEY` |
| **Recruitee** | ATS Job Board | None | Yes | No | `CONFIG_REQUIRED` | Requires `RECRUITEE_COMPANY` |
| **Workday** | ATS Job Board | None / Tenant | Yes | Yes | `CONFIG_REQUIRED` | Requires `WORKDAY_TENANT` & `WORKDAY_SITE` |
| **Rippling** | ATS Job Board | None | Yes | No | `CONFIG_REQUIRED` | Requires `RIPPLING_COMPANY` |
| **BambooHR** | ATS Job Board | Basic Auth | Yes | No | `CONFIG_REQUIRED` | Requires `BAMBOOHR_COMPANY` & `BAMBOOHR_API_KEY` |
| **Teamtailor** | ATS Job Board | Custom Header Token | No | Yes | `AUTH_REQUIRED` | Requires `TEAMTAILOR_API_KEY` |
| **Adzuna** | Job Aggregator | API Key | No | Yes | `AUTH_REQUIRED` | Requires `ADZUNA_APP_ID` & `ADZUNA_APP_KEY` |
| **Jooble** | Job Aggregator | API Key | No | Yes | `AUTH_REQUIRED` | Requires `JOOBLE_API_KEY` |
| **USAJOBS** | Government Open Data | Custom Header Key | No | Yes | `AUTH_REQUIRED` | Requires `USAJOBS_API_KEY` & `USAJOBS_EMAIL` |

---

## 2. Provider Specifications

### 1. Greenhouse
- **Documented Endpoint:** `https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true`
- **Documentation:** https://developers.greenhouse.io/job-board.html
- **Authentication:** None for public job board API.
- **Board Identifier:** Employer board slug (e.g., `greenhouse`, `airbnb`, `stripe`).
- **Pagination:** Single snapshot response returning all active jobs for board.
- **Rate Limits:** Standard web tier (50 requests/min recommended).
- **Verified Status:** `WORKING`. Live test returned 19 usable jobs with full HTML content.

### 2. Lever
- **Documented Endpoint:** `https://api.lever.co/v0/postings/{board}?mode=json`
- **Documentation:** https://github.com/lever/postings-api
- **Authentication:** None for public postings.
- **Board Identifier:** Company slug (e.g., `leverdemo`, `spotify`, `palantir`).
- **Pagination:** Supports `limit` and `skip` query parameters.
- **Rate Limits:** 10 requests/second per IP.
- **Verified Status:** `WORKING`. Live test returned 10 active jobs.

### 3. Ashby
- **Documented Endpoint:** `https://api.ashbyhq.com/posting-api/job-board/{board}`
- **Documentation:** https://developers.ashbyhq.com/reference/jobboard-api
- **Authentication:** None for public job board.
- **Board Identifier:** Company board identifier (e.g., `Ashby`).
- **Pagination:** Full snapshot response.
- **Rate Limits:** CDN cached.
- **Verified Status:** `WORKING`. Live test returned 74 active jobs with compensation summaries.

### 4. SmartRecruiters
- **Documented Endpoint:** `https://api.smartrecruiters.com/v1/companies/{board}/postings?limit=10`
- **Documentation:** https://dev.smartrecruiters.com/customer-api/posting-api/overview/
- **Authentication:** None for candidate postings.
- **Board Identifier:** Company board identifier (e.g., `SmartRecruiters`).
- **Pagination:** `offset` and `limit` parameters supported.
- **Rate Limits:** 10 requests/second.
- **Verified Status:** `WORKING`. Live test returned 2 postings.

### 5. Himalayas
- **Documented Endpoint:** `https://himalayas.app/jobs/api/search?limit=10`
- **Documentation:** https://himalayas.app/jobs/api
- **Authentication:** None.
- **Board Identifier:** Not required (global remote aggregator).
- **Pagination:** Supported via query parameters.
- **Verified Status:** `WORKING`. Live test returned 19 remote postings with salary bounds.

### 6. Remotive
- **Documented Endpoint:** `https://remotive.com/api/remote-jobs?limit=10`
- **Documentation:** https://remotive.com/api/remote-jobs
- **Authentication:** None.
- **Board Identifier:** Not required.
- **Pagination:** Supported via query parameters.
- **Verified Status:** `WORKING`. Live test returned 12 remote developer postings.

### 7. Arbeitnow
- **Documented Endpoint:** `https://www.arbeitnow.com/api/job-board-api`
- **Documentation:** https://www.arbeitnow.com/api/job-board-api
- **Authentication:** None.
- **Board Identifier:** Not required.
- **Pagination:** Supported via page navigation (`links.next`).
- **Verified Status:** `WORKING`. Live test returned 300 active jobs with tags and locations.

### 8. Breezy HR
- **Documented Endpoint:** `https://{board}.breezy.hr/json`
- **Documentation:** https://developer.breezy.hr/
- **Authentication:** None for public JSON feed.
- **Board Identifier:** Company subdomain (e.g., `breezy-hr`).
- **Pagination:** Single JSON array snapshot.
- **Verified Status:** `WORKING`. Live test returned 1 active posting.

### 9. Personio
- **Documented Endpoint:** `https://{board}.jobs.personio.de/xml`
- **Documentation:** https://developer.personio.de/docs
- **Authentication:** None for XML feed; REST API requires Client ID / Secret.
- **Board Identifier:** Subdomain slug (e.g., `personio`).
- **Pagination:** Single XML document.
- **Verified Status:** `EMPTY`. Endpoint reachable (HTTP 200), but returns 0 active positions for the default sample slug.

### 10. Workable
- **Documented Endpoint:** `https://{board}.workable.com/spi/v3/jobs`
- **Documentation:** https://workable.readme.io/reference/jobs
- **Authentication:** `Authorization: Bearer <WORKABLE_API_KEY>`
- **Board Identifier:** Company subdomain (`WORKABLE_COMPANY`).
- **Verified Status:** `CONFIG_REQUIRED` (requires company slug and valid API key).

### 11. Recruitee
- **Documented Endpoint:** `https://{board}.recruitee.com/api/offers/`
- **Documentation:** https://support.recruitee.com/en/articles/1066265-careers-site-api
- **Authentication:** None for public careers site.
- **Board Identifier:** Company subdomain (`RECRUITEE_COMPANY`).
- **Verified Status:** `CONFIG_REQUIRED`.

### 12. Workday
- **Documented Endpoint:** `https://{tenant}.wd{instance}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs`
- **Documentation:** https://community.workday.com/node/446219
- **Authentication:** Varies per tenant; enterprise protected.
- **Board Identifier:** `WORKDAY_TENANT` and `WORKDAY_SITE`.
- **Verified Status:** `CONFIG_REQUIRED`.

### 13. Teamtailor
- **Documented Endpoint:** `https://api.teamtailor.com/v1/jobs`
- **Documentation:** https://docs.teamtailor.com/
- **Authentication:** `Authorization: Token token=<TEAMTAILOR_API_KEY>`, `X-Api-Version: 20240404`.
- **Board Identifier:** Not required.
- **Verified Status:** `AUTH_REQUIRED`.

### 14. Rippling
- **Documented Endpoint:** `https://ats.rippling.com/api/public/jobs/{board}`
- **Documentation:** https://developer.rippling.com/docs
- **Authentication:** None for public ATS board.
- **Board Identifier:** `RIPPLING_COMPANY`.
- **Verified Status:** `CONFIG_REQUIRED`.

### 15. BambooHR
- **Documented Endpoint:** `https://api.bamboohr.com/api/gateway.php/{board}/v1/applicant_tracking/jobs`
- **Documentation:** https://documentation.bamboohr.com/reference/get-open-job-openings
- **Authentication:** HTTP Basic Auth with API key as username.
- **Board Identifier:** `BAMBOOHR_COMPANY`.
- **Verified Status:** `CONFIG_REQUIRED` / `AUTH_REQUIRED`.

### 16. Adzuna
- **Documented Endpoint:** `https://api.adzuna.com/v1/api/jobs/us/search/1?app_id={APP_ID}&app_key={APP_KEY}`
- **Documentation:** https://developer.adzuna.com/docs/search
- **Authentication:** `app_id` and `app_key` query parameters.
- **Board Identifier:** Not required.
- **Verified Status:** `AUTH_REQUIRED`.

### 17. Jooble
- **Documented Endpoint:** `https://jooble.org/api/{api_key}`
- **Documentation:** https://jooble.org/api/about
- **Authentication:** API key in URL path.
- **Board Identifier:** Not required.
- **Verified Status:** `AUTH_REQUIRED`.

### 18. USAJOBS
- **Documented Endpoint:** `https://data.usajobs.gov/api/search?Keyword=Software&ResultsPerPage=10`
- **Documentation:** https://developer.usajobs.gov/api-reference
- **Authentication:** `Authorization-Key` header and email `User-Agent`.
- **Board Identifier:** Not required.
- **Verified Status:** `AUTH_REQUIRED`.


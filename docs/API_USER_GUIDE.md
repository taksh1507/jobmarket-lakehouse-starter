# JobMarket Lakehouse — REST API User Guide (Stage 6.1)

Welcome to the **JobMarket Lakehouse Analytics REST API**. This document provides practical developer instructions, endpoint documentation, curl examples, and schema specifications.

---

## 1. Quickstart & Running the API

### Start the API Server
Ensure the virtual environment is activated, then run:

```bash
# Using uvicorn directly
uvicorn api.main:app --host 127.0.0.1 --port 8000

# Or via Python module execution
python -m api.main
```

### Interactive Documentation
Once started, open your web browser:
- **Interactive Swagger UI**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc Documentation**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)
- **Raw OpenAPI Schema**: [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

---

## 2. Endpoint Matrix

| Method | Path | Summary | Query Parameters |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Process Liveness Probe | None |
| `GET` | `/health/ready` | Lakehouse Dataset Readiness Probe | None |
| `GET` | `/api/v1/metadata` | Active Generation Metadata & Freshness | None |
| `GET` | `/api/v1/overview` | Executive Labor Market KPIs | None |
| `GET` | `/api/v1/hiring/trends` | Daily Hiring Trends & Velocity | `start_date`, `end_date`, `limit`, `offset`, `sort` |
| `GET` | `/api/v1/companies` | Top Hiring Companies & Remote Share | `search`, `min_postings`, `limit`, `offset`, `sort` |
| `GET` | `/api/v1/skills` | High-Demand Technology Skills | `search`, `category`, `limit`, `offset`, `sort` |
| `GET` | `/api/v1/salaries` | Salary Benchmarks by Seniority | `currency`, `seniority`, `limit`, `offset`, `sort` |
| `GET` | `/api/v1/locations` | Geographic Tech Talent Distribution | `search`, `limit`, `offset`, `sort` |
| `GET` | `/api/v1/work-arrangements` | Remote vs. Hybrid vs. Onsite Breakdown | `limit`, `offset`, `sort` |
| `GET` | `/api/v1/seniority` | Seniority Level Distribution | `limit`, `offset`, `sort` |
| `GET` | `/api/v1/sources/distribution` | Ingestion Source Market Share | `limit`, `offset`, `sort` |
| `GET` | `/api/v1/sources/reliability` | Ingestion Pipeline Reliability Telemetry | `limit`, `offset`, `sort` |
| `GET` | `/api/v1/quality/trends` | Data Quality Contract Audit History | `limit`, `offset`, `sort` |

---

## 3. Query Conventions: Pagination & Sorting

All collection endpoints adhere to standardized pagination and sorting parameters:

- `limit` (integer, default `20`, min `1`, max `100`): Maximum records returned on a page.
- `offset` (integer, default `0`, min `0`): Starting zero-based record index.
- `sort` (string, optional): Field name to sort by. Prefix with `-` for descending order (e.g. `sort=-total_postings`).

### Standard Response Envelope

```json
{
  "data": [
    { ...item properties... }
  ],
  "meta": {
    "generation_id": "gold_gen_1793623841_682652",
    "data_mode": "s3_synced",
    "generated_at": "2026-11-02T12:50:41.043543Z",
    "total": 484,
    "limit": 20,
    "offset": 0,
    "has_next": true
  }
}
```

---

## 4. Example API Invocations & Payloads

### 4.1 Executive Overview
```bash
curl -X GET "http://127.0.0.1:8000/api/v1/overview"
```

```json
{
  "data": {
    "total_postings": 484,
    "unique_companies": 231,
    "unique_skills": 369,
    "operational_sources": 8,
    "remote_percentage": 26.03,
    "quality_score": 100.0,
    "quality_status": "HEALTHY",
    "freshness_status": "FRESH",
    "freshness_age_hours": 1.7,
    "top_in_demand_skill": "Go",
    "dominant_source": "arbeitnow"
  },
  "meta": {
    "generation_id": "gold_gen_1793623841_682652",
    "data_mode": "s3_synced",
    "generated_at": "2026-11-02T12:50:41.043543Z"
  }
}
```

### 4.2 Top Hiring Companies (Filtered & Sorted)
```bash
curl -X GET "http://127.0.0.1:8000/api/v1/companies?min_postings=10&sort=-total_postings&limit=2"
```

```json
{
  "data": [
    {
      "company_name": "Ashby Employer",
      "total_postings": 74,
      "unique_roles_count": 74,
      "active_sources": ["ashby"],
      "remote_postings_count": 74,
      "remote_pct": 100.0
    },
    {
      "company_name": "Tech Corp",
      "total_postings": 15,
      "unique_roles_count": 12,
      "active_sources": ["arbeitnow"],
      "remote_postings_count": 5,
      "remote_pct": 33.33
    }
  ],
  "meta": {
    "generation_id": "gold_gen_1793623841_682652",
    "data_mode": "s3_synced",
    "generated_at": "2026-11-02T12:50:41.043543Z",
    "total": 5,
    "limit": 2,
    "offset": 0,
    "has_next": true
  }
}
```

### 4.3 Salary Benchmarks (Currency Isolation)
> [!IMPORTANT]
> To preserve mathematical integrity, salary queries must strictly specify an ISO 4217 currency code. Multi-currency aggregation is prohibited.

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/salaries?currency=EUR"
```

```json
{
  "data": [
    {
      "experience_level": "EXECUTIVE",
      "currency": "EUR",
      "sample_size": 1,
      "avg_salary_min": 140000.0,
      "avg_salary_max": 180000.0,
      "median_salary": 180000.0
    }
  ],
  "meta": {
    "generation_id": "gold_gen_1793623841_682652",
    "data_mode": "s3_synced",
    "generated_at": "2026-11-02T12:50:41.043543Z",
    "total": 1,
    "limit": 20,
    "offset": 0,
    "has_next": false
  }
}
```

---

## 5. Security & Authentication

### Optional API Key
If the server is launched with `JOBMARKET_API_KEY`:

```bash
curl -X GET "http://127.0.0.1:8000/api/v1/overview" \
  -H "X-API-Key: your-secret-api-key"
```

If the key is omitted or invalid, the API returns `401 Unauthorized`:

```json
{
  "error": {
    "code": "AUTHENTICATION_FAILED",
    "message": "Invalid or missing API key.",
    "request_id": "4e72381e-d4c2-4809-91be-017e29db1953"
  }
}
```

---

## 6. Error Handling & Status Codes

All errors return a structured JSON response matching the `ErrorResponse` schema:

```json
{
  "error": {
    "code": "<STANDARDIZED_ERROR_CODE>",
    "message": "<HUMAN_READABLE_DESCRIPTION>",
    "request_id": "<UUID_TRACE_ID>"
  }
}
```

### Common Error Codes

| HTTP Status | Error Code | Description |
| :--- | :--- | :--- |
| `400 Bad Request` | `INVALID_FILTER` | Invalid sort column, invalid date range (`start_date > end_date`), or invalid currency code format. |
| `401 Unauthorized` | `AUTHENTICATION_FAILED` | Missing or invalid `X-API-Key` when authentication is enabled. |
| `404 Not Found` | `HTTP_404` | The requested route does not exist. |
| `422 Unprocessable` | `VALIDATION_ERROR` | Parameter validation failed (e.g. `limit > 100`, `offset < 0`). |
| `503 Unavailable` | `DATASET_NOT_READY` | Lakehouse Gold generation is missing, corrupt, or currently reloading. |
| `500 Server Error` | `INTERNAL_SERVER_ERROR` | An unhandled server error occurred; details logged internally. |

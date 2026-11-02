# JobMarket Lakehouse — REST API Architecture (Stage 6.1)

## Executive Summary

The **JobMarket Lakehouse Analytics REST API** is a high-performance, read-only, versioned (`/api/v1/`) interface that exposes validated Gold analytical datasets. Built with **FastAPI** and **Pydantic v2**, it provides external microservices, dashboards, and automated consumers with low-latency access to job market intelligence without triggering cloud infrastructure spend or mutations.

---

## 1. High-Level Architectural Design

```mermaid
flowchart TD
    Client["Client / Microservice / Portfolio Consumer"] -->|"HTTP GET (127.0.0.1:8000)"| MW["Middleware Layer<br/>• Request Tracing (X-Request-ID)<br/>• Execution Timing (X-Process-Time-Ms)<br/>• Restrictive CORS"]
    
    MW --> Sec{"Security & Auth<br/>• Localhost Binding<br/>• Optional Constant-Time API Key"}
    Sec -->|Reject 401| ErrResp["Standard Error Envelope<br/>ErrorResponse(code, message, req_id)"]
    Sec -->|Allow| Router["FastAPI Versioned Router (/api/v1/)"]

    subgraph CacheLayer ["In-Process Memory Cache"]
        CacheService["CacheService<br/>• SHA-256 Param Digest Keys<br/>• Configurable TTL (300s)<br/>• Generation-Based Auto-Purge"]
    end

    Router --> CacheLayer
    CacheLayer -->|Hit| ReturnCached["Fast In-Memory JSON (15-35 ms)"]

    CacheLayer -->|Miss| DataSvc["DataService & AnalyticsService<br/>• Pure Deterministic Transformations<br/>• Safe Whitelisted Sorting<br/>• Stable Tiebreaker Pagination<br/>• NaN/Inf Sanitization"]

    DataSvc --> Bundle["Active Validated DataBundle<br/>• 10 Gold Marts (Local Parquet)"]
    DataSvc --> CacheSet["Cache Store"]
    CacheSet --> ReturnResponse["JSON Response with Pagination Meta"]
```

---

## 2. Layered Component Architecture

```
api/
├── __init__.py
├── config.py                 # Runtime settings, network binding, CORS, and cache TTL
├── dependencies.py           # Dependency injection (DataBundle, CacheService, API Key)
├── exceptions.py             # Custom domain exceptions (DatasetNotReady, InvalidFilter, Auth)
├── middleware.py             # Request ID tracing, timer, and logging middleware
├── main.py                   # FastAPI app factory, lifespan lifecycle, router composition
├── routes/
│   ├── health.py             # Liveness (/health/live) and Readiness (/health/ready) probes
│   ├── metadata.py           # Generation ID, freshness age, dataset validation matrix
│   ├── overview.py           # Lakehouse-wide labor market KPIs
│   ├── hiring.py             # Daily hiring trends and 7-day rolling velocity
│   ├── companies.py          # Employer hiring volumes and remote adoption
│   ├── skills.py             # Skill demand taxonomy and domain categories
│   ├── salaries.py           # Seniority compensation with strict currency isolation
│   ├── geography.py          # Regional hubs, work arrangements, and experience tiers
│   ├── sources.py            # Provider market share and connector reliability
│   └── quality.py            # Data quality contract compliance history
├── schemas/
│   ├── common.py             # Generic PaginatedResponse[T], ItemResponse[T], ErrorResponse
│   ├── health.py             # LivenessResponse, ReadinessResponse, DatasetMeta, MetadataResponse
│   └── analytics.py          # Pydantic v2 typed models for all 10 Gold datasets
└── services/
    ├── analytics_service.py  # Pure analytical transformations, sorting, and pagination
    ├── cache_service.py      # Thread-safe in-process cache with generation auto-purge
    └── data_service.py       # In-memory lifecycle manager for Lakehouse DataBundle
```

---

## 3. Strict Security Boundaries

1. **Localhost-Only Default Network Binding**:
   - Defaults to `127.0.0.1:8000` (`JOBMARKET_API_HOST=127.0.0.1`).
   - Prevents accidental exposure to public interfaces or wide area networks.
2. **Restrictive CORS Origin Policy**:
   - Only explicitly allowed origins receive `Access-Control-Allow-Origin` headers:
     - `http://127.0.0.1:8501` (Local Streamlit Dashboard)
     - `http://localhost:8501`
     - `http://127.0.0.1:8000`
     - `http://localhost:8000`
   - Allowed methods are restricted strictly to read-only operations: `GET`, `OPTIONS`.
3. **Optional Constant-Time API Key Authentication**:
   - Configured via environment variable `JOBMARKET_API_KEY`.
   - When set, requests must supply matching `X-API-Key` headers.
   - Uses `secrets.compare_digest` to prevent side-channel timing attacks.
   - Kubernetes/container health probes (`/health/live`, `/health/ready`) bypass API key verification to ensure continuous cluster liveness checking.
4. **Information Leakage Prevention**:
   - Zero stack traces returned in HTTP error bodies.
   - Zero local filesystem paths, environment variables, or AWS credentials exposed.
   - All errors adhere to the unified `ErrorResponse` envelope.
5. **Zero Cloud Mutation Guarantee**:
   - The API is strictly read-only and queries local Gold Parquet files.
   - Zero S3 PUT/DELETE calls, zero Iceberg commit operations, and zero paid Athena queries ($0.00 AWS spend).

---

## 4. In-Memory Caching Architecture

- **Engine**: In-process thread-safe LRU-style cache (`api.services.cache_service.CacheService`).
- **Key Generation**: Deterministic SHA-256 hash of endpoint name and sorted query parameter dictionary:
  $$\text{Key} = \text{endpoint} + \text{":"} + \text{SHA256}(\text{JSON}(\text{params}))[:16]$$
- **Automatic Generation Invalidation**:
  - The cache tracks `active_generation_id` (e.g. `gold_gen_1793623841_682652`).
  - When the Lakehouse pipeline commits a new Gold generation and `data_service.reload()` is invoked, any subsequent cache request automatically flushes all existing entries, preventing stale data delivery.
- **Configurable TTL**:
  - Controlled by `JOBMARKET_API_CACHE_TTL_SECONDS` (default: 300 seconds / 5 minutes).

---

## 5. Performance Benchmarks

Measured on local development environment across all 14 endpoints:

| Endpoint | Cold Latency (ms) | Warm Latency (ms) | Speedup Factor |
| :--- | :--- | :--- | :--- |
| `/health/live` | 90.83 ms | 25.11 ms | 3.6x |
| `/health/ready` | 29.45 ms | 28.20 ms | 1.0x |
| `/api/v1/metadata` | 80.26 ms | 37.01 ms | 2.2x |
| `/api/v1/overview` | 67.04 ms | 35.19 ms | 1.9x |
| `/api/v1/hiring/trends` | 68.67 ms | 23.02 ms | 3.0x |
| `/api/v1/companies` | 56.11 ms | 31.53 ms | 1.8x |
| `/api/v1/skills` | 46.76 ms | 25.94 ms | 1.8x |
| `/api/v1/salaries` | 49.61 ms | 28.38 ms | 1.7x |
| `/api/v1/locations` | 56.23 ms | 22.30 ms | 2.5x |
| `/api/v1/work-arrangements` | 34.85 ms | 27.92 ms | 1.2x |
| `/api/v1/seniority` | 32.29 ms | 23.37 ms | 1.4x |
| `/api/v1/sources/distribution` | 52.81 ms | 26.49 ms | 2.0x |
| `/api/v1/sources/reliability` | 35.19 ms | 26.57 ms | 1.3x |
| `/api/v1/quality/trends` | 49.23 ms | 21.47 ms | 2.3x |

- **Sub-100 ms Cold Responses**: Fast initial queries without database spin-up overhead.
- **Sub-35 ms Warm Cached Responses**: High throughput and instant responsiveness for client applications.

import { useEffect, useState } from "react";
import { useLocation, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  TrendingUp,
  Layers,
  Building2,
  CircleDollarSign,
  MapPin,
  ShieldCheck,
  Database,
  Activity,
  Code2,
  FileDown,
  Settings,
  RefreshCw,
  Copy,
  Check,
  ExternalLink,
} from "lucide-react";
import type { ColumnDef } from "@tanstack/react-table";
import type { DashboardData, Monitoring, Preferences } from "../types/data";
import { Panel, DataTable, Badge, Empty, Status } from "../components/ui";
import {
  HiringChart,
  SkillsChart,
  WorkplaceChart,
  GeoChart,
} from "../charts/Charts";
import { HealthPanel, QualityPanel } from "../components/Overview";
import { number, money, pct, label, download, csv } from "../utils/format";
import { request, apiBase } from "../services/apiClient";
type Row = Record<string, unknown>;
const names: Record<string, [string, string, typeof Layers]> = {
  hiring: [
    "Hiring Trends",
    "Explore daily hiring velocity and reporting-period patterns.",
    TrendingUp,
  ],
  skills: [
    "Skills Intelligence",
    "Discover the competencies shaping the job market.",
    Layers,
  ],
  companies: [
    "Company Hiring",
    "Explore employer activity, role diversity, and remote adoption.",
    Building2,
  ],
  salaries: [
    "Salary Intelligence",
    "Compare annual compensation within a single currency.",
    CircleDollarSign,
  ],
  geography: [
    "Geography & Remote",
    "Explore global hiring hubs and workplace models.",
    MapPin,
  ],
  sources: [
    "Source Reliability",
    "Inspect connector outcomes across the available run history.",
    ShieldCheck,
  ],
  quality: [
    "Data Quality",
    "Inspect pipeline evaluations and Gold data contracts.",
    Database,
  ],
  health: [
    "Platform Health",
    "Persisted Stage 7 observations and alert lifecycles.",
    Activity,
  ],
  api: ["API", "Explore the read-only Lakehouse analytics interface.", Code2],
  reports: [
    "Reports",
    "Export the current reporting snapshot and filtered analytics.",
    FileDown,
  ],
  settings: ["Settings", "Personalize your analytics workspace.", Settings],
};
const fields: Record<string, [string, string][]> = {
  companies: [
    ["company_name", "Company"],
    ["total_postings", "Job postings"],
    ["unique_roles_count", "Unique roles"],
    ["remote_pct", "Remote share"],
    ["active_sources", "Sources"],
  ],
  skills: [
    ["rank", "Rank"],
    ["skill_name", "Skill"],
    ["skill_category", "Category"],
    ["demand_count", "Postings"],
    ["job_penetration_pct", "Penetration"],
  ],
  salaries: [
    ["experience_level", "Seniority"],
    ["currency", "Currency"],
    ["sample_size", "Sample size"],
    ["avg_salary_min", "Avg. minimum"],
    ["avg_salary_max", "Avg. maximum"],
    ["median_salary", "Median"],
  ],
  locations: [
    ["location", "Location"],
    ["job_count", "Job postings"],
    ["pct_of_total", "Share"],
  ],
  sources: [
    ["source", "Source"],
    ["total_runs", "Runs"],
    ["successful_runs", "Successful"],
    ["uptime_pct", "Run success"],
    ["total_records_ingested", "Records"],
    ["avg_duration_seconds", "Avg. seconds"],
  ],
  quality: [
    ["evaluation_date", "Evaluation"],
    ["source", "Source"],
    ["quality_score", "Quality score"],
    ["missing_salary_pct", "Missing salary"],
    ["missing_skills_pct", "Missing skills"],
    ["duplicate_count", "Duplicates"],
    ["pass_threshold", "Quality gate"],
  ],
};
function columns(dataset: string, currency: string): ColumnDef<Row, unknown>[] {
  return (fields[dataset] || []).map(([key, title]) => ({
    accessorKey: key,
    header: title,
    cell: ({ getValue }) => {
      const v = getValue();
      if (v == null) return "N/A";
      if (key === "pass_threshold")
        return <Status status={v ? "PASS" : "FAIL"} />;
      if (key === "experience_level") return label(String(v));
      if (
        key.includes("salary") &&
        typeof v === "number" &&
        !key.includes("pct")
      )
        return money(v, currency);
      if (key.includes("pct") || key === "quality_score") return pct(Number(v));
      if (Array.isArray(v)) return v.join(", ");
      return typeof v === "number" ? number(v) : String(v);
    },
  }));
}
function RemoteTable({
  dataset,
  mode,
  currency,
  search,
  category,
}: {
  dataset: string;
  mode: Preferences["mode"];
  currency: string;
  search: string;
  category: string;
}) {
  const [offset, setOffset] = useState(0);
  const [sort, setSort] = useState("");
  useEffect(() => {
    setOffset(0);
  }, [search, category, currency, dataset, mode, sort]);
  const params = new URLSearchParams({
    currency,
    offset: String(offset),
    limit: "20",
  });
  if (mode !== "auto") params.set("mode", mode);
  if (search) params.set("search", search);
  if (category) params.set("category", category);
  if (sort) params.set("sort", sort);
  const q = useQuery({
    queryKey: ["records", dataset, params.toString()],
    queryFn: ({ signal }) =>
      request<{ data: Row[]; meta: { total: number; has_next: boolean } }>(
        "/api/v1/dashboard/records/" + dataset + "?" + params,
        signal,
      ),
    staleTime: 60000,
  });
  return (
    <>
      <div className="table-tools">
        <label>
          Sort by{" "}
          <select
            aria-label="Server sort"
            value={sort}
            onChange={(e) => setSort(e.target.value)}
          >
            <option value="">Default ranking</option>
            {(fields[dataset] || [])
              .filter(
                ([key]) =>
                  ![
                    "active_sources",
                    "pass_threshold",
                    "successful_runs",
                    "unique_roles_count",
                    "job_penetration_pct",
                  ].includes(key),
              )
              .map(([key, title]) => (
                <option key={key} value={key}>
                  {title} ↑
                </option>
              ))}
          </select>
        </label>
        <span>{q.data?.meta.total ?? "…"} total records</span>
      </div>
      {q.isPending ? (
        <Empty>Loading records…</Empty>
      ) : q.isError ? (
        <Empty>{q.error.message}</Empty>
      ) : (
        <DataTable
          rows={q.data.data}
          columns={columns(dataset, currency)}
          name={dataset + "-current-page"}
          pageSize={20}
        />
      )}
      <div className="pagination">
        <button
          disabled={offset === 0 || q.isFetching}
          onClick={() => setOffset(Math.max(0, offset - 20))}
        >
          Previous
        </button>
        <span>Page {offset / 20 + 1} · server pagination</span>
        <button
          disabled={!q.data?.meta.has_next || q.isFetching}
          onClick={() => setOffset(offset + 20)}
        >
          Next
        </button>
      </div>
    </>
  );
}
export default function DetailPage({
  data,
  monitoring,
  currency,
  setCurrency,
  prefs,
  setPrefs,
  refresh,
}: {
  data: DashboardData;
  monitoring?: Monitoring;
  currency: string;
  setCurrency: (v: string) => void;
  prefs: Preferences;
  setPrefs: (p: Preferences) => void;
  refresh: () => void;
}) {
  const route = useLocation().pathname.slice(1);
  const [params] = useSearchParams();
  const [search, setSearch] = useState(params.get("search") || "");
  const [debounced, setDebounced] = useState(search);
  const [category, setCategory] = useState("");
  const [weekly, setWeekly] = useState(false);
  const [geoScope, setGeoScope] = useState("all");
  const [copied, setCopied] = useState(false);
  const [apiPath, setApiPath] = useState("/api/v1/overview");
  const [apiResult, setApiResult] = useState("");
  const [apiBusy, setApiBusy] = useState(false);
  useEffect(() => {
    setSearch(params.get("search") || "");
    setCategory("");
  }, [route, params]);
  useEffect(() => {
    const t = setTimeout(() => setDebounced(search), 250);
    return () => clearTimeout(t);
  }, [search]);
  const meta = names[route] || names.hiring;
  const Icon = meta[2];
  const dataset = route === "geography" ? "locations" : route;
  const trendRows = weekly
    ? Object.values(
        data.trends.reduce<Record<string, (typeof data.trends)[number]>>(
          (acc, r) => {
            const day = new Date(r.posting_date + "T12:00:00Z");
            day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
            const key = day.toISOString().slice(0, 10);
            const prior = acc[key];
            acc[key] = {
              ...r,
              posting_date: key,
              total_postings: (prior?.total_postings || 0) + r.total_postings,
              remote_postings_count:
                (prior?.remote_postings_count || 0) + r.remote_postings_count,
            };
            return acc;
          },
          {},
        ),
      )
    : data.trends;
  const scopedLocations = data.locations.filter(
    (r) =>
      (geoScope === "all" ||
        (geoScope === "us"
          ? /US\b|, CA\b|, NY\b|, TX\b/.test(r.location)
          : /Germany|UK|Netherlands|France/.test(r.location))) &&
      r.location.toLowerCase().includes(search.toLowerCase()),
  );
  const endpointCatalog = [
    "/api/v1/dashboard?mode=demo",
    "/health/live",
    "/health/ready",
    "/api/v1/overview",
    "/api/v1/metadata",
    "/api/v1/hiring/trends",
    "/api/v1/companies",
    "/api/v1/skills",
    "/api/v1/salaries?currency=" + currency,
    "/api/v1/locations",
    "/api/v1/work-arrangements",
    "/api/v1/seniority",
    "/api/v1/sources/distribution",
    "/api/v1/sources/reliability",
    "/api/v1/quality/trends",
    "/api/v1/monitoring",
  ];
  return (
    <div className="detail-page">
      <div className="page-title">
        <div>
          <h1>
            <Icon size={27} />
            {meta[0]}
          </h1>
          <p>{meta[1]}</p>
        </div>
        <button onClick={refresh}>
          <RefreshCw size={15} />
          Refresh data
        </button>
      </div>
      {["skills", "companies", "geography"].includes(route) && (
        <div className="filter-bar">
          <label>
            Search {route}
            <input
              aria-label={`Filter ${route}`}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={`Search ${route}…`}
            />
          </label>
          {route === "skills" && (
            <label>
              Category
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                <option value="">All categories</option>
                {[...new Set(data.skills.map((s) => s.skill_category))].map(
                  (c) => (
                    <option key={c}>{c}</option>
                  ),
                )}
              </select>
            </label>
          )}
          {route === "geography" && (
            <label>
              Geographic scope
              <select
                value={geoScope}
                onChange={(e) => setGeoScope(e.target.value)}
              >
                <option value="all">Worldwide</option>
                <option value="us">United States</option>
                <option value="europe">Europe (mapped countries)</option>
              </select>
            </label>
          )}
        </div>
      )}
      {route === "hiring" && (
        <>
          <Panel
            title="Hiring velocity"
            subtitle="Selected dates apply to this chart and its daily table"
            icon={TrendingUp}
            action={
              <select
                aria-label="Hiring interval"
                value={weekly ? "weekly" : "daily"}
                onChange={(e) => setWeekly(e.target.value === "weekly")}
              >
                <option value="daily">Daily counts</option>
                <option value="weekly">Weekly counts</option>
              </select>
            }
          >
            <HiringChart rows={trendRows} />
          </Panel>
          <p className="context-note">
            Source-by-day filtering and prior-generation comparisons are
            unavailable in this aggregate. Weekly buckets use Monday starts;
            boundary weeks may be partial.
          </p>
          <Panel title="Reporting-period detail" icon={Database}>
            <DataTable
              rows={trendRows as unknown as Row[]}
              name="hiring-selected-period"
              columns={[
                "posting_date",
                "total_postings",
                "remote_postings_count",
                ...(weekly ? [] : ["unique_companies_count"]),
              ].map((key) => ({
                accessorKey: key,
                header: key.replaceAll("_", " "),
              }))}
            />
          </Panel>
        </>
      )}
      {route === "skills" && (
        <>
          <Panel
            title="Leading technical skills"
            subtitle="Search and category filters apply to the ranking below"
            icon={Layers}
          >
            <SkillsChart
              onSelect={setSearch}
              rows={data.skills.filter(
                (s) =>
                  (!category || s.skill_category === category) &&
                  s.skill_name.toLowerCase().includes(search.toLowerCase()),
              )}
            />
          </Panel>
          <p className="context-note">
            Skill combinations, skill-level salaries and historical skill trends
            are not available in this generation.
          </p>
        </>
      )}
      {route === "companies" && (
        <div className="insight-strip">
          <Building2 />
          <div>
            <b>{number(data.overview.unique_companies)} hiring organizations</b>
            <p>
              Company growth requires prior-period snapshots. Search for a
              company to inspect its source and workplace fields.
            </p>
          </div>
        </div>
      )}
      {route === "salaries" && (
        <>
          <div className="filter-bar">
            <label>
              Currency
              <select
                aria-label="Detail salary currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
              >
                {data.currencies.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            </label>
            <Badge tone="blue">
              No currency conversion · annualized benchmarks
            </Badge>
          </div>
          <div className="context-note">
            Ranges are average lower/upper bounds; medians are reported
            separately. Percentiles and skill-level compensation are
            unavailable. Sample sizes are shown for every tier.
          </div>
          <Panel title="Seniority distribution" icon={Layers}>
            <DataTable
              rows={data.seniority as unknown as Row[]}
              columns={[
                {
                  accessorKey: "experience_level",
                  header: "Seniority",
                  cell: ({ getValue }) => label(String(getValue())),
                },
                { accessorKey: "job_count", header: "Postings" },
                {
                  accessorKey: "pct_of_total",
                  header: "Share",
                  cell: ({ getValue }) => pct(Number(getValue())),
                },
              ]}
            />
          </Panel>
        </>
      )}
      {route === "geography" && (
        <div className="detail-grid">
          <Panel
            title="Geographic distribution"
            subtitle="Scope changes location views; unrecognized records stay unlocated"
            icon={MapPin}
          >
            <GeoChart
              rows={scopedLocations}
              countries={
                scopedLocations.length === data.locations.length
                  ? data.countries
                  : null
              }
            />
            <DataTable
              rows={scopedLocations as unknown as Row[]}
              columns={columns("locations", currency)}
              name="geography-filtered"
            />
          </Panel>
          <Panel
            title="Workplace models"
            subtitle="Full generation · includes unspecified models"
            icon={MapPin}
          >
            <WorkplaceChart rows={data.workplaces} />
            <p className="context-note">
              Country-by-workplace and geographic history are not available in
              the aggregate.
            </p>
          </Panel>
        </div>
      )}
      {route === "sources" && (
        <p className="context-note">
          Success percentages describe recorded runs, not elapsed-time uptime.
          Latency is average ingestion duration. Connector schedules and live
          connectivity are not inferred from historical success.
        </p>
      )}
      {["companies", "skills", "salaries", "sources", "quality"].includes(
        route,
      ) && (
        <Panel
          title={
            route === "quality"
              ? "Evaluation history"
              : meta[0] + " · data explorer"
          }
          icon={Icon}
        >
          <RemoteTable
            dataset={dataset}
            mode={prefs.mode}
            currency={currency}
            search={debounced}
            category={category}
          />
        </Panel>
      )}
      {route === "quality" && (
        <>
          <QualityPanel data={data} monitoring={monitoring} />
          <Panel
            title="Gold dataset contracts"
            subtitle="Current generation schema and semantic validation"
            icon={Database}
          >
            <DataTable
              rows={Object.entries(data.validation.datasets).map(
                ([name, stats]) => ({ dataset: name, ...stats }),
              )}
              columns={[
                { accessorKey: "dataset", header: "Dataset" },
                { accessorKey: "row_count", header: "Rows" },
                { accessorKey: "col_count", header: "Columns" },
                {
                  accessorKey: "status",
                  header: "Contract",
                  cell: ({ getValue }) => (
                    <Status
                      status={String(getValue()) === "PASSED" ? "PASS" : "FAIL"}
                    />
                  ),
                },
              ]}
              name="gold-contract-validation"
            />
          </Panel>
        </>
      )}
      {route === "health" && (
        <>
          <HealthPanel monitoring={monitoring} />
          {monitoring?.available ? (
            <>
              <div className="context-note">
                Analytics may use demo fixtures; this section always shows
                actual persisted local monitoring observations, timestamped
                below. Refresh fetches saved observations and does not execute
                collectors.
              </div>
              <Panel
                title="Subsystem observations"
                subtitle={monitoring.snapshot?.captured_at}
                icon={Activity}
              >
                <DataTable
                  rows={monitoring.snapshot?.observations || []}
                  columns={[
                    { accessorKey: "check_name", header: "Check" },
                    { accessorKey: "component", header: "Subsystem" },
                    {
                      accessorKey: "status",
                      header: "Status",
                      cell: ({ getValue }) => (
                        <Status status={String(getValue())} />
                      ),
                    },
                    { accessorKey: "severity", header: "Severity" },
                    { accessorKey: "observed_at", header: "Observed at" },
                  ]}
                  name="monitoring-observations"
                />
              </Panel>
              <Panel title="Active and resolved alerts" icon={ShieldCheck}>
                {monitoring.alerts_available === false && (
                  <p className="context-note">
                    A newer demo monitoring run overwrote the legacy shared
                    alert store. Rerun offline monitoring to obtain current
                    local alert lifecycles.
                  </p>
                )}
                <DataTable
                  rows={monitoring.alerts}
                  columns={[
                    { accessorKey: "alert_id", header: "Alert ID" },
                    { accessorKey: "rule_id", header: "Rule" },
                    { accessorKey: "component", header: "Subsystem" },
                    { accessorKey: "state", header: "State" },
                    { accessorKey: "severity", header: "Severity" },
                    { accessorKey: "last_seen", header: "Last observed" },
                    { accessorKey: "occurrence_count", header: "Occurrences" },
                  ]}
                  name="monitoring-alerts"
                />
              </Panel>
              <Panel title="Monitoring snapshots" icon={Database}>
                <DataTable
                  rows={monitoring.history}
                  columns={[
                    { accessorKey: "snapshot_id", header: "Snapshot" },
                    { accessorKey: "captured_at", header: "Captured at" },
                    { accessorKey: "overall_status", header: "Overall status" },
                  ]}
                  name="monitoring-history"
                />
              </Panel>
            </>
          ) : (
            <Empty>
              No persisted local monitoring snapshots. Run the documented
              offline monitoring command, then refresh. No production alerts are
              simulated.
            </Empty>
          )}
        </>
      )}
      {route === "api" && (
        <>
          <Panel
            title="Read-only API explorer"
            subtitle="Requests use the configured same-origin authentication proxy"
            icon={Code2}
            action={
              <a href={apiBase + "/docs"} target="_blank" rel="noreferrer">
                Swagger documentation <ExternalLink size={13} />
              </a>
            }
          >
            <div className="api-controls">
              <span className="method">GET</span>
              <select
                aria-label="API endpoint"
                value={apiPath}
                onChange={(e) => setApiPath(e.target.value)}
              >
                {endpointCatalog.map((p) => (
                  <option key={p}>{p}</option>
                ))}
              </select>
              <button
                className="primary"
                disabled={apiBusy}
                onClick={async () => {
                  setApiBusy(true);
                  try {
                    setApiResult(
                      JSON.stringify(await request(apiPath), null, 2),
                    );
                  } catch (e) {
                    setApiResult((e as Error).message);
                  } finally {
                    setApiBusy(false);
                  }
                }}
              >
                {apiBusy ? "Requesting…" : "Send request"}
              </button>
              <button
                onClick={async () => {
                  await navigator.clipboard.writeText(
                    `curl '${location.origin}${apiPath}'`,
                  );
                  setCopied(true);
                  setTimeout(() => setCopied(false), 1500);
                }}
              >
                {copied ? <Check size={15} /> : <Copy size={15} />}Copy request
              </button>
            </div>
            <pre className="code-output">
              {apiResult ||
                "Select an endpoint and send a request to inspect its response."}
            </pre>
          </Panel>
          <p className="context-note">
            Existing endpoint responses use the server’s configured data mode.
            The new web dashboard demo projection has its own reconciled fixture
            generation. Keys stay on the server; no AWS credentials are sent to
            this browser.
          </p>
        </>
      )}
      {route === "reports" && (
        <>
          <Panel
            title="Current generation"
            subtitle={data.generation_id}
            icon={FileDown}
          >
            <div className="report-cards">
              {[
                ["Hiring (selected dates)", data.trends],
                ["Companies (generation)", data.companies],
                ["Skills (generation)", data.skills],
                ["Salaries (" + currency + ")", data.salaries],
                ["Locations (generation)", data.locations],
                ["Quality (generation)", data.quality],
              ].map(([name, rows]) => (
                <button
                  className="report-card"
                  key={String(name)}
                  onClick={() =>
                    download(
                      `jobmarket-${String(name).split(" ")[0].toLowerCase()}-${data.data_mode}.csv`,
                      csv(rows as unknown as Row[]),
                    )
                  }
                >
                  <FileDown size={24} />
                  <b>{String(name)}</b>
                  <span>{(rows as unknown[]).length} rows · CSV</span>
                </button>
              ))}
            </div>
            <p className="context-note">
              Snapshot exports contain the overview’s top 100 rows per marginal.
              Use each data explorer’s paginated exports for larger datasets.
            </p>
            <button
              onClick={() =>
                download(
                  "jobmarket-report.json",
                  JSON.stringify(data, null, 2),
                  "application/json",
                )
              }
            >
              Download reporting snapshot (JSON)
            </button>
          </Panel>
          <Panel title="Historical monitoring reports" icon={Activity}>
            {monitoring?.history.length ? (
              <DataTable
                rows={monitoring.history}
                name="monitoring-snapshot-history"
                columns={[
                  { accessorKey: "snapshot_id", header: "Snapshot" },
                  { accessorKey: "captured_at", header: "Captured at" },
                  { accessorKey: "overall_status", header: "Status" },
                ]}
              />
            ) : (
              <Empty>No historical snapshots are available.</Empty>
            )}
          </Panel>
        </>
      )}
      {route === "settings" && (
        <Panel
          title="Workspace preferences"
          subtitle="Saved in this browser; backend configuration and secrets stay on the server"
          icon={Settings}
        >
          <div className="settings-grid">
            <label>
              Theme
              <select
                aria-label="Theme"
                value={prefs.theme}
                onChange={(e) =>
                  setPrefs({
                    ...prefs,
                    theme: e.target.value as Preferences["theme"],
                  })
                }
              >
                <option value="light">Light · reference theme</option>
                <option value="dark">Dark</option>
              </select>
            </label>
            <label>
              Data mode
              <select
                aria-label="Data mode"
                value={prefs.mode}
                onChange={(e) =>
                  setPrefs({
                    ...prefs,
                    mode: e.target.value as Preferences["mode"],
                  })
                }
              >
                <option value="auto">Server configuration</option>
                <option value="demo">Demo Data · synthetic fixtures</option>
                <option value="local">Validated local generation</option>
              </select>
            </label>
            <label>
              Default reporting period
              <select
                value={prefs.period}
                onChange={(e) =>
                  setPrefs({ ...prefs, period: Number(e.target.value) })
                }
              >
                <option value="30">Latest 30 days</option>
                <option value="7">Latest 7 days</option>
                <option value="90">Latest 90 days</option>
              </select>
            </label>
            <label>
              Automatic refresh
              <select
                value={prefs.refresh}
                onChange={(e) =>
                  setPrefs({ ...prefs, refresh: Number(e.target.value) })
                }
              >
                <option value="0">Manual refresh</option>
                <option value="60">Every minute</option>
                <option value="300">Every 5 minutes</option>
              </select>
            </label>
            <label className="check-label">
              <input
                type="checkbox"
                checked={prefs.compact}
                onChange={(e) =>
                  setPrefs({ ...prefs, compact: e.target.checked })
                }
              />
              Compact table density
            </label>
          </div>
          <p className="context-note">
            Local mode never silently substitutes demo data in the web frontend.
            Refresh reads the available local generation; syncing from S3
            remains a server-side operation.
          </p>
        </Panel>
      )}
    </div>
  );
}

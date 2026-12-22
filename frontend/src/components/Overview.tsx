import { useState } from "react";
import {
  BriefcaseBusiness,
  Zap,
  Laptop,
  Star,
  ShieldCheck,
  TrendingUp,
  Layers,
  ChartPie,
  Building2,
  CircleDollarSign,
  MapPin,
  Database,
  Activity,
  CheckCircle2,
  TriangleAlert,
  ChevronDown,
} from "lucide-react";
import { Panel, Badge, Delta, Status, Empty } from "./ui";
import {
  HiringChart,
  SkillsChart,
  WorkplaceChart,
  GeoChart,
} from "../charts/Charts";
import type { DashboardData, Monitoring } from "../types/data";
import {
  number,
  pct,
  money,
  label,
  velocity,
  comparison,
} from "../utils/format";
import { useNavigate } from "react-router-dom";
export function Kpis({ data }: { data: DashboardData }) {
  const o = data.overview;
  const v = velocity(data.trends);
  const skill = data.skills[0];
  const items = [
    {
      title: "Total Job Postings",
      value: number(o.total_postings),
      icon: BriefcaseBusiness,
      tone: "blue",
      caption: "Deduplicated · full generation",
    },
    {
      title: "Hiring Velocity",
      value: v === null ? "N/A" : number(Math.round(v)),
      unit: "/ week",
      icon: Zap,
      tone: "teal",
      caption: <Delta value={comparison(data.trends)} />,
    },
    {
      title: "Remote Share",
      value: pct(o.remote_percentage),
      icon: Laptop,
      tone: "blue",
      caption: "Of all workplace models",
    },
    {
      title: "Top Skill",
      value: skill?.skill_name || "N/A",
      icon: Star,
      tone: "purple",
      caption: skill
        ? `(${number(skill.demand_count)} job postings)`
        : "No skill data",
    },
    {
      title: "Data Quality Score",
      value: data.quality.length ? pct(o.quality_score) : "N/A",
      icon: ShieldCheck,
      tone: "green",
      caption: data.quality.length
        ? "Latest pipeline evaluation"
        : "No evaluations available",
    },
  ];
  return (
    <div className="kpi-grid">
      {items.map(({ title, value, unit, icon: Icon, tone, caption }) => (
        <section className={`kpi ${tone}`} key={title}>
          <div className="kpi-icon">
            <Icon size={27} strokeWidth={1.8} />
          </div>
          <div className="kpi-copy">
            <h2>{title}</h2>
            <div className="kpi-value">
              {value} {unit && <small>{unit}</small>}
            </div>
            <div className="kpi-caption">{caption}</div>
          </div>
        </section>
      ))}
    </div>
  );
}
export function IndiaPanel({ data }: { data: DashboardData }) {
  const india = data.india;
  if (!india) return null;
  return (
    <Panel
      icon={MapPin}
      title="India Hiring"
      subtitle={`${number(india.postings)} openings (${pct(india.share_pct)} of collected postings)`}
    >
      {india.postings ? (
        <div className="india-grid">
          {[
            ["Top cities", india.cities],
            ["Top employers", india.companies],
          ].map(([heading, rows]) => (
            <table key={heading as string}>
              <thead>
                <tr>
                  <th>{heading as string}</th>
                  <th>Openings</th>
                </tr>
              </thead>
              <tbody>
                {(rows as { name: string; count: number }[]).map((row) => (
                  <tr key={row.name}>
                    <td>{row.name}</td>
                    <td>{number(row.count)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ))}
        </div>
      ) : (
        <Empty>No India openings in this generation.</Empty>
      )}
    </Panel>
  );
}
export function CompaniesPanel({ data }: { data: DashboardData }) {
  const [ascending, setAscending] = useState(false);
  const navigate = useNavigate();
  const rows = [...data.companies]
    .sort(
      (a, b) => (ascending ? 1 : -1) * (a.total_postings - b.total_postings),
    )
    .slice(0, 5);
  return (
    <Panel
      icon={Building2}
      title="Top Hiring Companies"
      subtitle="By number of job postings · full generation"
    >
      <div className="table-scroll">
        <table className="compact-table">
          <thead>
            <tr>
              <th>#</th>
              <th>Company</th>
              <th>
                <button onClick={() => setAscending(!ascending)}>
                  Jobs <ChevronDown size={11} />
                </button>
              </th>
              <th>30d Change</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.company_name}>
                <td>{i + 1}</td>
                <td>
                  <button
                    className="company-link"
                    onClick={() =>
                      navigate(
                        "/companies?search=" +
                          encodeURIComponent(r.company_name),
                      )
                    }
                  >
                    <Building2 size={17} className={"company-icon icon-" + i} />
                    {r.company_name}
                  </button>
                </td>
                <td>{number(r.total_postings)}</td>
                <td
                  className="muted"
                  title="Prior-period company data is unavailable"
                >
                  N/A
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!rows.length && <Empty />}
    </Panel>
  );
}
export function SalariesPanel({
  data,
  currency,
  setCurrency,
}: {
  data: DashboardData;
  currency: string;
  setCurrency: (v: string) => void;
}) {
  const order = ["ENTRY", "MID", "SENIOR", "LEAD", "EXECUTIVE"];
  const rows = [...data.salaries].sort(
    (a, b) =>
      order.indexOf(a.experience_level) - order.indexOf(b.experience_level),
  );
  return (
    <Panel
      icon={CircleDollarSign}
      title="Salary Intelligence"
      subtitle={`Annual salary benchmarks (${currency})`}
      action={
        <select
          aria-label="Salary currency"
          value={currency}
          onChange={(e) => setCurrency(e.target.value)}
        >
          {data.currencies.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      }
    >
      <div className="salary-scroll" tabIndex={0} role="region" aria-label="Salary benchmarks">
      <table className="compact-table salary-table">
        <thead>
          <tr>
            <th>Seniority</th>
            <th>Average Range · Median</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, 5).map((r) => (
            <tr key={r.experience_level}>
              <td>{label(r.experience_level)}</td>
              <td title={`Sample size: ${r.sample_size}`}>
                {money(r.avg_salary_min, currency)} –{" "}
                {money(r.avg_salary_max, currency)}
                <small>
                  Median {money(r.median_salary, currency)} · n={r.sample_size}
                </small>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
      {!rows.length && <Empty>No benchmarks in {currency}.</Empty>}
    </Panel>
  );
}
export function SourcesPanel({ data }: { data: DashboardData }) {
  const runs = data.sources.reduce((s, r) => s + r.total_runs, 0),
    success = data.sources.reduce((s, r) => s + r.successful_runs, 0);
  return (
    <Panel
      icon={ShieldCheck}
      title="Source Reliability"
      subtitle="Ingestion outcomes · available run history"
      action={
        <Badge>Success: {runs ? pct((success / runs) * 100) : "N/A"}</Badge>
      }
    >
      <div className="table-scroll">
        <table className="compact-table">
          <thead>
            <tr>
              <th>Data Source</th>
              <th>Ingestion</th>
              <th>Success</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {data.sources.map((r) => (
              <tr key={r.source}>
                <td>{r.source}</td>
                <td>{r.total_runs} runs</td>
                <td>
                  {r.total_runs
                    ? pct((r.successful_runs / r.total_runs) * 100)
                    : "N/A"}
                </td>
                <td>
                  <Status
                    status={
                      !r.total_runs
                        ? "UNKNOWN"
                        : r.successful_runs === r.total_runs
                          ? "HEALTHY"
                          : r.successful_runs
                            ? "DELAYED"
                            : "FAILED"
                    }
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
export function QualityPanel({
  data,
  monitoring,
}: {
  data: DashboardData;
  monitoring?: Monitoring;
}) {
  const v = data.validation;
  const passed = v.evaluations
    ? `${v.sources_passed} of ${v.evaluations}`
    : "N/A";
  return (
    <Panel
      icon={Database}
      title="Data Quality"
      subtitle="Data validation and quality checks"
      action={
        <Badge tone={data.validation.pass_rate === null ? "amber" : "green"}>
          Sources passing: {passed}
        </Badge>
      }
    >
      <div
        className="quality-progress"
        role="progressbar"
        aria-label="Evaluation pass rate"
        aria-valuenow={data.validation.pass_rate ?? 0}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <span style={{ width: `${data.validation.pass_rate ?? 0}%` }} />
      </div>
      <div className="quality-stats">
        <div>
          <b>{passed}</b>
          <span>Sources Passing</span>
        </div>
        <div>
          <b>{number(data.validation.records_validated)}</b>
          <span>Records Validated</span>
        </div>
        <div>
          <b>
            {monitoring?.available
              ? number(monitoring.snapshot?.summary.active_alerts_count)
              : "N/A"}
          </b>
          <span>Ops Alerts</span>
        </div>
      </div>
      {v.evaluations ? (
        <div className="warnings">
          <div>
            <TriangleAlert size={13} />
            <b>{pct(v.missing_salary_pct)}</b>Postings without salary
          </div>
          <div>
            <TriangleAlert size={13} />
            <b>{pct(v.missing_skills_pct)}</b>Postings without a recognised skill
          </div>
        </div>
      ) : (
        <Empty>No quality evaluations available.</Empty>
      )}
    </Panel>
  );
}
export function HealthPanel({ monitoring }: { monitoring?: Monitoring }) {
  const snapshot = monitoring?.snapshot;
  const states = snapshot?.summary.component_statuses;
  const age = snapshot
    ? Date.now() - Date.parse(snapshot.captured_at)
    : Infinity;
  return (
    <Panel
      icon={Activity}
      title="Platform Health"
      subtitle={
        snapshot
          ? "Last observed " + new Date(snapshot.captured_at).toLocaleString()
          : "Infrastructure and pipeline status"
      }
      action={
        <Status
          status={
            age > 3600000 ? "UNKNOWN" : snapshot?.overall_status || "UNKNOWN"
          }
        />
      }
    >
      <div className="health-content">
        <div className="health-rows">
          {[
            ["Data Ingestion", "pipeline"],
            ["Processing (Lakehouse)", "iceberg"],
            ["Analytics & API", "api"],
            ["Storage", "gold"],
          ].map(([name, key]) => {
            const state = states?.[key] || "UNKNOWN";
            return (
              <div key={key}>
                <CheckCircle2
                  size={17}
                  className={state === "HEALTHY" ? "good" : "muted"}
                />
                <span>{name}</span>
                <Status status={state} />
              </div>
            );
          })}
        </div>
        <div className="health-metrics">
          <div>
            <b>N/A</b>
            <span>Platform Uptime (30d)</span>
          </div>
          <div>
            <b>N/A</b>
            <span>API p95 Latency</span>
          </div>
        </div>
      </div>
      <span className="health-note">
        Persisted observations · historical SLA metrics unavailable
      </span>
    </Panel>
  );
}
export default function Overview({
  data,
  monitoring,
  currency,
  setCurrency,
}: {
  data: DashboardData;
  monitoring?: Monitoring;
  currency: string;
  setCurrency: (v: string) => void;
}) {
  const [metric, setMetric] = useState<
    "total_postings" | "rolling_avg" | "remote_postings_count"
  >("total_postings");
  const navigate = useNavigate();
  return (
    <>
      <Kpis data={data} />
      <IndiaPanel data={data} />
      <div className="analytics-row row-one">
        <Panel
          icon={TrendingUp}
          title="Hiring Trends"
          subtitle="Job postings over the selected reporting period"
          action={
            <>
              <Badge tone="green">
                <Delta value={comparison(data.trends)} suffix="" />
              </Badge>
              <select
                aria-label="Chart metric"
                value={metric}
                onChange={(e) => setMetric(e.target.value as typeof metric)}
              >
                <option value="total_postings">Job Postings</option>
                <option value="rolling_avg">7-day average</option>
                <option value="remote_postings_count">Remote Postings</option>
              </select>
            </>
          }
        >
          <HiringChart rows={data.trends} metric={metric} />
        </Panel>
        <Panel
          icon={Layers}
          title="Top Demanded Skills"
          subtitle="# of job postings · full generation"
        >
          <SkillsChart
            rows={data.skills}
            onSelect={(s) =>
              navigate("/skills?search=" + encodeURIComponent(s))
            }
          />
        </Panel>
        <Panel
          icon={ChartPie}
          title="Workplace Model Split"
          subtitle="All reported workplace categories"
        >
          <WorkplaceChart rows={data.workplaces} />
        </Panel>
      </div>
      <div className="analytics-row row-two">
        <CompaniesPanel data={data} />
        <SalariesPanel
          data={data}
          currency={currency}
          setCurrency={setCurrency}
        />
        <Panel
          icon={MapPin}
          title="Geographic Distribution"
          subtitle="Share of all postings · worldwide"
        >
          <GeoChart rows={data.locations} countries={data.countries} />
        </Panel>
      </div>
      <div className="analytics-row row-three">
        <SourcesPanel data={data} />
        <QualityPanel data={data} monitoring={monitoring} />
        <HealthPanel monitoring={monitoring} />
      </div>
    </>
  );
}

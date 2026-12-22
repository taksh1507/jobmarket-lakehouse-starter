import { useId, useState } from "react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  type PieLabelRenderProps,
} from "recharts";
import { geoNaturalEarth1, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import world from "world-atlas/countries-110m.json";
import type { FeatureCollection, Geometry } from "geojson";
import type { Topology, GeometryCollection } from "topojson-specification";
import type { Trend, Skill, Workplace, Location } from "../types/data";
import { dateLabel, number, label, pct, roundedShares } from "../utils/format";
import { Empty } from "../components/ui";
export const colors = ["#0754c7", "#11b8bc", "#91caff", "#c9d5e5", "#66add5"];
export function HiringChart({
  rows,
  metric = "total_postings",
}: {
  rows: Trend[];
  metric?: "total_postings" | "rolling_avg" | "remote_postings_count";
}) {
  const id = useId().replaceAll(":", "");
  return rows.length ? (
    <div
      className="line-chart"
      role="img"
      aria-label={`Daily hiring chart, ${rows.length} days, ${number(rows.reduce((a, r) => a + r.total_postings, 0))} postings`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={rows}
          margin={{ top: 12, right: 10, bottom: 0, left: -22 }}
        >
          <defs>
            <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#88c4fb" stopOpacity={0.55} />
              <stop offset="100%" stopColor="#d8eafa" stopOpacity={0.22} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="#e5ecf5" vertical={false} />
          <XAxis
            dataKey="posting_date"
            tickFormatter={dateLabel}
            minTickGap={30}
            tickLine={false}
            axisLine={{ stroke: "#d8e2ef" }}
            tick={{ fontSize: 10, fill: "#475d7e" }}
          />
          <YAxis
            tickLine={false}
            axisLine={false}
            tick={{ fontSize: 10, fill: "#475d7e" }}
            allowDecimals={false}
          />
          <Tooltip
            labelFormatter={(v) => dateLabel(String(v))}
            contentStyle={{
              borderRadius: 8,
              border: "1px solid #dce5f1",
              fontSize: 12,
            }}
          />
          <Area
            type="linear"
            dataKey={metric}
            name={
              metric === "rolling_avg"
                ? "7-day average"
                : metric === "remote_postings_count"
                  ? "Remote postings"
                  : "Job postings"
            }
            stroke="#075bdb"
            strokeWidth={2.4}
            fill={`url(#${id})`}
            isAnimationActive={false}
            activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }}
            dot={(props: { cx?: number; cy?: number; index?: number }) =>
              props.index === rows.length - 1 ? (
                <circle
                  cx={props.cx}
                  cy={props.cy}
                  r={5}
                  fill="#075bdb"
                  stroke="white"
                  strokeWidth={2}
                />
              ) : (
                <g />
              )
            }
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  ) : (
    <Empty>No hiring data within this reporting period.</Empty>
  );
}
export function SkillsChart({
  rows,
  onSelect,
}: {
  rows: Skill[];
  onSelect?: (skill: string) => void;
}) {
  const max = rows[0]?.demand_count || 1;
  return (
    <div className="skills-bars">
      {rows.slice(0, 5).map((r, i) => (
        <button
          className="skill-row"
          key={r.skill_name}
          onClick={() => onSelect?.(r.skill_name)}
          aria-label={`${r.skill_name}: ${number(r.demand_count)} postings`}
          disabled={!onSelect}
        >
          <span>{r.skill_name}</span>
          <i>
            <b
              style={{
                width: `${(r.demand_count / max) * 100}%`,
                background: [
                  "#0754c7",
                  "#4ca2d0",
                  "#70b4d9",
                  "#8ac6e1",
                  "#a7dee3",
                ][i],
              }}
            />
          </i>
          <em>{number(r.demand_count)}</em>
        </button>
      ))}
      {!rows.length && <Empty />}
    </div>
  );
}
export function WorkplaceChart({ rows }: { rows: Workplace[] }) {
  const sorted = [...rows].sort(
    (a, b) =>
      ["REMOTE", "HYBRID", "ONSITE", "UNSPECIFIED"].indexOf(a.workplace_type) -
      ["REMOTE", "HYBRID", "ONSITE", "UNSPECIFIED"].indexOf(b.workplace_type),
  );
  const total = rows.reduce((s, r) => s + r.job_count, 0);
  const shares = roundedShares(sorted.map((r) => r.job_count));
  return total ? (
    <div className="workplace-chart">
      <div
        className="donut"
        role="img"
        aria-label={rows
          .map(
            (r) =>
              `${label(r.workplace_type)} ${pct((r.job_count / total) * 100)}`,
          )
          .join(", ")}
      >
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={sorted}
              dataKey="job_count"
              nameKey="workplace_type"
              innerRadius="50%"
              outerRadius="94%"
              startAngle={90}
              endAngle={-270}
              stroke="none"
              labelLine={false}
              label={(props: PieLabelRenderProps) => {
                const share = shares[props.index] ?? 0;
                if (share < 12) return null;
                const angle = (-(Number(props.midAngle) || 0) * Math.PI) / 180;
                const radius =
                  (Number(props.innerRadius) + Number(props.outerRadius)) / 2;
                return (
                  <text
                    x={Number(props.cx) + Math.cos(angle) * radius}
                    y={Number(props.cy) + Math.sin(angle) * radius}
                    textAnchor="middle"
                    dominantBaseline="central"
                    fill={props.index === 0 ? "white" : "#123459"}
                    fontSize={9}
                    fontWeight={650}
                  >
                    {pct(share)}
                  </text>
                );
              }}
              isAnimationActive={false}
            >
              {sorted.map((r, i) => (
                <Cell key={r.workplace_type} fill={colors[i]} />
              ))}
            </Pie>
            <Tooltip
              formatter={(v, n) => [number(Number(v)), label(String(n))]}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="donut-center">
          <b>{number(total)}</b>
          <span>Jobs</span>
        </div>
      </div>
      <div className="chart-legend">
        {sorted.map((r, i) => (
          <div key={r.workplace_type}>
            <i style={{ background: colors[i] }} />
            <span>{label(r.workplace_type)}</span>
            <b>{pct(shares[i])}</b>
          </div>
        ))}
      </div>
    </div>
  ) : (
    <Empty />
  );
}
const countries = feature(
  world as unknown as Topology<{ countries: GeometryCollection }>,
  (world as unknown as Topology<{ countries: GeometryCollection }>).objects
    .countries,
) as FeatureCollection<Geometry, { name: string }>;
const projection = geoNaturalEarth1().fitExtent(
  [
    [3, 8],
    [300, 165],
  ],
  countries,
);
const path = geoPath(projection);
// Explicit, conservative mapping of supported location labels. Unrecognized
// locations are never guessed; worldwide/undisclosed records stay unlocated.
function countryId(location: string) {
  if (/India\b|Bengaluru|Bangalore|Hyderabad|Pune|Mumbai|Gurugram|Noida/.test(location))
    return "356";
  if (/Germany/.test(location)) return "276";
  if (/UK/.test(location)) return "826";
  if (/Netherlands/.test(location)) return "528";
  if (/France/.test(location)) return "250";
  if (/US\b|, CA\b|, NY\b|, TX\b/.test(location)) return "840";
  return null;
}
export function GeoChart({
  rows,
  countries: counted,
}: {
  rows: Location[];
  // Counted from every posting; rows only hold the most common locations
  countries?: { id: string; count: number }[] | null;
}) {
  const [hover, setHover] = useState("");
  const totals = new Map<string, number>();
  if (counted) for (const c of counted) totals.set(c.id, c.count);
  else
    for (const r of rows) {
      const id = countryId(r.location);
      if (id) totals.set(id, (totals.get(id) || 0) + r.job_count);
    }
  const max = Math.max(...totals.values(), 1);
  return (
    <div className="geo-chart">
      <div className="map-wrap">
        <svg
          viewBox="0 0 305 176"
          role="img"
          aria-label="Worldwide posting distribution. Country coloring includes only recognized locations; unlocated records excluded."
        >
          {countries.features
            .filter((f) => String(f.id) !== "010")
            .map((f) => {
              const count = totals.get(String(f.id));
              const title = `${f.properties.name}: ${count == null ? "No mapped records" : number(count) + " postings"}`;
              return (
                <path
                  key={String(f.id)}
                  d={path(f) || ""}
                  fill={
                    count
                      ? `hsl(${195 + (count / max) * 20} 65% ${77 - (count / max) * 38}%)`
                      : "#e3edf2"
                  }
                  stroke="white"
                  strokeWidth=".45"
                  onMouseEnter={() => setHover(title)}
                  onMouseLeave={() => setHover("")}
                >
                  <title>{title}</title>
                </path>
              );
            })}
        </svg>
        <span className="map-caption">
          {hover || "Mapped countries · all locations listed"}
        </span>
      </div>
      <div className="geo-legend" tabIndex={0} aria-label="Location shares">
        {rows.slice(0, 5).map((r, i) => (
          <div key={r.location}>
            <i style={{ background: colors[i] }} />
            <span title={r.location}>{r.location}</span>
            <b>{pct(r.pct_of_total)}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

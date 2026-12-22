import React, { Suspense, lazy, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  NavLink,
  Navigate,
  Route,
  Routes,
  useNavigate,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQueryClient,
} from "@tanstack/react-query";
import {
  House,
  TrendingUp,
  Layers,
  Building2,
  CircleDollarSign,
  MapPin,
  ShieldCheck,
  Database,
  Activity,
  Code2,
  ChartNoAxesCombined,
  Settings,
  Search,
  CalendarDays,
  ChevronDown,
  Bell,
  CheckCircle2,
  Menu,
  X,
  RefreshCw,
  TriangleAlert,
} from "lucide-react";
import "@fontsource/inter/latin-400.css";
import "@fontsource/inter/latin-500.css";
import "@fontsource/inter/latin-600.css";
import "@fontsource/inter/latin-700.css";
import "@fontsource/inter/latin-800.css";
import "../styles/theme.css";
import {
  useDashboard,
  useMonitoring,
  useLiveStatus,
  useSyncStatus,
} from "../hooks/useDashboard";
import { Badge, Empty, ErrorBoundary } from "../components/ui";
import { dateLabel } from "../utils/format";
import type { Preferences } from "../types/data";
const Overview = lazy(() => import("../components/Overview"));
const DetailPage = lazy(() => import("../pages/DetailPage"));
const nav = [
  ["overview", "Overview", House],
  ["hiring", "Hiring Trends", TrendingUp],
  ["skills", "Skills Intelligence", Layers],
  ["companies", "Company Hiring", Building2],
  ["salaries", "Salary Intelligence", CircleDollarSign],
  ["geography", "Geography & Remote", MapPin],
  ["sources", "Source Reliability", ShieldCheck],
  ["quality", "Data Quality", Database],
  ["health", "Platform Health", Activity],
  ["api", "API", Code2],
  ["reports", "Reports", ChartNoAxesCombined],
  ["settings", "Settings", Settings],
] as const;
function readPrefs(): Preferences {
  const defaults: Preferences = {
    theme: "light",
    mode: "auto",
    period: 30,
    compact: true,
    refresh: 60,
  };
  try {
    const p = JSON.parse(localStorage.getItem("jobmarket-preferences") || "{}");
    return {
      ...defaults,
      theme: ["light", "dark"].includes(p.theme) ? p.theme : defaults.theme,
      mode: ["auto", "demo", "local"].includes(p.mode) ? p.mode : defaults.mode,
      period: [7, 30, 90].includes(p.period) ? p.period : 30,
      compact: typeof p.compact === "boolean" ? p.compact : true,
      refresh: [0, 60, 300].includes(p.refresh) ? p.refresh : 60,
    };
  } catch {
    return defaults;
  }
}
function App() {
  const [prefs, setPreferences] = useState(readPrefs);
  const [currency, setCurrency] = useState("USD");
  const [range, setRange] = useState({ start: "", end: "" });
  const [draft, setDraft] = useState(range);
  const [openDates, setOpenDates] = useState(false);
  const [notifications, setNotifications] = useState(false);
  const [profile, setProfile] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [desktop, setDesktop] = useState(window.innerWidth >= 1280);
  const [search, setSearch] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const q = useDashboard(prefs.mode, currency, range, prefs.refresh);
  const mon = useMonitoring();
  const live = useLiveStatus();
  const sync = useSyncStatus();
  const lastAutomaticRange = useRef({ start: "", end: "" });
  const data = q.data;
  useEffect(() => {
    const media = window.matchMedia("(min-width:1280px)");
    const update = () => setDesktop(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  useEffect(() => {
    if (!drawer || desktop) return;
    const sidebar = document.querySelector<HTMLElement>(".sidebar");
    sidebar?.querySelector<HTMLButtonElement>(".drawer-close")?.focus();
    const trap = (e: KeyboardEvent) => {
      if (e.key !== "Tab") return;
      const elements = Array.from(
        sidebar?.querySelectorAll<HTMLElement>("a,button") || [],
      ).filter((el) => el.getClientRects().length);
      const first = elements[0],
        last = elements.at(-1);
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last?.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", trap);
    return () => {
      document.removeEventListener("keydown", trap);
      document.querySelector<HTMLButtonElement>(".mobile-menu")?.focus();
    };
  }, [drawer, desktop]);
  const setPrefs = (p: Preferences) => {
    setPreferences(p);
    try {
      localStorage.setItem("jobmarket-preferences", JSON.stringify(p));
    } catch {
      /* Storage may be disabled. */
    }
    if (p.period !== prefs.period || p.mode !== prefs.mode)
      setRange({ start: "", end: "" });
  };
  useEffect(() => {
    document.documentElement.dataset.theme = prefs.theme;
    document.documentElement.dataset.density = prefs.compact
      ? "compact"
      : "comfortable";
  }, [prefs]);
  useEffect(() => {
    if (
      data?.period.end &&
      (!range.end ||
        (range.start === lastAutomaticRange.current.start &&
          range.end === lastAutomaticRange.current.end))
    ) {
      const end = data.period.end;
      const day = new Date(end + "T12:00:00Z");
      day.setUTCDate(day.getUTCDate() - prefs.period + 1);
      const start = day.toISOString().slice(0, 10);
      if (range.start === start && range.end === end) return;
      lastAutomaticRange.current = { start, end };
      setRange({ start, end });
      setDraft({ start, end });
    }
  }, [data, range.start, range.end, prefs.period]);
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key === "k") {
        e.preventDefault();
        searchRef.current?.focus();
        setSearchOpen(true);
      }
      if (e.key === "Escape") {
        setOpenDates(false);
        setNotifications(false);
        setProfile(false);
        setDrawer(false);
        setSearchOpen(false);
      }
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  }, []);
  const suggestions =
    data && search.trim()
      ? [
          ...data.companies.map((r) => ({
            name: r.company_name,
            type: "Company",
            to: "/companies",
          })),
          ...data.skills.map((r) => ({
            name: r.skill_name,
            type: "Skill",
            to: "/skills",
          })),
          ...data.locations.map((r) => ({
            name: r.location,
            type: "Location",
            to: "/geography",
          })),
        ]
          .filter((r) => r.name.toLowerCase().includes(search.toLowerCase()))
          .slice(0, 6)
      : [];
  const freshness = data
    ? { FRESH: "Healthy", AGING: "Delayed", STALE: "Stale" }[
        data.freshness_status
      ] || "Unavailable"
    : "Unavailable";
  const refresh = () => {
    void qc.invalidateQueries();
  };
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {drawer && (
        <button
          className="drawer-backdrop"
          aria-label="Close navigation"
          onClick={() => setDrawer(false)}
        />
      )}
      <aside
        inert={!desktop && !drawer}
        role={drawer && !desktop ? "dialog" : undefined}
        aria-modal={drawer && !desktop ? true : undefined}
        aria-label="Lakehouse navigation"
        className={"sidebar " + (drawer ? "expanded" : "")}
      >
        <NavLink
          className="brand"
          to="/overview"
          onClick={() => setDrawer(false)}
        >
          <img src={import.meta.env.BASE_URL + "logo.svg"} alt="" />
          <span>
            JobMarket
            <br />
            Lakehouse
          </span>
        </NavLink>
        <button
          className="drawer-close icon-button"
          onClick={() => setDrawer(false)}
          aria-label="Close navigation"
        >
          <X />
        </button>
        <nav aria-label="Main navigation">
          {nav.map(([path, title, Icon]) => (
            <NavLink
              key={path}
              to={"/" + path}
              onClick={() => setDrawer(false)}
              className={({ isActive }) =>
                "nav-item " + (isActive ? "active" : "")
              }
            >
              <Icon size={20} strokeWidth={1.65} />
              <span>{title}</span>
            </NavLink>
          ))}
        </nav>
        <svg
          className="sidebar-waves"
          viewBox="0 0 224 250"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <path d="M0 150C85 195 122 52 224 25V250H0Z" fill="#075479" />
          <path d="M0 175C104 215 123 77 224 65V250H0Z" fill="#0096ae" />
          <path d="M0 198C97 229 138 101 224 112V250H0Z" fill="#096b91" />
          <path d="M0 222C92 247 140 140 224 155V250H0Z" fill="#0a365c" />
        </svg>
      </aside>
      <div className="workspace" inert={drawer && !desktop}>
        <header className="top-header">
          <div className="heading-group">
            <button
              className="mobile-menu icon-button"
              onClick={() => setDrawer(true)}
              aria-label="Open navigation"
            >
              <Menu />
            </button>
            <div>
              <NavLink to="/overview">
                <h1>JobMarket Lakehouse</h1>
              </NavLink>
              <p>Production Job Market Analytics Platform</p>
            </div>
          </div>
          <div className="header-controls">
            <div className="global-search">
              <Search size={16} />
              <input
                ref={searchRef}
                aria-label="Global search"
                placeholder="Search jobs, companies, skills, or regions..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setSearchOpen(true);
                }}
                onFocus={() => setSearchOpen(true)}
                onBlur={() => setTimeout(() => setSearchOpen(false), 150)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && suggestions[0]) {
                    navigate(
                      suggestions[0].to +
                        "?search=" +
                        encodeURIComponent(suggestions[0].name),
                    );
                    setSearchOpen(false);
                  }
                }}
              />
              <kbd>⌘K</kbd>
              {searchOpen && search && (
                <div
                  className="popover search-results"
                  role="listbox"
                  aria-label="Dataset search results"
                >
                  {suggestions.length ? (
                    suggestions.map((r) => (
                      <button
                        key={r.type + r.name}
                        role="option"
                        aria-selected={false}
                        onMouseDown={(e) => e.preventDefault()}
                        onClick={() => {
                          navigate(
                            r.to + "?search=" + encodeURIComponent(r.name),
                          );
                          setSearchOpen(false);
                          setSearch("");
                        }}
                      >
                        <span>{r.name}</span>
                        <small>{r.type}</small>
                      </button>
                    ))
                  ) : (
                    <Empty>
                      No matching companies, skills, or locations. Individual
                      job search is unavailable in aggregated Gold data.
                    </Empty>
                  )}
                </div>
              )}
            </div>
            <div className="popover-anchor">
              <button
                className="date-button"
                aria-expanded={openDates}
                onClick={() => {
                  setDraft(range);
                  setOpenDates(!openDates);
                  setNotifications(false);
                  setProfile(false);
                }}
              >
                <CalendarDays size={16} />
                <span>
                  {range.start && range.end
                    ? `${dateLabel(range.start)}, ${range.start.slice(0, 4)} – ${dateLabel(range.end)}, ${range.end.slice(0, 4)}`
                    : "Latest reporting period"}
                </span>
                <ChevronDown size={14} />
              </button>
              {openDates && (
                <div className="popover date-popover">
                  <h3>Reporting period</h3>
                  <p>Updates daily hiring analytics.</p>
                  <label>
                    Start date
                    <input
                      type="date"
                      aria-label="Start date"
                      value={draft.start}
                      onChange={(e) =>
                        setDraft({ ...draft, start: e.target.value })
                      }
                    />
                  </label>
                  <label>
                    End date
                    <input
                      type="date"
                      aria-label="End date"
                      value={draft.end}
                      onChange={(e) =>
                        setDraft({ ...draft, end: e.target.value })
                      }
                    />
                  </label>
                  {draft.start > draft.end && (
                    <p className="negative">End must be on or after start.</p>
                  )}
                  <div className="popover-actions">
                    <button onClick={() => setOpenDates(false)}>Cancel</button>
                    <button
                      className="primary"
                      disabled={
                        !draft.start || !draft.end || draft.start > draft.end
                      }
                      onClick={() => {
                        setRange(draft);
                        setOpenDates(false);
                      }}
                    >
                      Apply period
                    </button>
                  </div>
                </div>
              )}
            </div>
            <span
              className={`freshness ${freshness !== "Healthy" ? "not-fresh" : ""}`}
              title={
                data?.data_mode === "demo"
                  ? "Fixture generation time; does not indicate live pipeline freshness"
                  : `Generation age: ${data?.freshness_age_hours ?? "unknown"} hours`
              }
            >
              <CheckCircle2 size={16} />
              Data Freshness: {freshness}
            </span>
            <div className="popover-anchor">
              <button
                className="icon-button bell-button"
                aria-label="Notifications"
                aria-expanded={notifications}
                onClick={() => {
                  setNotifications(!notifications);
                  setOpenDates(false);
                  setProfile(false);
                }}
              >
                <Bell size={24} />
                {mon.data?.alerts.some((a) => a.state === "ACTIVE") && <i />}
              </button>
              {notifications && (
                <div className="popover notifications">
                  <h3>Monitoring notifications</h3>
                  <p>
                    Actual persisted local alerts · separate from demo analytics
                  </p>
                  {mon.isError ? (
                    <Empty>
                      Monitoring could not be loaded. Refresh to retry.
                    </Empty>
                  ) : mon.data?.available &&
                    mon.data.alerts_available === false ? (
                    <Empty>
                      Alert lifecycle state is unavailable after a demo
                      monitoring run. Run offline monitoring to refresh local
                      state.
                    </Empty>
                  ) : mon.data?.alerts.filter((a) => a.state === "ACTIVE")
                      .length ? (
                    mon.data.alerts
                      .filter((a) => a.state === "ACTIVE")
                      .slice(0, 5)
                      .map((a) => (
                        <button
                          key={a.alert_id}
                          onClick={() => {
                            navigate("/health");
                            setNotifications(false);
                          }}
                        >
                          <TriangleAlert size={17} />
                          <span>
                            <b>{a.rule_id.replaceAll("_", " ")}</b>
                            <small>
                              {a.component} · {a.severity}
                            </small>
                          </span>
                        </button>
                      ))
                  ) : (
                    <Empty>No active persisted alerts.</Empty>
                  )}
                  <button
                    onClick={() => {
                      navigate("/health");
                      setNotifications(false);
                    }}
                  >
                    View platform health →
                  </button>
                </div>
              )}
            </div>
            <div className="popover-anchor">
              <button
                className="avatar-button"
                aria-label="Workspace menu"
                aria-expanded={profile}
                onClick={() => {
                  setProfile(!profile);
                  setNotifications(false);
                  setOpenDates(false);
                }}
              >
                <span>JM</span>
                <ChevronDown size={14} />
              </button>
              {profile && (
                <div className="popover profile-menu">
                  <h3>Lakehouse workspace</h3>
                  <p>Local analytics workspace</p>
                  <button
                    onClick={() => {
                      navigate("/settings");
                      setProfile(false);
                    }}
                  >
                    <Settings size={15} />
                    Workspace settings
                  </button>
                  <button
                    onClick={() => {
                      refresh();
                      setProfile(false);
                    }}
                  >
                    <RefreshCw size={15} />
                    Refresh datasets
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main id="main-content" tabIndex={-1}>
          <div className="generation-strip">
            <div>
              {data?.data_mode === "demo" ? (
                <Badge tone="amber">Demo Data · synthetic fixtures</Badge>
              ) : (
                <Badge tone="blue">
                  {data?.data_mode === "live_public"
                    ? "Live Public Data · verified Gold"
                    : data
                      ? `${data.data_mode} · validated Gold`
                      : q.isPending
                        ? "Connecting to real data"
                        : "Real data unavailable"}
                </Badge>
              )}
              <span>
                {data
                  ? "Generation: " + data.generation_id
                  : "Connecting to the Lakehouse API"}
              </span>
            </div>
            <span>Dates filter hiring · other panels show full generation</span>
          </div>
          {data?.data_mode === "s3_synced" && (
            <details className="live-provenance">
              <summary>S3 Gold synchronization: {sync.data?.state || "status unavailable"}</summary>
              <p>Generation: {data.generation_id}. Last successful sync: {sync.data?.last_success_at || "not recorded by worker"}.</p>
              <p>Last error: {sync.data?.last_error || "none recorded"}. Polling interval: {sync.data?.interval_seconds ?? "unavailable"} seconds. Browser refresh reads the API only.</p>
            </details>
          )}
          {prefs.mode !== "demo" && data?.data_mode !== "demo" && live.data?.enabled && (
            <details
              className={
                "live-provenance " +
                (live.data.state === "LIVE" ? "" : "attention")
              }
              open={live.data.state !== "LIVE"}
            >
              <summary>
                Public feed refresh:{" "}
                {live.data.state.toLowerCase().replaceAll("_", " ")} ·{" "}
                {live.data.last_success_at
                  ? `last successful fetch ${new Date(live.data.last_success_at).toLocaleString()}`
                  : "no successful real-data fetch yet"}
              </summary>
              <p>
                {live.data.message} Feed refresh interval:{" "}
                {(live.data.interval_seconds || 21600) / 60} minutes.
                {prefs.refresh
                  ? ` Dashboard checks for new generations every ${prefs.refresh} seconds.`
                  : " Dashboard polling is set to manual refresh in Settings."}
              </p>
              {live.data.next_attempt_at && (
                <p>
                  Next scheduled attempt:{" "}
                  {new Date(live.data.next_attempt_at).toLocaleString()}
                </p>
              )}
              <ul>
                {live.data.sources.map((source) => (
                  <li key={source.source}>
                    <b>{source.source}</b> · {source.status.toLowerCase()} ·{" "}
                    {source.processed_records} records{" "}
                    {source.fetched_at &&
                      `· fetched ${new Date(source.fetched_at).toLocaleString()}`}{" "}
                    {source.error && <span>— {source.error}</span>}{" "}
                    {source.sha256 && (
                      <small>Response SHA-256: {source.sha256}</small>
                    )}
                  </li>
                ))}
              </ul>
              <p>
                {live.data.coverage} Public source attribution:{" "}
                <a
                  href="https://www.arbeitnow.com"
                  target="_blank"
                  rel="noreferrer"
                >
                  Arbeitnow
                </a>{" "}
                ·{" "}
                <a href="https://remotive.com" target="_blank" rel="noreferrer">
                  Remotive
                </a>
                .
              </p>
            </details>
          )}
          {q.isPending ? (
            <div
              className="loading-grid"
              role="status"
              aria-label="Loading dashboard"
            >
              {Array.from({ length: 8 }, (_, i) => (
                <div key={i} className="skeleton" />
              ))}
              <span className="sr-only">Loading dashboard…</span>
            </div>
          ) : q.isError ? (
            <div className="error-page" role="alert">
              <TriangleAlert size={30} />
              <h2>Data unavailable</h2>
              <p>{q.error.message}</p>
              <button onClick={refresh}>Retry connection</button>
              <button onClick={() => setPrefs({ ...prefs, mode: "demo" })}>
                Use labeled Demo Data
              </button>
              <p>
                Local data requires a validated committed Gold generation. No
                data has been silently substituted.
              </p>
            </div>
          ) : (
            data && (
              <Suspense fallback={<Empty>Loading view…</Empty>}>
                <Routes>
                  <Route
                    path="/"
                    element={<Navigate to="/overview" replace />}
                  />
                  <Route
                    path="/overview"
                    element={
                      <Overview
                        data={data}
                        monitoring={mon.data}
                        currency={currency}
                        setCurrency={setCurrency}
                      />
                    }
                  />
                  {nav.slice(1).map(([path]) => (
                    <Route
                      key={path}
                      path={"/" + path}
                      element={
                        <DetailPage
                          data={data}
                          monitoring={mon.data}
                          currency={currency}
                          setCurrency={setCurrency}
                          prefs={prefs}
                          setPrefs={setPrefs}
                          refresh={refresh}
                        />
                      }
                    />
                  ))}
                  <Route
                    path="*"
                    element={
                      <div className="error-page">
                        <h2>Page not found</h2>
                        <NavLink to="/overview">Return to overview</NavLink>
                      </div>
                    }
                  />
                </Routes>
              </Suspense>
            )
          )}
        </main>
        <footer>
          <span>
            JobMarket Lakehouse <i /> Read-only analytics · zero Athena queries
          </span>
          <button onClick={refresh}>
            <RefreshCw size={12} /> {q.isFetching ? "Refreshing…" : "Refresh"}
          </button>
        </footer>
      </div>
    </div>
  );
}
const client = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false } },
});
createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <QueryClientProvider client={client}>
        <BrowserRouter basename={import.meta.env.BASE_URL}>
          <App />
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  </React.StrictMode>,
);

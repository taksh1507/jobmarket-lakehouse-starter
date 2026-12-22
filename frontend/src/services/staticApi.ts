// Serves the API's GET requests from exported files, for hosting without a server.
type Row = Record<string, unknown>;
type Trend = { posting_date: string; total_postings: number; rolling_avg?: number };

export class StaticError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

const SEARCH_FIELDS: Record<string, string> = {
  companies: "company_name",
  skills: "skill_name",
  locations: "location",
};

export function filterTrends(rows: Trend[], start: string, end: string) {
  const kept = rows.filter(
    (r) => (!start || r.posting_date >= start) && (!end || r.posting_date <= end),
  );
  return kept.map((row, i) => {
    const window = kept.slice(Math.max(0, i - 6), i + 1);
    const total = window.reduce((sum, r) => sum + r.total_postings, 0);
    return { ...row, rolling_avg: Math.round((total / window.length) * 100) / 100 };
  });
}

export function selectRecords(
  dataset: string,
  rows: Row[],
  params: URLSearchParams,
) {
  const search = (params.get("search") || "").trim().toLowerCase();
  const category = (params.get("category") || "").toLowerCase();
  const sort = params.get("sort") || "";
  const offset = Number(params.get("offset") || 0);
  const limit = Number(params.get("limit") || 20);
  const field = SEARCH_FIELDS[dataset];
  let found = rows.filter(
    (r) =>
      (!search || !field || String(r[field]).toLowerCase().includes(search)) &&
      (!category ||
        category === "all" ||
        String(r.skill_category).toLowerCase() === category),
  );
  if (sort) {
    const key = sort.replace(/^-/, "");
    const direction = sort.startsWith("-") ? -1 : 1;
    found = [...found].sort((a, b) => {
      const x = a[key] ?? "";
      const y = b[key] ?? "";
      return typeof x === "number" && typeof y === "number"
        ? direction * (x - y)
        : direction * String(x).localeCompare(String(y));
    });
  }
  return {
    data: found.slice(offset, offset + limit),
    meta: {
      total: found.length,
      offset,
      limit,
      has_next: offset + limit < found.length,
    },
  };
}

export async function staticRequest<T>(
  path: string,
  signal?: AbortSignal,
): Promise<T> {
  const url = new URL(path, "http://static");
  const params = url.searchParams;
  if (params.get("mode"))
    throw new StaticError(503, "Only live data is published on this site.");
  const read = async (name: string) => {
    const response = await fetch(`${import.meta.env.BASE_URL}data/${name}.json`, {
      signal,
      cache: "no-cache",
    });
    if (!response.ok)
      throw new StaticError(response.status, "This data has not been published.");
    return response.json();
  };
  const currency = /^[A-Z]{3}$/.test(params.get("currency") || "")
    ? params.get("currency")
    : "USD";

  if (url.pathname === "/api/v1/dashboard") {
    const body = await read(`dashboard-${currency}`);
    body.trends = filterTrends(
      body.all_trends,
      params.get("start_date") || "",
      params.get("end_date") || "",
    );
    return body as T;
  }
  if (url.pathname === "/api/v1/monitoring") return read("monitoring");
  if (url.pathname === "/api/v1/live/status") {
    const body = await read("live-status");
    // Scheduled builds can start late, so allow two hours before warning
    if (Date.now() - Date.parse(body.next_attempt_at) > 7_200_000) {
      body.state = "WORKER_STALE";
      body.message = "The scheduled data update is overdue.";
    }
    return body as T;
  }
  const records = url.pathname.match(/^\/api\/v1\/dashboard\/records\/(\w+)$/);
  if (records) {
    const dataset = records[1];
    const rows = await read(
      dataset === "salaries" ? `records-salaries-${currency}` : `records-${dataset}`,
    );
    return selectRecords(dataset, rows, params) as T;
  }
  throw new StaticError(404, "This endpoint needs the API server.");
}

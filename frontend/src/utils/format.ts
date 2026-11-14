export const number = (n: number | null | undefined) =>
  n == null ? "N/A" : new Intl.NumberFormat("en-US").format(n);
export const pct = (n: number | null | undefined, digits = 1) =>
  n == null ? "N/A" : `${n.toFixed(digits)}%`;
export const money = (n: number | null | undefined, currency: string) =>
  n == null
    ? "N/A"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency,
        maximumFractionDigits: 0,
      }).format(n);
export const label = (s: string) =>
  ({
    ONSITE: "On-site",
    ON_SITE: "On-site",
    REMOTE: "Remote",
    HYBRID: "Hybrid",
    UNSPECIFIED: "Unspecified",
    ENTRY: "Entry-level",
    MID: "Mid-level",
    SENIOR: "Senior",
    LEAD: "Lead",
    EXECUTIVE: "Executive",
  })[s] || s;
export const dateLabel = (s: string) =>
  new Date(s + "T12:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
export function download(name: string, content: string, type = "text/csv") {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function csv(rows: Record<string, unknown>[]) {
  if (!rows.length) return "";
  const keys = Object.keys(rows[0]);
  const quote = (v: unknown) => {
    const s = Array.isArray(v) ? v.join("; ") : String(v ?? "");
    return (
      '"' + (/^[=+@\-\t\r]/.test(s) ? "'" : "") + s.replaceAll('"', '""') + '"'
    );
  };
  return [
    keys.map(quote).join(","),
    ...rows.map((r) => keys.map((k) => quote(r[k])).join(",")),
  ].join("\r\n");
}
export function velocity(
  rows: { total_postings: number; posting_date: string }[],
) {
  if (!rows.length) return null;
  const days =
    (Date.parse(rows.at(-1)!.posting_date) - Date.parse(rows[0].posting_date)) /
      86400000 +
    1;
  return (rows.reduce((s, r) => s + r.total_postings, 0) / days) * 7;
}
export function comparison(
  rows: { total_postings: number; posting_date: string }[],
) {
  if (rows.length < 14) return null;
  const end = Date.parse(rows.at(-1)!.posting_date);
  const available = new Set(rows.map((row) => Date.parse(row.posting_date)));
  if (
    !Array.from({ length: 14 }, (_, i) => end - i * 86400000).every((day) =>
      available.has(day),
    )
  )
    return null;
  const sum = (from: number, to: number) =>
    rows
      .filter((r) => {
        const ago = (end - Date.parse(r.posting_date)) / 86400000;
        return ago >= from && ago < to;
      })
      .reduce((s, r) => s + r.total_postings, 0);
  const old = sum(7, 14);
  return old ? ((sum(0, 7) - old) / old) * 100 : null;
}

/** Largest remainder shares keep displayed tenths summing to exactly 100%. */
export function roundedShares(counts: number[]): number[] {
  const total = counts.reduce((sum, count) => sum + count, 0);
  if (!total) return counts.map(() => 0);
  const raw = counts.map((count) => (count / total) * 1000);
  const units = raw.map(Math.floor);
  const remainder = 1000 - units.reduce((sum, value) => sum + value, 0);
  const order = raw
    .map((value, index) => ({ index, fraction: value - units[index] }))
    .sort((a, b) => b.fraction - a.fraction);
  for (let i = 0; i < remainder; i++) units[order[i].index]++;
  return units.map((value) => value / 10);
}

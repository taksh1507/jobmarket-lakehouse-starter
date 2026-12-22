import { describe, expect, it } from "vitest";
import { filterTrends, selectRecords } from "./staticApi";

describe("static data", () => {
  it("filters dates and recomputes the rolling average", () => {
    const rows = [1, 2, 3].map((n) => ({
      posting_date: `2026-12-0${n}`,
      total_postings: n * 10,
    }));
    expect(filterTrends(rows, "2026-12-02", "").map((r) => r.rolling_avg)).toEqual([20, 25]);
  });
  it("searches, sorts and pages records", () => {
    const rows = [
      { company_name: "Paytm", total_postings: 5 },
      { company_name: "Okta", total_postings: 9 },
      { company_name: "Payco", total_postings: 7 },
    ];
    const result = selectRecords(
      "companies",
      rows,
      new URLSearchParams({ search: "pay", sort: "-total_postings", limit: "1" }),
    );
    expect(result.data).toEqual([rows[2]]);
    expect(result.meta).toMatchObject({ total: 2, has_next: true });
  });
});

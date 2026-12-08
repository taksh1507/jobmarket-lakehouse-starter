import { describe, it, expect } from "vitest";
import { csv, velocity, comparison, money, pct, roundedShares } from "./format";
describe("analytical presentation", () => {
  it("uses calendar days for weekly velocity, including missing days", () =>
    expect(
      velocity([
        { posting_date: "2026-01-01", total_postings: 10 },
        { posting_date: "2026-01-07", total_postings: 11 },
      ]),
    ).toBe(21));
  it("returns unavailable for an empty period", () =>
    expect(velocity([])).toBeNull());
  it("does not invent previous-period change", () =>
    expect(
      comparison([{ posting_date: "2026-01-01", total_postings: 10 }]),
    ).toBeNull());
  it("compares complete adjacent 7-day windows", () => {
    const rows = Array.from({ length: 14 }, (_, i) => ({
      posting_date: `2026-01-${String(i + 1).padStart(2, "0")}`,
      total_postings: i < 7 ? 10 : 20,
    }));
    expect(comparison(rows)).toBe(100);
  });
  it("isolates currency formatting", () => {
    expect(money(80000, "USD")).toBe("$80,000");
    expect(money(80000, "EUR")).toBe("€80,000");
  });
  it("does not format missing quality as healthy", () =>
    expect(pct(null)).toBe("N/A"));
  it("escapes CSV and spreadsheet formulas", () => {
    expect(csv([{ name: '=IMPORT("x")', count: 2 }])).toContain(
      '"\'=IMPORT(""x"")"',
    );
  });
  it("exports empty selection without fabricated data", () =>
    expect(csv([])).toBe(""));
});

it("rounds displayed shares to exactly 100 percent", () => {
  const shares = roundedShares([1, 1, 1]);
  expect(shares).toEqual([33.4, 33.3, 33.3]);
  expect(shares.reduce((a, b) => a + Math.round(b * 10), 0)).toBe(1000);
});
it("does not compare incomplete reporting windows", () => {
  const rows = Array.from({ length: 14 }, (_, i) => ({
    posting_date: `2026-01-${String(i === 13 ? 20 : i + 1).padStart(2, "0")}`,
    total_postings: 10,
  }));
  expect(comparison(rows)).toBeNull();
});

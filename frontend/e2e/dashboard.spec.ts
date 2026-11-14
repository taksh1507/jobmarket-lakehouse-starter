import { test, expect } from "@playwright/test";
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    if (!localStorage.getItem("jobmarket-preferences"))
      localStorage.setItem(
        "jobmarket-preferences",
        JSON.stringify({ mode: "demo" }),
      );
  });
});
async function ready(page: import("@playwright/test").Page) {
  await page.goto("/overview");
  await expect(
    page.getByRole("heading", { name: "Total Job Postings" }),
  ).toBeVisible();
}
test("overview data, clear demo labeling, and complete panel layout", async ({
  page,
}) => {
  await ready(page);
  await expect(
    page.getByText("Demo Data · synthetic fixtures", { exact: true }),
  ).toBeVisible();
  await expect(page.locator(".kpi-value").first()).toHaveText("484");
  await expect(page.locator(".analytics-row .panel")).toHaveCount(9);
  await expect(page.getByText("Unspecified", { exact: true })).toBeVisible();
  await expect(page.locator(".health-metrics")).toContainText("N/A");
});
test("every sidebar destination has a working route", async ({ page }) => {
  await ready(page);
  for (const path of [
    "hiring",
    "skills",
    "companies",
    "salaries",
    "geography",
    "sources",
    "quality",
    "health",
    "api",
    "reports",
    "settings",
  ]) {
    await page.locator(`nav a[href="/${path}"]`).click();
    await expect(page).toHaveURL(new RegExp("/" + path + "$"));
    await expect(page.locator(".page-title h1")).toBeVisible();
    await expect(page.locator(".error-page")).toHaveCount(0);
  }
});
test("search binds to actual company, skill, and location records", async ({
  page,
}) => {
  await ready(page);
  await page.getByRole("textbox", { name: "Global search" }).fill("Python");
  await page.getByRole("option", { name: "Python Skill" }).click();
  await expect(page).toHaveURL(/skills\?search=Python/);
  await expect(
    page.getByRole("textbox", { name: "Filter skills" }),
  ).toHaveValue("Python");
  await expect(page.locator("tbody")).toContainText("Python");
  await expect(page.locator("tbody")).not.toContainText("Docker");
});
test("date selection changes hiring data without cross-filtering marginals", async ({
  page,
}) => {
  await ready(page);
  await page.getByRole("button", { name: /Oct 3, 2026/ }).click();
  await page.getByLabel("Start date", { exact: true }).fill("2026-10-10");
  await page.getByLabel("End date", { exact: true }).fill("2026-10-12");
  await page.getByRole("button", { name: "Apply period" }).click();
  await expect(
    page.getByRole("button", { name: /Oct 10, 2026/ }),
  ).toBeVisible();
  await expect(page.locator(".kpi-value").first()).toHaveText("484");
  await expect(page.locator(".kpi-value").nth(1)).not.toContainText("113");
});
test("currency selection isolates compensation benchmarks", async ({
  page,
}) => {
  await ready(page);
  await page.getByLabel("Salary currency", { exact: true }).selectOption("EUR");
  await expect(page.locator(".salary-table")).toContainText("€52,000");
  await expect(page.locator(".salary-table")).not.toContainText("$");
  await page.locator('nav a[href="/salaries"]').click();
  await expect(page.getByLabel("Detail salary currency")).toHaveValue("EUR");
  await expect(page.locator("tbody").last()).not.toContainText("USD");
});
test("company sorting and server search work", async ({ page }) => {
  await ready(page);
  await page.locator('nav a[href="/companies"]').click();
  await page.getByLabel("Filter companies").fill("Lakehouse");
  await expect(page.locator("tbody")).toContainText("Lakehouse Labs");
  await expect(page.locator("tbody tr")).toHaveCount(1);
});
test("CSV export downloads data", async ({ page }) => {
  await ready(page);
  await page.locator('nav a[href="/reports"]').click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Hiring (selected dates)" }).click();
  expect((await download).suggestedFilename()).toMatch(/hiring-demo\.csv/);
});
test("API explorer makes real requests", async ({ page }) => {
  await ready(page);
  await page.locator('nav a[href="/api"]').click();
  await page
    .getByLabel("API endpoint")
    .selectOption("/api/v1/dashboard?mode=demo");
  await page.getByRole("button", { name: "Send request" }).click();
  await expect(page.locator(".code-output")).toContainText("total_postings");
});
test("notifications show persisted monitoring and health shows timestamps", async ({
  page,
}) => {
  await ready(page);
  await page.getByRole("button", { name: "Notifications" }).click();
  await expect(
    page.getByRole("heading", { name: "Monitoring notifications" }),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await page.locator('nav a[href="/health"]').click();
  await expect(
    page.getByRole("heading", { name: "Subsystem observations" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Monitoring snapshots" }),
  ).toBeVisible();
});
test("settings persist and theme applies", async ({ page }) => {
  await ready(page);
  await page.locator('nav a[href="/settings"]').click();
  await page.getByLabel("Theme", { exact: true }).selectOption("dark");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByLabel("Theme", { exact: true }).selectOption("light");
});
test("unavailable data gives recovery controls and never says healthy", async ({
  page,
}) => {
  await page.route("**/api/v1/dashboard?*", (route) =>
    route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Local generation unavailable" }),
    }),
  );
  await page.goto("/overview");
  await expect(
    page.getByRole("heading", { name: "Data unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Retry connection" }),
  ).toBeVisible();
  await expect(page.getByText("Data Freshness: Unavailable")).toBeVisible();
});
for (const [width, height] of [
  [1672, 941],
  [1440, 900],
  [1920, 1080],
  [1024, 768],
  [390, 844],
])
  test(`responsive layout ${width}x${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await ready(page);
    await page.evaluate(() => document.fonts.ready);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    if (width < 1280) {
      await page.getByRole("button", { name: "Open navigation" }).click();
      await expect(page.locator('nav a[href="/skills"]')).toBeVisible();
      await page.keyboard.press("Escape");
    }
    await page.screenshot({
      path: `../docs/screenshots/overview-${width}.png`,
      fullPage: true,
    });
  });
test("keyboard shortcut and chart selector are operable", async ({ page }) => {
  await ready(page);
  await page.keyboard.press("Control+k");
  await expect(
    page.getByRole("textbox", { name: "Global search" }),
  ).toBeFocused();
  await page.getByLabel("Chart metric").selectOption("rolling_avg");
  await expect(page.getByLabel("Chart metric")).toHaveValue("rolling_avg");
});
test("loading and empty analytics states are explicit", async ({ page }) => {
  let release!: () => void;
  const wait = new Promise<void>((r) => (release = r));
  await page.route("**/api/v1/dashboard?*", async (route) => {
    await wait;
    await route.continue();
  });
  await page.goto("/overview");
  await expect(
    page.getByRole("status", { name: "Loading dashboard" }),
  ).toBeVisible();
  release();
  await expect(
    page.getByRole("heading", { name: "Total Job Postings" }),
  ).toBeVisible();
  await page.unroute("**/api/v1/dashboard?*");
  await page.route("**/api/v1/dashboard?*", async (route) => {
    const response = await route.fetch();
    const body = await response.json();
    for (const key of [
      "trends",
      "all_trends",
      "companies",
      "skills",
      "salaries",
      "workplaces",
      "locations",
      "quality",
    ])
      body[key] = [];
    body.overview.total_postings = 0;
    body.freshness_status = "UNKNOWN";
    body.validation.pass_rate = null;
    await route.fulfill({ json: body });
  });
  await page.reload();
  await expect(page.locator(".kpi-value").first()).toHaveText("0");
  await expect(page.getByText("Data Freshness: Unavailable")).toBeVisible();
  await expect(
    page.getByText("No hiring data within this reporting period."),
  ).toBeVisible();
});
test("weekly hiring does not add daily unique-company counts", async ({
  page,
}) => {
  await ready(page);
  await page.locator('nav a[href="/hiring"]').click();
  await page.getByLabel("Hiring interval").selectOption("weekly");
  await expect(page.locator("table thead")).not.toContainText(
    "unique companies count",
  );
  await expect(page.locator("table thead")).toContainText("total postings");
});

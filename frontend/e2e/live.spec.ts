import { test, expect } from "@playwright/test";
test.beforeEach(async ({ page }) => {
  await page.route("**/api/v1/dashboard?*", (route) =>
    route.request().url().includes("mode=demo")
      ? route.continue()
      : route.fulfill({
          status: 503,
          contentType: "application/json",
          body: JSON.stringify({
            detail: "No validated real generation is available.",
          }),
        }),
  );
  await page.route("**/api/v1/live/status", (route) =>
    route.fulfill({
      json: {
        enabled: true,
        state: "BLOCKED",
        message: "Feed access blocked by network policy.",
        sources: [
          {
            source: "arbeitnow",
            status: "FAILED",
            processed_records: 0,
            error: "NETWORK_POLICY: provider access blocked.",
          },
        ],
        last_success_at: null,
      },
    }),
  );
});
test("default dashboard refuses demo fallback when public ingestion is blocked", async ({
  page,
}) => {
  await page.goto("/overview");
  await expect(
    page.getByRole("heading", { name: "Data unavailable" }),
  ).toBeVisible();
  await expect(
    page.getByText("Real data unavailable", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText(/no successful real-data fetch yet/),
  ).toBeVisible();
  await expect(page.getByText(/NETWORK_POLICY/).first()).toBeVisible();
  await expect(page.locator(".kpi-value")).toHaveCount(0);
  await page.screenshot({
    path: "../docs/screenshots/live-network-blocked.png",
    fullPage: true,
  });
});
test("explicit demo is still labeled and independently accessible", async ({
  page,
}) => {
  await page.goto("/overview");
  await expect(
    page.getByRole("heading", { name: "Data unavailable" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Use labeled Demo Data" }).click();
  await expect(
    page.getByText("Demo Data · synthetic fixtures", { exact: true }),
  ).toBeVisible();
  await expect(page.locator(".kpi-value").first()).toHaveText("484");
});

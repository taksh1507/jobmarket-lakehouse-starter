import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("real S3 generation matches API, responsive layout and accessibility", async ({ page, request }) => {
  test.skip(!process.env.JOBMARKET_VERIFY_S3, "Requires an explicitly selected real local S3 cache");
  const response = await request.get("/api/v1/dashboard");
  expect(response.ok()).toBeTruthy();
  const data = await response.json();
  expect(data.data_mode).toBe("s3_synced");
  expect(data.validation.is_valid).toBe(true);
  await page.goto("/overview");
  await expect(page.getByText("s3_synced · validated Gold", {exact:true})).toBeVisible();
  await expect(page.locator(".kpi-value").first()).toHaveText(data.overview.total_postings.toLocaleString("en-US"));
  await expect(page.locator(".kpi-value").nth(3)).toHaveText(data.skills[0].skill_name);
  await expect(page.locator(".health-metrics")).toContainText("N/A");
  await expect(page.getByText(/Public feed refresh:/)).toHaveCount(0);
  await page.getByText(/S3 Gold synchronization:/).click();
  await expect(page.locator("details.live-provenance p").first()).toContainText(data.generation_id);
  await expect(page.locator("details.live-provenance p").first()).toBeVisible();
  for (const width of [1672, 1024, 390]) {
    await page.setViewportSize({width, height:width === 390 ? 844 : 941});
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const results = await new AxeBuilder({page}).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
    expect(results.violations.map(v => ({id:v.id, nodes:v.nodes.map(n => n.target)}))).toEqual([]);
    await page.screenshot({path:`../docs/screenshots/s3-real-${width}.png`, fullPage:true});
  }
  await page.goto("/companies");
  await expect(page.getByText(data.companies[0].company_name, {exact:true}).first()).toBeVisible();
});

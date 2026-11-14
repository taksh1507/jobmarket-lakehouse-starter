import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    if (!localStorage.getItem("jobmarket-preferences"))
      localStorage.setItem(
        "jobmarket-preferences",
        JSON.stringify({ mode: "demo" }),
      );
  });
});
for (const scenario of ["overview", "settings", "mobile", "dark"])
  test(`accessibility ${scenario}`, async ({ page }) => {
    if (scenario === "mobile")
      await page.setViewportSize({ width: 390, height: 844 });
    if (scenario === "dark")
      await page.addInitScript(() =>
        localStorage.setItem(
          "jobmarket-preferences",
          JSON.stringify({ theme: "dark", mode: "demo" }),
        ),
      );
    await page.goto(scenario === "settings" ? "/settings" : "/overview");
    await expect(
      page.locator(".badge").filter({hasText: "Demo Data · synthetic fixtures"}),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", {
        name:
          scenario === "settings"
            ? "Workspace preferences"
            : "Total Job Postings",
      }),
    ).toBeVisible();
    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(
      results.violations.map((v) => ({
        id: v.id,
        nodes: v.nodes.map((n) => n.target),
      })),
    ).toEqual([]);
  });

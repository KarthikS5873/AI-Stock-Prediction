import { test, expect } from "@playwright/test";
test("new investor", async ({ page }) => {
  const trained = process.env.E2E_TRAINED === "1";
  await page.route(/api\/v1\/(index|news|screener|funds|stocks)/, (r) =>
    trained && r.request().url().includes("screener")
      ? r.continue()
      : r.fulfill({
          json: { data: [], status: "unavailable", source: "test fixture" },
        }),
  );
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.goto("/");
  await page.screenshot({ path: "test-results/login.png" });
  await click("Create account");
  await page
    .getByLabel("Email address")
    .fill("test" + Date.now() + "@example.com");
  await page.getByLabel("Password").fill("workflow-test-only");
  await click("Create account");
  await page.locator("select").first().waitFor();
  for (const field of await page.locator("select").all())
    await field.selectOption("2");
  await click("See risk profile");
  await expect(page.getByText("Balanced · 50/100")).toBeVisible();
  if (trained) {
    await page.getByRole("link", { name: "NIFTY 50" }).click();
    for (const ticker of ["TCS", "INFY"])
      await page.getByLabel(/Choose up to/).selectOption(ticker);
    await click("Run comparison");
    await expect(page.getByText("Target 90% range")).toBeVisible({
      timeout: 30000,
    });
    await expect(
      page.getByRole("table").first().locator("tbody tr"),
    ).toHaveCount(2);
    if (process.env.E2E_DIRECTION === "1") {
      await expect(
        page
          .getByRole("table")
          .first()
          .getByText(/correct on .* historical forecasts/),
      ).toHaveCount(2);
    }
    await page.screenshot({ path: "test-results/comparison.png" });
  }
  await page.getByRole("link", { name: "Portfolio", exact: true }).click();
  await page.getByLabel("New portfolio name").fill("Education");
  await click("Create portfolio");
  await page.getByLabel("NSE symbol").fill("TCS");
  await page.getByLabel("Shares").fill("2");
  await page.getByLabel(/Average cost/).fill("100");
  if (!trained)
    await page.route("**/api/v1/portfolios/*", async (route) => {
      if (route.request().method() === "GET")
        return route.fulfill({ json: { positions: [], transactions: [] } });
      return route.continue();
    });
  const response = page.waitForResponse((r) => r.request().method() === "PUT");
  await click("Save holding");
  expect((await response).ok()).toBeTruthy();
  if (trained) {
    await expect(
      page.getByText("5-session forecast", { exact: true }),
    ).toBeVisible({ timeout: 30000 });
    await page.getByLabel("Entry type").selectOption("buy");
    await page.getByLabel("NSE symbol").fill("INFY");
    await page.getByLabel("Shares").fill("3");
    await page.getByLabel(/Trade price/).fill("1300");
    await click("Record buy");
    await expect(
      page.getByRole("link", { name: "INFY", exact: true }),
    ).toBeVisible({ timeout: 30000 });
    await expect(
      page.getByText("5-session forecast", { exact: true }),
    ).toBeVisible();
    await page.screenshot({
      path: "test-results/portfolio.png",
      fullPage: true,
    });
  }
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(
    page.getByRole("heading", { name: "Portfolio", exact: true }),
  ).toBeVisible();
  await click("Sign out");
  await expect(page.getByText("Welcome back")).toBeVisible();
});

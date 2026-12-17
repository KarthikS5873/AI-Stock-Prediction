import { test, expect } from "@playwright/test";
test("new investor", async ({ page }) => {
  await page.route(/api\/v1\/(index|news|screener|funds|stocks)/, (r) =>
    r.fulfill({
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
  await page.getByRole("link", { name: "Portfolio", exact: true }).click();
  await page.getByLabel("New portfolio name").fill("Education");
  await click("Create portfolio");
  await page.getByLabel("NSE symbol").fill("TCS");
  await page.getByLabel("Shares").fill("2");
  await page.getByLabel(/Average cost/).fill("100");
  await page.route("**/api/v1/portfolios/*", async (route) => {
    if (route.request().method() === "GET")
      return route.fulfill({ json: { positions: [], transactions: [] } });
    return route.continue();
  });
  const response = page.waitForResponse((r) => r.request().method() === "PUT");
  await click("Save holding");
  expect((await response).ok()).toBeTruthy();
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(
    page.getByRole("heading", { name: "Portfolio", exact: true }),
  ).toBeVisible();
  await click("Sign out");
  await expect(page.getByText("Welcome back")).toBeVisible();
});

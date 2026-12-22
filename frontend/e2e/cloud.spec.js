import { test, expect } from "@playwright/test";

test("hosted auth forwards the session, subscribes, lists private files and invokes the function", async ({
  page,
}) => {
  const id = "11111111-1111-4111-8111-111111111111";
  const user = {
    id,
    email: "owner@example.com",
    role: "authenticated",
    aud: "authenticated",
  };
  const token = "test-session";
  let authorized = false,
    subscribed = false,
    folder,
    invoked;
  await page.routeWebSocket(/realtime\/v1/, (ws) => {
    ws.onMessage(() => {
      subscribed = true;
    });
  });
  await page.route("**/api/v1/**", async (route) => {
    const path = new URL(route.request().url()).pathname.slice(7);
    let json = { data: [], status: "unavailable", source: "test" };
    if (path === "/health")
      json = { auth: "Supabase", supabase_url: "http://127.0.0.1:5187" };
    if (path === "/profile") {
      authorized =
        route.request().headers().authorization === "Bearer " + token;
      json = {
        name: "Owner",
        email: user.email,
        risk: { category: "Balanced", score: 50 },
        cuts: [20, 40, 60, 80],
      };
    }
    if (path === "/portfolios") json = [{ id, name: "Example" }];
    if (path === "/portfolios/" + id)
      json = { positions: [], transactions: [] };
    if (path === "/watchlist" || path.startsWith("/predictions")) json = [];
    await route.fulfill({ json });
  });
  await page.route("**/auth/v1/**", (route) =>
    route.fulfill({
      json: {
        user,
        access_token: token,
        refresh_token: "test-refresh",
        token_type: "bearer",
        expires_in: 3600,
      },
    }),
  );
  await page.route("**/storage/v1/**", (route) => {
    folder = route.request().postDataJSON().prefix;
    return route.fulfill({ json: [] });
  });
  await page.route("**/functions/v1/portfolio-summary", (route) => {
    invoked = route.request().postDataJSON().portfolioId;
    return route.fulfill({ json: { basis: 0, count: 0 } });
  });
  await page.goto("/");
  await page.getByLabel("Email address").fill(user.email);
  await page.getByLabel("Password", { exact: true }).fill("local-only-test");
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.getByRole("link", { name: "Portfolio", exact: true }).click();
  await page.getByText("Cost concentration").click();
  await page.getByRole("button", { name: "Calculate concentration" }).click();
  await expect(page.getByText(/0 holdings/)).toBeVisible();
  await expect.poll(() => folder).toMatch(new RegExp("^" + id + "/?$"));
  expect(invoked).toBe(id);
  expect(authorized).toBe(true);
  await expect.poll(() => subscribed).toBe(true);
});

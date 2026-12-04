import { test, expect } from "@playwright/test";
test("connects to the actual local API and loads saved history", async ({
  page,
}) => {
  await page.goto("/workspace/");
  await page.getByRole("button", { name: "Connect local engine" }).click();
  await expect(page.getByRole("button", { name: "Disconnect" })).toBeVisible({ timeout: 15000 });
  await expect(page.getByText("connected", { exact: true })).toBeVisible();
  await expect(
    page.getByText("Recent local runs", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Disconnect" }).click();
  await expect(page.getByText("disconnected", { exact: true })).toBeVisible();
});
test("demo and disconnected live workspace", async ({ page }) => {
  await page.goto("/");
  await page
    .getByRole("link", { name: "Explore the demo", exact: true })
    .click();
  await expect(page.getByText(/not a live AI run/)).toBeVisible();
  await page.getByRole("tab", { name: "Patch review" }).click();
  await expect(page.getByLabel("Patch diff")).toContainText(
    "range(start, end + 1)",
  );
  const lines = page.getByLabel("Patch diff").locator(":scope > span");
  const first = await lines.nth(0).boundingBox();
  const last = await lines.nth(5).boundingBox();
  expect(last!.y).toBeGreaterThan(first!.y);
  await page.goto("/workspace/");
  await expect(
    page.getByRole("button", { name: "Connect local engine" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Start debugging run" }),
  ).toBeDisabled();
});
test("primary routes and mobile navigation", async ({ page }) => {
  for (const route of [
    "/",
    "/demo/",
    "/workspace/",
    "/runs/",
    "/runs/sample/",
    "/benchmarks/",
    "/docs/",
  ]) {
    await page.goto(route);
    await expect(page.locator("h1")).toBeVisible();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByLabel("Toggle navigation").click();
  await page.getByRole("link", { name: "Documentation", exact: true }).click();
  await expect(page.locator("h1")).toHaveText("Run it on your machine.");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
});

test("capture desktop and mobile views", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/");
  await page.screenshot({
    path: "../../docs/images/landing-desktop.png",
    fullPage: true,
  });
  await page.goto("/demo/");
  await page.getByRole("tab", { name: "Patch review" }).click();
  await page.screenshot({
    path: "../../docs/images/demo-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.screenshot({
    path: "../../docs/images/landing-mobile.png",
    fullPage: true,
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
});

test("recorded benchmark charts, filters, case inspection and JSONL export", async ({
  page,
}) => {
  await page.goto("/benchmarks/");
  await expect(
    page.getByText("Prerecorded local experiment", { exact: true }),
  ).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(28);
  await expect(page.locator("svg.recharts-surface").first()).toBeVisible();
  await expect
    .poll(async () => {
      const box = await page
        .locator(".recharts-bar-rectangle")
        .first()
        .boundingBox();
      return box?.height || 0;
    })
    .toBeGreaterThan(0);
  await page
    .locator(".chart")
    .screenshot({ path: "../../docs/images/benchmarks-chart.png" });
  await page.screenshot({
    path: "../../docs/images/benchmarks-desktop.png",
    fullPage: true,
  });
  await page
    .getByRole("combobox", { name: "Strategy", exact: true })
    .selectOption("full");
  await expect(page.locator("tbody tr")).toHaveCount(7);
  await page
    .getByRole("combobox", { name: "Outcome", exact: true })
    .selectOption("failed");
  await expect(page.locator("tbody tr")).toHaveCount(2);
  await page
    .getByRole("combobox", { name: "Case", exact: true })
    .selectOption("validation");
  await expect(page.locator("tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "validation", exact: true }).click();
  await expect(
    page.getByRole("heading", {
      name: "validation · MODEL_OUTPUT_INVALID",
      exact: true,
    }),
  ).toBeVisible();
  const file = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSONL", exact: true }).click();
  expect((await file).suggestedFilename()).toBe("bugtrace-results.jsonl");
});

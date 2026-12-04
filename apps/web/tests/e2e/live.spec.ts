import { test, expect } from "@playwright/test";

test("real model repair streams events, persists results and requires export approval", async ({
  page,
  request,
}) => {
  test.skip(
    process.env.BUGTRACE_LIVE_E2E !== "1",
    "Set BUGTRACE_LIVE_E2E=1 with local Ollama and Docker",
  );
  test.setTimeout(300000);
  await page.goto("/workspace/");
  await page.getByRole("button", { name: "Connect local engine" }).click();
  // Connection includes Docker (5s) and Ollama (3s) readiness probes.
  // Allow the client's 10s request deadline to finish before asserting readiness.
  await expect(page.getByRole("button", { name: "Disconnect" })).toBeVisible({ timeout: 15000 });
  await page
    .getByLabel("Installed local model")
    .selectOption(process.env.BUGTRACE_MODEL || "qwen2.5-coder:3b");
  const eventStream = page.waitForResponse(
    (response) =>
      response.url().includes("/events") && response.status() === 200,
  );
  await page.getByRole("button", { name: "Run included example" }).click();
  const stream = await eventStream;
  expect(stream.headers()["content-type"]).toContain("text/event-stream");
  await page.getByRole("tab", { name: "Timeline" }).click();
  await expect(
    page.getByText("prepare repository", { exact: true }).first(),
  ).toBeVisible();
  await expect(page.locator(".run-bar")).toContainText("VERIFIED_FIX", {
    timeout: 240000,
  });
  const id = new URL(page.url()).searchParams.get("id");
  expect(id).toBeTruthy();
  const health = await (
    await request.get("http://127.0.0.1:8000/api/v1/health")
  ).json();
  const headers = { "X-BugTrace-Token": health.token };
  const run = await (
    await request.get(`http://127.0.0.1:8000/api/v1/runs/${id}`, { headers })
  ).json();
  expect(run.baseline.valid).toBe(true);
  expect(run.baseline.exit_code).toBe(1);
  expect(run.verification.exit_code).toBe(0);
  expect(run.regression.exit_code).toBe(0);
  expect(run.regression.report.collected).toBeGreaterThan(0);
  expect(run.verification.report.nodeids).toEqual(run.baseline.report.nodeids);
  expect(run.hypotheses.length).toBeGreaterThan(0);
  expect(
    run.events.some((e: { stage: string }) => e.stage === "finalize"),
  ).toBe(true);
  expect(
    (
      await request.get(`http://127.0.0.1:8000/api/v1/runs/${id}/artifacts`, {
        headers,
      })
    ).status(),
  ).toBe(403);
  await page.getByRole("tab", { name: "Patch", exact: true }).click();
  await expect(page.getByLabel("Patch diff")).toContainText("logic.py");
  await page.screenshot({
    path: "../../docs/images/live-run-desktop.png",
    fullPage: true,
  });
  const exported = page.waitForEvent("download");
  await page.getByRole("button", { name: "Approve & export patch" }).click();
  expect((await exported).suggestedFilename()).toContain(".patch");
  expect(
    (
      await request.get(`http://127.0.0.1:8000/api/v1/runs/${id}/artifacts`, {
        headers,
      })
    ).status(),
  ).toBe(200);
  await page.goto(`/runs/?id=${id}`);
  await page.getByRole("button", { name: "Connect local engine" }).click();
  await expect(page.locator(".run-bar")).toContainText("VERIFIED_FIX");
  await page.getByRole("tab", { name: "Tests", exact: true }).click();
  await expect(
    page.getByText("regression · exit 0 · valid execution", { exact: true }),
  ).toBeVisible();
  await page.goto("/benchmarks/");
  await expect(
    page.getByText("Prerecorded local experiment", { exact: true }),
  ).toBeVisible();
  await expect(page.locator("tbody tr").first()).toBeVisible();
});

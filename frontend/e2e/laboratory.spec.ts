import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
const record = JSON.parse(
  readFileSync(
    resolve("public/data/surgery-drone_camera/recording.json"),
    "utf8",
  ),
);
test.beforeEach(async ({ page }) => {
  await page.goto("/");
  await expect(page.getByTestId("simulation-time")).toHaveText("6.500");
});
test("real browser renders body, camera, neural comparison and recorded provenance", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await expect(page.locator(".scene canvas")).toBeVisible();
  await expect(page.getByLabel("Recorded camera frame")).toBeVisible();
  await expect(
    page.getByLabel("Intact reference retinotopic activity"),
  ).toBeVisible();
  await expect(page.getByText("0.04435", { exact: true })).toBeVisible();
  await page.getByText("Model & recording provenance").click();
  await expect(
    page.getByText(record.model.checkpoint_sha256, { exact: true }),
  ).toBeVisible();
  await page.locator(".probe-inspector summary").click();
  await expect(page.getByTestId("probe-age")).toHaveText("0.000 ms");
  await page.locator(".probe-inspector summary").click();
  expect(errors).toEqual([]);
  await page.screenshot({
    path: "test-results/embodiment.png",
    fullPage: true,
  });
});
test("scrubbing synchronizes actual pose, camera frame and neural sample", async ({
  page,
}) => {
  await page.getByLabel("Simulation timeline").fill("6.2");
  await expect(page.getByTestId("simulation-time")).toHaveText("6.200");
  await expect(page.getByTestId("camera-time")).toHaveText("6.0167 s");
  const index = record.flight.time_s.findLastIndex(
    (time: number) => time <= 6.2,
  );
  await expect(page.getByTestId("altitude")).toHaveText(
    record.flight.position[index][2].toFixed(3) + " m",
  );
  await expect(page.getByTestId("body-time")).toHaveText(
    record.flight.time_s[index].toFixed(4) + " s",
  );
  await page.getByRole("button", { name: "follow camera" }).click();
  await expect(page.getByRole("button", { name: "follow camera" })).toHaveClass(
    "selected",
  );
});
test("neural surgery exposes genuine conditions and computational retinotopy", async ({
  page,
}) => {
  await page
    .getByRole("button", { name: "Neural Surgery", exact: true })
    .click();
  await page.getByLabel("Comparison condition").selectOption("sham");
  await expect(
    page.getByText("Sham · unmodified", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("Neural population").selectOption("T5a");
  await expect(
    page.getByText("Non-forced population", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("Comparison condition").selectOption("intact_restored");
  await expect(
    page.locator(".inspection").getByText("Restored intact", { exact: true }),
  ).toBeVisible();
  await page.getByLabel("Comparison condition").selectOption("intervened");
  await page.getByLabel("Neural population").selectOption("T4a");
  await expect(
    page.getByLabel("Internal clamp retinotopic activity"),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/neural-surgery.png",
    fullPage: true,
  });
  await expect(
    page.getByRole("button", { name: /run experiment/i }),
  ).toHaveCount(0);
});
test("recording selection shows a genuine fixture and truthful missing camera state", async ({
  page,
}) => {
  await page.getByLabel("Recording").selectOption("surgery-moving");
  await expect(
    page.getByText("Fixed camera recording.", { exact: false }),
  ).toBeVisible();
  await expect(page.getByTestId("simulation-time")).toHaveText("0.325");
  await page.getByLabel("Recording").selectOption("collision");
  await expect(
    page.getByText("Camera imagery was not recorded", { exact: false }),
  ).toBeVisible();
  await page.getByLabel("Simulation timeline").fill("7.65");
  await expect(page.getByTestId("simulation-time")).toHaveText("7.650");
});
test("library compares actual collision and oracle outcomes, findings retain failed gates", async ({
  page,
}) => {
  await page.getByRole("button", { name: "Experiments", exact: true }).click();
  await expect(page.locator(".library-card")).toHaveCount(7);
  await expect(
    page.getByRole("cell", { name: "235", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: "7.650 s", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Research Findings", exact: true })
    .click();
  await expect(page.locator(".finding .warning")).toHaveCount(3);
  await expect(page.getByText("0 / 8", { exact: true })).toBeVisible();
  await expect(page.getByText("7 / 48", { exact: true })).toBeVisible();
  await expect(
    page.getByText("Protocol describes seeded polarity.", { exact: false }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/research-findings.png",
    fullPage: true,
  });
});
test("playback advances and pause holds the simulation clock", async ({
  page,
}) => {
  await page.getByRole("button", { name: "Play replay", exact: true }).click();
  await expect(page.getByTestId("simulation-time")).not.toHaveText("6.500");
  await page.getByRole("button", { name: "Pause replay", exact: true }).click();
  const time = await page.getByTestId("simulation-time").textContent();
  await page.waitForTimeout(200);
  await expect(page.getByTestId("simulation-time")).toHaveText(time!);
});
test("mobile layout keeps the scientific controls and recorded camera accessible", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.getByLabel("Recording")).toBeVisible();
  await page.getByLabel("Recorded camera frame").scrollIntoViewIfNeeded();
  await expect(page.getByLabel("Recorded camera frame")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({ path: "test-results/mobile.png", fullPage: true });
});

test("direct links, refresh, browser history and keyboard timeline work under production headers", async ({
  page,
}) => {
  await page.goto("/#surgery");
  // A fragment-only navigation has no HTTP response; refresh verifies the host.
  const response = await page.reload();
  expect(response?.headers()["content-security-policy"]).toContain(
    "script-src 'self'",
  );
  await expect(
    page.getByRole("heading", {
      name: "Intervene in the circuit. Inspect the response.",
    }),
  ).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("simulation-time")).toHaveText("6.500");
  const timeline = page.getByLabel("Simulation timeline");
  await timeline.focus();
  await timeline.press("ArrowLeft");
  await expect(page.getByTestId("simulation-time")).toHaveText("6.496");
  await page.getByRole("button", { name: "Experiments", exact: true }).click();
  await page.goBack();
  await expect(
    page.getByRole("button", { name: "Neural Surgery", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  const missing = await page.request.get("/data/missing-recording.json");
  expect(missing.status()).toBe(404);
});

import { test, expect } from "@playwright/test";

test("freshly verifies the real portable export, retains source limits and opens an experiment", async ({
  page,
}) => {
  const requests: string[] = [],
    errors: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/#integrity");
  await page.getByRole("button", { name: "Check portable assets" }).click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("41");
  await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
  await expect(page.getByTestId("integrity-failed")).toHaveText("0");
  await expect(page.getByTestId("integrity-missing")).toHaveText("0");
  await expect(page.getByText(/Checked in this browser/)).toBeVisible();
  await page.getByText("Verification provenance & limitations").click();
  await page.screenshot({ path: "test-results/integrity-desktop.png" });
  await page.getByLabel("Filter integrity scope").selectOption("sources");
  await expect(page.getByRole("table")).toContainText("47 matching references");
  expect(requests.some((url) => url.includes("/runs/"))).toBe(false);
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Experiment Integrity" }),
  ).toBeVisible();
  await expect(page.getByTestId("integrity-verified")).toHaveCount(0);
  await page.getByRole("button", { name: "Check portable assets" }).click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("41");
  await page
    .getByRole("button", { name: /^Open / })
    .first()
    .click();
  await expect(page.getByTestId("simulation-time")).toBeVisible();
  expect(page.url()).not.toContain("#integrity");
  expect(errors).toEqual([]);
});

test("classifies corrupt, missing and unreachable assets, then genuinely rechecks recovery", async ({
  page,
}) => {
  await page.route("**/data/collision/recording.json", (route) =>
    route.fulfill({
      status: 200,
      body: "corrupt test response",
      contentType: "application/json",
    }),
  );
  await page.route("**/data/decoy/recording.json", (route) =>
    route.fulfill({ status: 404, body: "missing test response" }),
  );
  await page.route("**/data/surgery-looming/recording.json", (route) =>
    route.abort("failed"),
  );
  await page.goto("/#integrity");
  await page.getByRole("button", { name: "Check portable assets" }).click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("38");
  await expect(page.getByTestId("integrity-failed")).toHaveText("2");
  await expect(page.getByTestId("integrity-missing")).toHaveText("1");
  await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
  await page.getByLabel("Filter integrity status").selectOption("FAILED");
  await expect(page.getByRole("table")).toContainText(
    "collision/recording.json",
  );
  await page.unrouteAll({ behavior: "wait" });
  await page.getByRole("button", { name: "Recheck portable assets" }).click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("41");
  await expect(page.getByTestId("integrity-failed")).toHaveText("0");
  await expect(page.getByTestId("integrity-missing")).toHaveText("0");
});

test("works on mobile even with a missing replay index", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/data/index.json", (route) =>
    route.fulfill({ status: 404, body: "missing index test" }),
  );
  await page.goto("/#integrity");
  await page.getByRole("button", { name: "Check portable assets" }).click();
  await expect(page.getByTestId("integrity-missing")).toHaveText("1");
  await expect(page.getByTestId("integrity-verified")).toHaveText("40");
  await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/integrity-mobile-missing-index.png",
  });
  await page.unrouteAll({ behavior: "wait" });
  await page.getByRole("button", { name: "Recheck portable assets" }).click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("41");
  await expect(page.getByTestId("integrity-missing")).toHaveText("0");
  await page.screenshot({ path: "test-results/integrity-mobile.png" });
});

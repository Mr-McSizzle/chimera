import { test, expect } from "@playwright/test";

async function installMeasurement(page: import("@playwright/test").Page) {
  await page.addInitScript(() => {
    const state = window as typeof window & { measurements: unknown[] };
    state.measurements = [];
    const fetchBytes = window.fetch.bind(window);
    window.fetch = async (...args) => {
      const start = performance.now();
      const row: Record<string, unknown> = {
        url: String(args[0]),
        cache: args[1]?.cache,
      };
      state.measurements.push(row);
      try {
        const response = await fetchBytes(...args);
        row.status = response.status;
        row.headers_ms = performance.now() - start;
        const read = response.arrayBuffer.bind(response);
        response.arrayBuffer = async () => {
          try {
            const bytes = await read();
            row.bytes = bytes.byteLength;
            row.retrieval_ms = performance.now() - start;
            return bytes;
          } catch (error) {
            row.error = String(error);
            row.elapsed_ms = performance.now() - start;
            throw error;
          }
        };
        return response;
      } catch (error) {
        row.error = String(error);
        row.elapsed_ms = performance.now() - start;
        throw error;
      }
    };
    const digest = crypto.subtle.digest.bind(crypto.subtle);
    crypto.subtle.digest = async (...args) => {
      const start = performance.now(),
        result = await digest(...args);
      state.measurements.push({
        hash_ms: performance.now() - start,
        bytes: args[1].byteLength,
        sha256: Array.from(new Uint8Array(result), (byte) =>
          byte.toString(16).padStart(2, "0"),
        ).join(""),
      });
      return result;
    };
  });
}

test("five full fresh scans including reload preserve all actual byte checks", async ({
  page,
}, info) => {
  test.setTimeout(480000);
  await installMeasurement(page);
  const results = [];
  for (let scan = 0; scan < 5; scan++) {
    if (scan === 0) await page.goto("/#integrity");
    else if (scan === 1) await page.reload();
    const start = Date.now();
    await page
      .getByRole("button", {
        name: scan < 2 ? "Check portable assets" : "Recheck portable assets",
        exact: true,
      })
      .click();
    await expect(page.getByTestId("integrity-verified")).toHaveText("41", {
      timeout: 180000,
    });
    await expect(page.getByTestId("integrity-failed")).toHaveText("0");
    await expect(page.getByTestId("integrity-missing")).toHaveText("0");
    await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
    results.push({
      scan: scan + 1,
      wall_ms: Date.now() - start,
      measurements: await page.evaluate(
        () =>
          (window as typeof window & { measurements: unknown[] }).measurements,
      ),
    });
  }
  await info.attach("five-scan-measurements", {
    body: JSON.stringify(results, null, 2),
    contentType: "application/json",
  });
});

test("a controlled 1 Mbit/s scan completes genuine hashes without fixed-size deadlines", async ({
  page,
}, info) => {
  test.setTimeout(300000);
  await installMeasurement(page);
  await page.goto("/#integrity");
  await page.waitForLoadState("networkidle");
  const cdp = await page.context().newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", {
    offline: false,
    latency: 50,
    downloadThroughput: 131072,
    uploadThroughput: 131072,
  });
  const start = Date.now();
  try {
    await page
      .getByRole("button", { name: "Check portable assets", exact: true })
      .click();
    await expect(page.getByTestId("integrity-verified")).toHaveText("41", {
      timeout: 240000,
    });
    await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
    await expect(page.getByTestId("integrity-failed")).toHaveText("0");
    await info.attach("throttled-scan-measurements", {
      body: JSON.stringify(
        {
          wall_ms: Date.now() - start,
          download_bytes_per_second: 131072,
          measurements: await page.evaluate(
            () =>
              (window as typeof window & { measurements: unknown[] })
                .measurements,
          ),
        },
        null,
        2,
      ),
      contentType: "application/json",
    });
  } finally {
    await cdp.send("Network.emulateNetworkConditions", {
      offline: false,
      latency: 0,
      downloadThroughput: -1,
      uploadThroughput: -1,
    });
    await cdp.detach();
  }
});

test("canceling active requests preserves checked entries and fresh recovery works", async ({
  page,
}) => {
  const held: import("@playwright/test").Route[] = [];
  await page.route(
    "**/data/surgery-drone_camera/intervened*spatial.f32",
    (route) => {
      held.push(route);
    },
  );
  await page.goto("/#integrity");
  await page
    .getByRole("button", { name: "Check portable assets", exact: true })
    .click();
  await expect.poll(() => held.length).toBe(2);
  const checked = Number(
    await page.getByTestId("integrity-verified").textContent(),
  );
  expect(checked).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Cancel check", exact: true }).click();
  await expect(
    page.getByText("Check canceled; remaining entries are unchecked."),
  ).toBeVisible();
  expect(
    Number(await page.getByTestId("integrity-verified").textContent()),
  ).toBeGreaterThanOrEqual(checked);
  expect(
    Number(await page.getByTestId("integrity-unchecked").textContent()),
  ).toBeGreaterThan(47);
  for (const route of held) await route.abort().catch(() => undefined);
  await page.unrouteAll({ behavior: "wait" });
  await page
    .getByRole("button", { name: "Recheck portable assets", exact: true })
    .click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("41", {
    timeout: 180000,
  });
  await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
});

test("bounded transient timeout recovery still requires fresh matching bytes", async ({
  page,
}) => {
  let attempts = 0;
  await page.route(
    "**/data/surgery-drone_camera/intervened-spatial.f32",
    (route) => {
      attempts++;
      return attempts < 3 ? route.abort("timedout") : route.continue();
    },
  );
  await page.goto("/#integrity");
  await page
    .getByRole("button", { name: "Check portable assets", exact: true })
    .click();
  await expect(page.getByTestId("integrity-verified")).toHaveText("41", {
    timeout: 180000,
  });
  expect(attempts).toBe(3);
  const row = page
    .getByRole("row")
    .filter({
      has: page
        .locator("code")
        .filter({ hasText: /^surgery-drone_camera\/intervened-spatial.f32$/ }),
    });
  await expect(row).toContainText("3 attempt(s)");
  await expect(page.getByTestId("integrity-unchecked")).toHaveText("47");
});

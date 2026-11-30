import { chromium } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
import { performance } from "node:perf_hooks";
await mkdir("test-results", { recursive: true });
const browser = await chromium.launch({
  headless: true,
  args: ["--enable-unsafe-swiftshader"],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", (error) => errors.push(error.message));
const start = performance.now();
await page.goto("http://127.0.0.1:4174/", { waitUntil: "networkidle" });
await page.getByLabel("Internal clamp retinotopic activity").waitFor();
await page.getByLabel("Recorded camera frame").waitFor();
const ready = performance.now() - start;
await page.screenshot({ path: "test-results/overview.png" });
await page.locator(".probe-inspector summary").click();
await page.getByTestId("probe-age").waitFor();
const age = await page.getByTestId("probe-age").textContent();
await page.locator(".probe-inspector summary").click();
await page.getByRole("button", { name: "Play replay", exact: true }).click();
const simulationStart = Number(
  await page.getByTestId("simulation-time").textContent(),
);
const playbackStart = performance.now();
const frameIntervals = await page.evaluate(
  () =>
    new Promise((resolve) => {
      const values = [];
      let previous = performance.now();
      const end = previous + 2000;
      function frame(now) {
        values.push(now - previous);
        previous = now;
        if (now < end) requestAnimationFrame(frame);
        else resolve(values);
      }
      requestAnimationFrame(frame);
    }),
);
await page.getByRole("button", { name: "Pause replay", exact: true }).click();
const playbackWall = (performance.now() - playbackStart) / 1000;
const simulationEnd = Number(
  await page.getByTestId("simulation-time").textContent(),
);
await page.getByLabel("Simulation timeline").fill("6.5");
await page.getByRole("button", { name: "Neural Surgery", exact: true }).click();
await page.screenshot({ path: "test-results/neural-surgery-viewport.png" });
const runtime = await page.evaluate(() => ({
  js_heap_bytes: performance.memory?.usedJSHeapSize ?? null,
  resource_bytes: performance
    .getEntriesByType("resource")
    .reduce((sum, resource) => sum + (resource.encodedBodySize || 0), 0),
  unmasked_renderer: (() => {
    const gl = document.querySelector(".scene canvas")?.getContext("webgl2");
    const extension = gl?.getExtension("WEBGL_debug_renderer_info");
    return extension
      ? gl.getParameter(extension.UNMASKED_RENDERER_WEBGL)
      : null;
  })(),
  renderer:
    document
      .querySelector(".scene canvas")
      ?.getContext("webgl2")
      ?.getParameter(WebGL2RenderingContext.RENDERER) ?? "unavailable",
}));
const sorted = frameIntervals.slice().sort((a, b) => a - b);
const result = {
  browser: await browser.version(),
  ready_wall_ms: ready,
  sample_count: sorted.length,
  median_animation_frame_interval_ms: sorted[Math.floor(sorted.length / 2)],
  p95_animation_frame_interval_ms: sorted[Math.floor(sorted.length * 0.95)],
  playback_wall_s: playbackWall,
  simulation_advance_s: simulationEnd - simulationStart,
  recorded_probe_sample_age: age,
  ...runtime,
  page_errors: errors,
};
await writeFile(
  "test-results/performance.json",
  JSON.stringify(result, null, 2),
);
console.log(JSON.stringify(result, null, 2));
await browser.close();
if (errors.length) process.exitCode = 1;

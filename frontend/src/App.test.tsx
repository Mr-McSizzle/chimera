import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { webcrypto } from "node:crypto";
import App, { ControlBar } from "./App";
import { indexSchema, validateRecording } from "./data";
const index = indexSchema.parse(
  JSON.parse(readFileSync(resolve("public/data/index.json"), "utf8")),
);
const record = validateRecording(
  JSON.parse(
    readFileSync(
      resolve("public/data/surgery-drone_camera/recording.json"),
      "utf8",
    ),
  ),
);
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});
describe("laboratory selection", () => {
  it("selects a real recorded experiment", async () => {
    const select = vi.fn();
    render(
      <ControlBar
        index={index}
        selected={record.id}
        onSelect={select}
        population="T4a"
        onPopulation={vi.fn()}
        condition="intervened"
        onCondition={vi.fn()}
        record={record}
      />,
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Recording"),
      "surgery-moving",
    );
    expect(select).toHaveBeenCalledWith("surgery-moving");
  });
  it("selects documented T5 observations and a real sham condition", async () => {
    const population = vi.fn(),
      condition = vi.fn();
    render(
      <ControlBar
        index={index}
        selected={record.id}
        onSelect={vi.fn()}
        population="T4a"
        onPopulation={population}
        condition="intervened"
        onCondition={condition}
        record={record}
      />,
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Neural population"),
      "T5a",
    );
    await userEvent.selectOptions(
      screen.getByLabelText("Comparison condition"),
      "sham",
    );
    expect(population).toHaveBeenCalledWith("T5a");
    expect(condition).toHaveBeenCalledWith("sham");
    expect(screen.queryByText("RUN EXPERIMENT")).not.toBeInTheDocument();
  });
  it("shows a recoverable missing-data failure", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("Dataset offline")),
    );
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Dataset offline",
    );
    expect(
      screen.getByRole("button", { name: "Retry verified data" }),
    ).toBeInTheDocument();
  });
  it("keeps the Inspector accessible when the export index is missing", async () => {
    vi.stubGlobal("crypto", webcrypto);
    const manifest = readFileSync(resolve("public/data/manifest.json"));
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockImplementation(async (url: string) =>
          url.endsWith("manifest.json")
            ? new Response(new Uint8Array(manifest))
            : new Response("missing", { status: 404 }),
        ),
    );
    history.replaceState(null, "", "/#integrity");
    render(<App />);
    expect(
      screen.getByRole("heading", { name: "Experiment Integrity" }),
    ).toBeVisible();
    await userEvent.click(
      screen.getByRole("button", { name: "Check portable assets" }),
    );
    expect(await screen.findByTestId("integrity-unchecked")).toHaveTextContent(
      "47",
    );
    expect(
      screen.getByRole("heading", { name: "Experiment Integrity" }),
    ).toBeVisible();
  });
});

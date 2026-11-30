import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createHash, webcrypto } from "node:crypto";
import IntegrityView from "./IntegrityView";
const bytes = new Uint8Array([1, 2, 3]);
const ref = {
  sha256: createHash("sha256").update(bytes).digest("hex"),
  bytes: 3,
};
const manifest = {
  schema: "chimera.lab-export/1.0",
  exporter_sha256: "0".repeat(64),
  files: { "trial/data.bin": ref },
  sources: { "runs/original.npz": ref },
};
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows real client checks, provenance, experiment links and unchecked sources", async () => {
  vi.stubGlobal("crypto", webcrypto);
  const fetcher = vi
    .fn()
    .mockImplementation(async (url: string) =>
      url.endsWith("manifest.json")
        ? new Response(JSON.stringify(manifest))
        : new Response(bytes),
    );
  vi.stubGlobal("fetch", fetcher);
  const open = vi.fn();
  render(
    <IntegrityView
      onOpen={open}
      recordings={[
        {
          id: "trial",
          path: "trial/recording.json",
          title: "Recorded trial",
          kind: "surgery",
          duration_s: 1,
          status: "recorded",
        },
      ]}
    />,
  );
  expect(screen.queryByTestId("integrity-verified")).not.toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: "Check portable assets" }),
  );
  await waitFor(() =>
    expect(screen.getByTestId("integrity-verified")).toHaveTextContent("1"),
  );
  expect(screen.getByTestId("integrity-unchecked")).toHaveTextContent("1");
  expect(screen.getByText(/Checked in this browser/)).toBeInTheDocument();
  expect(
    screen.getByText(/Kiro-authored offline Inspector/),
  ).toBeInTheDocument();
  await userEvent.click(
    screen.getByRole("button", { name: /Open Recorded trial/ }),
  );
  expect(open).toHaveBeenCalledWith("trial");
  await userEvent.selectOptions(
    screen.getByLabelText("Filter integrity status"),
    "UNCHECKED",
  );
  expect(screen.getByText("runs/original.npz")).toBeVisible();
  expect(screen.queryByText("trial/data.bin")).not.toBeInTheDocument();
  expect(fetcher).toHaveBeenCalledTimes(2);
});

it("shows a checksum failure and rechecks recovered bytes rather than an old result", async () => {
  vi.stubGlobal("crypto", webcrypto);
  let corrupt = true;
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(async (url: string) =>
        url.endsWith("manifest.json")
          ? new Response(JSON.stringify(manifest))
          : new Response(corrupt ? new Uint8Array([3, 2, 1]) : bytes),
      ),
  );
  render(<IntegrityView onOpen={vi.fn()} />);
  await userEvent.click(
    screen.getByRole("button", { name: "Check portable assets" }),
  );
  await waitFor(() =>
    expect(screen.getByTestId("integrity-failed")).toHaveTextContent("1"),
  );
  expect(screen.getByTestId("integrity-verified")).toHaveTextContent("0");
  expect(screen.getByText(/Dataset checksum mismatch/)).toBeInTheDocument();
  corrupt = false;
  await userEvent.click(
    screen.getByRole("button", { name: "Recheck portable assets" }),
  );
  await waitFor(() =>
    expect(screen.getByTestId("integrity-verified")).toHaveTextContent("1"),
  );
  expect(screen.getByTestId("integrity-failed")).toHaveTextContent("0");
});

it("reports an unavailable manifest without inventing a successful empty scan", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response("absent", { status: 404 })),
  );
  render(<IntegrityView onOpen={vi.fn()} />);
  await userEvent.click(
    screen.getByRole("button", { name: "Check portable assets" }),
  );
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "manifest unavailable",
  );
  expect(screen.queryByTestId("integrity-verified")).not.toBeInTheDocument();
});

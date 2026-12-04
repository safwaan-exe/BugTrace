import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, afterEach } from "vitest";
import Demo from "../app/demo/page";
import Home from "../app/page";
import Benchmarks from "../app/benchmarks/page";
import { Connection, RunView } from "../components/live";
import Workspace from "../components/live";
import { repositorySchema } from "../lib/schemas";
import type { Run } from "../lib/api-client";

afterEach(() => vi.unstubAllGlobals());
describe("public experience", () => {
  it("keeps real built-in execution disabled until the local engine and model are ready", () => {
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    render(<Workspace />);
    expect(
      screen.getByRole("button", { name: "Run included example" }),
    ).toBeDisabled();
    expect(fetch).not.toHaveBeenCalled();
  });
  it("renders landing actions", () => {
    render(<Home />);
    expect(
      screen.getByRole("link", { name: /Explore the demo/ }),
    ).toHaveAttribute("href", "/demo");
    expect(screen.getByText("Verify the fix.")).toBeInTheDocument();
  });
  it("navigates sample artifacts without backend", () => {
    render(<Demo />);
    expect(screen.getByText(/not a live AI run/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Patch review" }));
    expect(screen.getByLabelText("Patch diff")).toHaveTextContent(
      "range(start, end + 1)",
    );
    fireEvent.click(screen.getByRole("tab", { name: "Recorded verification" }));
    expect(screen.getByText(/Real Docker execution/)).toBeInTheDocument();
    expect(screen.getByText(/regression: exit 0/)).toBeInTheDocument();
  });
  it("labels saved benchmark measurements and supports filters", () => {
    render(<Benchmarks />);
    expect(
      screen.getByText("Prerecorded local experiment"),
    ).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Strategy"), {
      target: { value: "full" },
    });
    expect(screen.getByLabelText("Strategy")).toHaveValue("full");
    expect(
      screen.getByRole("button", { name: /Run experiment/ }),
    ).toBeDisabled();
  });
  it("validates repository URLs", () => {
    expect(repositorySchema.safeParse("https://github.com/a/b").success).toBe(
      true,
    );
    expect(repositorySchema.safeParse("https://evil.com/a/b").success).toBe(
      false,
    );
  });
  it("does not connect until explicit action and shows offline errors", async () => {
    const fetch = vi.fn().mockRejectedValue(new Error("offline"));
    vi.stubGlobal("fetch", fetch);
    render(<Connection onConnect={vi.fn()} />);
    expect(fetch).not.toHaveBeenCalled();
    fireEvent.click(
      screen.getByRole("button", { name: /Connect local engine/ }),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent("offline");
  });
  it("connects with a version handshake", async () => {
    const callback = vi.fn();
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({ protocol: 1, token: "t", version: "0.1.0" }),
        })
        .mockResolvedValueOnce({
          ok: true,
          json: async () => ({
            execution: false,
            model: { available: false, models: [] },
          }),
        }),
    );
    render(<Connection onConnect={callback} />);
    fireEvent.click(
      screen.getByRole("button", { name: /Connect local engine/ }),
    );
    await waitFor(() => expect(callback).toHaveBeenCalled());
    expect(
      screen.getByRole("button", { name: /Disconnect/ }),
    ).toBeInTheDocument();
  });
  it("renders evidence, patch and actual timeline", () => {
    const run: Run = {
      id: "1",
      status: "failed",
      category: "PATCH_VALIDATION_ERROR",
      approved: false,
      created_at: "",
      config: { model: "test" },
      retrieval: [{ path: "logic.py", start: 1, end: 2, source: "return 1" }],
      hypotheses: [
        {
          title: "Boundary",
          explanation: "Stop is excluded",
          evidence: [{ path: "logic.py", start: 1, end: 2 }],
          missing_evidence: "More tests",
          alternatives: [],
        },
      ],
      patch: "-return 1\n+return 2",
      events: [
        {
          id: 1,
          stage: "prepare_repository",
          status: "complete",
          timestamp: "",
        },
      ],
    };
    render(<RunView run={run} />);
    expect(screen.getByText("Boundary")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("tab", { name: "Patch" }));
    expect(screen.getByLabelText("Patch diff")).toHaveTextContent("+return 2");
    fireEvent.click(screen.getByRole("tab", { name: "Timeline" }));
    expect(screen.getByText("prepare repository")).toBeInTheDocument();
  });
});

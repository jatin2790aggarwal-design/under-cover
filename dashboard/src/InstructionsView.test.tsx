import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { InstructionsView } from "./components/InstructionsView";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("renders read-only instructions and policy wording", async () => {
  const payload = {
    system_prompt: "Decide claims from the policy wording.",
    policy_wording_version: "2026.1",
    payout_approval_limit: 1000,
    policy_wording: [
      "# Policy Wording",
      "",
      "## 1. Your plan",
      "",
      "| Plan | Deductible |",
      "|---|---|",
      "| Economy | $100 |",
      "",
      "- **Note:** Read carefully.",
      "1. First step.",
      "",
      "Plain paragraph.",
    ].join("\n"),
  };
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(JSON.stringify(payload))),
  );

  render(<InstructionsView />);
  expect(await screen.findByText("Agent instructions")).toBeDefined();
  expect(screen.getByText("Read only")).toBeDefined();
  expect(screen.getByText("2026.1")).toBeDefined();
  expect(screen.getByText("$1,000.00")).toBeDefined();
  expect(
    screen.getByText("Decide claims from the policy wording."),
  ).toBeDefined();
  expect(screen.getByText("Economy")).toBeDefined();
  expect(screen.getByText("Note:")).toBeDefined();
  expect(screen.getByText("First step.")).toBeDefined();
  expect(screen.getByText("Plain paragraph.")).toBeDefined();
});

it("shows an error alert when instructions cannot load", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<InstructionsView />);
  expect(await screen.findByRole("alert")).toBeDefined();
});

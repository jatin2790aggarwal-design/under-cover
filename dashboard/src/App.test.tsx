import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("loads the claims queue, switches tabs, selects a claim, and toggles dark mode", async () => {
  const claims = [
    {
      claim_id: "CLM-1001",
      policy_id: "POL-2001",
      customer_id: "CUS-3001",
      customer_name: "Maya Patel",
      claim_type: "trip_delay",
      submitted_on: "2026-06-24",
      incident_date: "2026-06-18",
      summary: "Flight canceled",
      amount_claimed: 420,
      status: "waiting",
      decision: null,
      payout: 0,
      paid: false,
      signed_off_by: null,
    },
  ];
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockImplementation(() =>
        Promise.resolve(new Response(JSON.stringify(claims))),
      ),
  );

  render(<App />);
  expect(await screen.findByText("CLM-1001")).toBeDefined();
  expect(screen.getByText("Maya Patel")).toBeDefined();
  expect(screen.getByText("$420.00")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "CLM-1001" }));
  fireEvent.click(screen.getByRole("button", { name: "Back to queue" }));
  expect(screen.getByText("Maya Patel")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Instructions" }));
  expect(screen.getByText("Instructions view is coming next.")).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "Queue" }));

  fireEvent.click(screen.getByRole("button", { name: "Dark mode" }));
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(screen.getByRole("button", { name: "Light mode" })).toBeDefined();
});

it("shows an error banner when the backend is unavailable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(await screen.findByRole("alert")).toBeDefined();
});

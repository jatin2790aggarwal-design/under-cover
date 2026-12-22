import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const SAMPLE_CLAIMS = [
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

it("loads the claims queue, opens claim detail and instructions, and toggles dark mode", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      if (url === "/api/instructions") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              system_prompt: "Use the policy wording.",
              policy_wording: "# Policy",
              policy_wording_version: "2026.1",
              payout_approval_limit: 1000,
            }),
          ),
        );
      }
      if (url === "/api/claims/CLM-1001") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              ...SAMPLE_CLAIMS[0],
              incident_location: "Rome, Italy",
              story: "Delayed overnight.",
              items: [],
              documents: [],
              paid_amount: 0,
              reason: "",
              policy_section: "",
              signed_off_at: null,
              updated_at: null,
            }),
          ),
        );
      }
      if (url.endsWith("/steps") || url === "/api/handlers") {
        return Promise.resolve(new Response("[]"));
      }
      if (url.includes("/policies/")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              policy_id: "POL-2001",
              customer_id: "CUS-3001",
              plan: "premium",
              add_ons: [],
              purchased_on: "2026-04-22",
              sold_through: "Meridian Air",
              trip: {
                destination: "Rome, Italy",
                departs_on: "2026-06-10",
                returns_on: "2026-06-18",
                trip_cost: 3100,
              },
              travelers: ["Maya Patel"],
              status: "active",
            }),
          ),
        );
      }
      if (url.includes("/customers/")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              customer_id: "CUS-3001",
              name: "Maya Patel",
              email: "maya@example.com",
              phone: "+1 201 555 0143",
              date_of_birth: "1988-03-14",
              address: {
                street: "48 Wayne St",
                city: "Jersey City",
                state: "NJ",
                zip: "07302",
              },
              customer_since: "2023-04-11",
              previous_claims: [],
            }),
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify(SAMPLE_CLAIMS)));
    }),
  );

  render(<App />);
  expect(await screen.findByText("CLM-1001")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "CLM-1001" }));
  expect(await screen.findByText("Delayed overnight.")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Back to queue" }));
  expect(await screen.findByText("Maya Patel")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Instructions" }));
  expect(await screen.findByText("Use the policy wording.")).toBeDefined();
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

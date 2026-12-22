import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { ClaimDetailView } from "./components/ClaimDetailView";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const BASE_CLAIM = {
  claim_id: "CLM-1002",
  policy_id: "POL-2002",
  customer_id: "CUS-3002",
  customer_name: "Tom Becker",
  claim_type: "baggage",
  submitted_on: "2026-07-20",
  incident_date: "2026-06-21",
  incident_location: "Frankfurt, Germany",
  summary: "Suitcase lost on connecting flight",
  story: "My suitcase never arrived.",
  items: [{ description: "Suitcase", category: "luggage", amount: 280 }],
  amount_claimed: 1250,
  documents: [
    { name: "Airline report", type: "carrier_report", content: "Lost bag." },
  ],
  status: "waiting_for_sign_off",
  decision: "approve",
  payout: 1250,
  paid: false,
  paid_amount: 0,
  reason: "Covered baggage loss over the approval limit.",
  policy_section: "Section 5. Baggage and Personal Effects",
  signed_off_by: null,
  signed_off_at: null,
  updated_at: "2026-07-21T10:00:00+00:00",
};

const POLICY = {
  policy_id: "POL-2002",
  customer_id: "CUS-3002",
  plan: "premium",
  add_ons: ["electronics_plus"],
  purchased_on: "2026-05-11",
  sold_through: "Northwind",
  trip: {
    destination: "Prague, Czech Republic",
    departs_on: "2026-06-20",
    returns_on: "2026-06-29",
    trip_cost: 2650,
  },
  travelers: ["Tom Becker"],
  status: "active",
};

const CUSTOMER = {
  customer_id: "CUS-3002",
  name: "Tom Becker",
  email: "tom@example.com",
  phone: "+1 414 555 0187",
  date_of_birth: "1979-11-02",
  address: { street: "1 Main", city: "Milwaukee", state: "WI", zip: "53202" },
  customer_since: "2022-06-30",
  previous_claims: [
    {
      claim_id: "CLM-0238",
      filed_on: "2023-05-08",
      incident_date: "2023-04-29",
      claim_type: "trip_delay",
      summary: "Seven hour delay",
      outcome: "approved",
      amount_paid: 215,
    },
  ],
};

const HANDLERS = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
    email: "dana@example.com",
    can_approve_over_limit: true,
  },
];

const STEPS = [
  {
    step_id: 1,
    claim_id: "CLM-1002",
    thread_id: "t-1",
    step_type: "payment",
    name: "pay_claim",
    detail: "Payment blocked: Payout over $1,000.00 requires handler sign-off.",
    created_at: "2026-07-21T10:00:00+00:00",
  },
];

it("shows details, signs off an over-limit claim, and pays it", async () => {
  const signedClaim = {
    ...BASE_CLAIM,
    status: "decided",
    signed_off_by: "HND-01",
    signed_off_at: "2026-07-21T10:05:00+00:00",
  };
  const paidClaim = {
    ...signedClaim,
    paid: true,
    paid_amount: 1250,
  };

  vi.stubGlobal(
    "fetch",
    vi.fn((url: string, init?: RequestInit) => {
      if (url.endsWith("/sign-off") && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify(signedClaim)));
      }
      if (url.endsWith("/pay") && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify(paidClaim)));
      }
      if (url.endsWith("/steps")) {
        return Promise.resolve(new Response(JSON.stringify(STEPS)));
      }
      if (url.endsWith("/handlers")) {
        return Promise.resolve(new Response(JSON.stringify(HANDLERS)));
      }
      if (url.includes("/policies/")) {
        return Promise.resolve(new Response(JSON.stringify(POLICY)));
      }
      if (url.includes("/customers/")) {
        return Promise.resolve(new Response(JSON.stringify(CUSTOMER)));
      }
      return Promise.resolve(new Response(JSON.stringify(BASE_CLAIM)));
    }),
  );

  const onUpdated = vi.fn();
  render(
    <ClaimDetailView
      claimId="CLM-1002"
      onBack={vi.fn()}
      onClaimUpdated={onUpdated}
    />,
  );

  expect(
    await screen.findByText("Suitcase lost on connecting flight"),
  ).toBeDefined();
  expect(screen.getByText("Blocked pending sign-off")).toBeDefined();
  expect(screen.getByText("Electronics Plus")).toBeDefined();
  expect(screen.getByText("Airline report")).toBeDefined();
  expect(screen.getByText(/Payment blocked/)).toBeDefined();
  expect(screen.queryByRole("button", { name: /Pay claim/ })).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "Sign off" }));
  expect(
    await screen.findByRole("button", { name: "Pay claim ($1,250.00)" }),
  ).toBeDefined();
  expect(onUpdated).toHaveBeenCalledTimes(1);

  fireEvent.click(
    screen.getByRole("button", { name: "Pay claim ($1,250.00)" }),
  );
  expect(await screen.findByText("Paid $1,250.00")).toBeDefined();
  expect(onUpdated).toHaveBeenCalledTimes(2);
});

it("shows an error when loading the claim fails", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("boom")));
  render(
    <ClaimDetailView
      claimId="CLM-9999"
      onBack={vi.fn()}
      onClaimUpdated={vi.fn()}
    />,
  );
  expect(await screen.findByRole("alert")).toBeDefined();
});

import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { type ClaimSummary } from "./api";
import { QueueView } from "./components/QueueView";

afterEach(cleanup);

const SAMPLE_CLAIMS: ClaimSummary[] = [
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
  {
    claim_id: "CLM-1002",
    policy_id: "POL-2002",
    customer_id: "CUS-3002",
    customer_name: "Tom Becker",
    claim_type: "baggage",
    submitted_on: "2026-07-20",
    incident_date: "2026-06-21",
    summary: "Suitcase lost",
    amount_claimed: 1250,
    status: "waiting_for_sign_off",
    decision: "approve",
    payout: 1250,
    paid: false,
    signed_off_by: null,
  },
  {
    claim_id: "CLM-1003",
    policy_id: "POL-2003",
    customer_id: "CUS-3003",
    customer_name: "Aiko Tanaka",
    claim_type: "passport",
    submitted_on: "2026-07-02",
    incident_date: "2026-06-28",
    summary: "Passport stolen",
    amount_claimed: 200,
    status: "decided",
    decision: "approve",
    payout: 200,
    paid: true,
    signed_off_by: null,
  },
];

it("shows counts, filters rows, and selects a claim", () => {
  const onSelect = vi.fn();
  render(<QueueView claims={SAMPLE_CLAIMS} onSelectClaim={onSelect} />);

  expect(screen.getByTestId("count-waiting").textContent).toBe("1");
  expect(screen.getByTestId("count-in-progress").textContent).toBe("0");
  expect(screen.getByTestId("count-sign-off").textContent).toBe("1");
  expect(screen.getByTestId("count-decided").textContent).toBe("1");
  expect(screen.getByText("$1,250.00")).toBeDefined();
  expect(screen.getByText("Approved $200.00 (paid)")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Waiting for sign-off" }));
  expect(screen.queryByText("CLM-1001")).toBeNull();
  expect(screen.getByText("CLM-1002")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "CLM-1002" }));
  expect(onSelect).toHaveBeenCalledWith("CLM-1002");

  fireEvent.click(screen.getByRole("button", { name: "In progress" }));
  expect(screen.getByText("No claims match this filter.")).toBeDefined();
});

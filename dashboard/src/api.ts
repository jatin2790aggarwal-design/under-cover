export type ClaimStatus =
  "waiting" | "in_progress" | "waiting_for_sign_off" | "decided";

export type DecisionOutcome = "approve" | "decline" | "refer";

export type StepType =
  | "start"
  | "tool_call"
  | "tool_result"
  | "decision"
  | "payment"
  | "error"
  | "complete";

export interface ClaimSummary {
  claim_id: string;
  policy_id: string;
  customer_id: string;
  customer_name: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  summary: string;
  amount_claimed: number;
  status: ClaimStatus;
  decision: DecisionOutcome | null;
  payout: number;
  paid: boolean;
  signed_off_by: string | null;
}

export interface ClaimItem {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface ClaimDetail extends ClaimSummary {
  incident_location: string;
  story: string;
  items: ClaimItem[];
  documents: ClaimDocument[];
  paid_amount: number;
  reason: string;
  policy_section: string;
  signed_off_at: string | null;
  updated_at: string | null;
}

export interface ClaimStep {
  step_id: number;
  claim_id: string;
  thread_id: string;
  step_type: StepType;
  name: string;
  detail: string;
  created_at: string;
}

export interface Trip {
  destination: string;
  departs_on: string;
  returns_on: string;
  trip_cost: number;
}

export interface Policy {
  policy_id: string;
  customer_id: string;
  plan: string;
  add_ons: string[];
  purchased_on: string;
  sold_through: string;
  trip: Trip;
  travelers: string[];
  status: string;
}

export interface Address {
  street: string;
  city: string;
  state: string;
  zip: string;
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  incident_date: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface Customer {
  customer_id: string;
  name: string;
  email: string;
  phone: string;
  date_of_birth: string;
  address: Address;
  customer_since: string;
  previous_claims: PreviousClaim[];
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  email: string;
  can_approve_over_limit: boolean;
}

export interface InstructionsResponse {
  system_prompt: string;
  policy_wording: string;
  policy_wording_version: string;
  payout_approval_limit: number;
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      detail?: string;
    } | null;
    throw new Error(
      body?.detail ?? `Request failed (${String(response.status)})`,
    );
  }
  return (await response.json()) as T;
}

export function fetchClaims(): Promise<ClaimSummary[]> {
  return fetchJson<ClaimSummary[]>("/api/claims");
}

export function fetchClaim(claimId: string): Promise<ClaimDetail> {
  return fetchJson<ClaimDetail>(`/api/claims/${encodeURIComponent(claimId)}`);
}

export function fetchClaimSteps(claimId: string): Promise<ClaimStep[]> {
  return fetchJson<ClaimStep[]>(
    `/api/claims/${encodeURIComponent(claimId)}/steps`,
  );
}

export function fetchPolicy(policyId: string): Promise<Policy> {
  return fetchJson<Policy>(`/api/policies/${encodeURIComponent(policyId)}`);
}

export function fetchCustomer(customerId: string): Promise<Customer> {
  return fetchJson<Customer>(
    `/api/customers/${encodeURIComponent(customerId)}`,
  );
}

export function fetchHandlers(): Promise<Handler[]> {
  return fetchJson<Handler[]>("/api/handlers");
}

export function fetchInstructions(): Promise<InstructionsResponse> {
  return fetchJson<InstructionsResponse>("/api/instructions");
}

export function signOffClaim(
  claimId: string,
  handlerId: string,
): Promise<ClaimDetail> {
  return fetchJson<ClaimDetail>(
    `/api/claims/${encodeURIComponent(claimId)}/sign-off`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ handler_id: handlerId }),
    },
  );
}

export function payClaim(
  claimId: string,
  amount: number,
): Promise<ClaimDetail> {
  return fetchJson<ClaimDetail>(
    `/api/claims/${encodeURIComponent(claimId)}/pay`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ amount }),
    },
  );
}

const usdFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export function formatUsd(amount: number): string {
  return usdFormatter.format(amount);
}

const STATUS_LABELS: Record<ClaimStatus, string> = {
  waiting: "Waiting",
  in_progress: "In progress",
  waiting_for_sign_off: "Waiting for sign-off",
  decided: "Decided",
};

export function statusLabel(status: ClaimStatus): string {
  return STATUS_LABELS[status];
}

export function formatClaimType(claimType: string): string {
  return claimType
    .split("_")
    .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : ""))
    .join(" ");
}

export function formatDecision(decision: DecisionOutcome | null): string {
  if (!decision) return "Pending";
  if (decision === "approve") return "Approved";
  if (decision === "decline") return "Declined";
  return "Referred";
}

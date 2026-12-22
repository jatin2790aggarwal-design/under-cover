"""Pydantic schemas for the UnderCover backend API."""

from typing import Literal

from pydantic import BaseModel

ClaimStatus = Literal["waiting", "in_progress", "waiting_for_sign_off", "decided"]
DecisionOutcome = Literal["approve", "decline", "refer"]
StepType = Literal[
    "start", "tool_call", "tool_result", "decision", "payment", "error", "complete"
]


class Address(BaseModel):
    """Postal address for a customer."""

    street: str
    city: str
    state: str
    zip: str


class PreviousClaim(BaseModel):
    """Summary of an earlier claim filed by a customer."""

    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class Customer(BaseModel):
    """Customer record including claim history."""

    customer_id: str
    name: str
    email: str
    phone: str
    date_of_birth: str
    address: Address
    customer_since: str
    previous_claims: list[PreviousClaim]


class Trip(BaseModel):
    """Trip details on a travel insurance policy."""

    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    """Travel insurance policy record."""

    policy_id: str
    customer_id: str
    plan: str
    add_ons: list[str]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class ClaimItem(BaseModel):
    """One claimed expense or item."""

    description: str
    category: str
    amount: float


class ClaimDocument(BaseModel):
    """Supporting document attached to a claim."""

    name: str
    type: str
    content: str


class ClaimSummary(BaseModel):
    """Summary row for a claim in the queue."""

    claim_id: str
    policy_id: str
    customer_id: str
    customer_name: str
    claim_type: str
    submitted_on: str
    incident_date: str
    summary: str
    amount_claimed: float
    status: ClaimStatus
    decision: DecisionOutcome | None
    payout: float
    paid: bool
    signed_off_by: str | None


class ClaimDetail(ClaimSummary):
    """Full claim record with story, items, documents, and decision details."""

    incident_location: str
    story: str
    items: list[ClaimItem]
    documents: list[ClaimDocument]
    paid_amount: float
    reason: str
    policy_section: str
    signed_off_at: str | None
    updated_at: str | None


class ClaimStep(BaseModel):
    """One step recorded while the agent works on a claim."""

    step_id: int
    claim_id: str
    thread_id: str
    step_type: StepType
    name: str
    detail: str
    created_at: str


class Plan(BaseModel):
    """Coverage limits and deductible for a plan tier."""

    plan: str
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float


class AddOn(BaseModel):
    """Optional policy add-on definition."""

    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None = None


class PlanResponse(BaseModel):
    """Plan details with deductible applicability and available add-ons."""

    plan: Plan
    deductible_applies_to: list[str]
    add_ons: list[AddOn]


class Handler(BaseModel):
    """Claims handler record."""

    handler_id: str
    name: str
    role: str
    email: str
    can_approve_over_limit: bool


class InstructionsResponse(BaseModel):
    """Read-only agent instructions and policy wording."""

    system_prompt: str
    policy_wording: str
    policy_wording_version: str
    payout_approval_limit: float


class StartClaimRequest(BaseModel):
    """Request body for starting work on a claim."""

    thread_id: str


class AddStepRequest(BaseModel):
    """Request body for appending one agent activity step."""

    thread_id: str
    step_type: StepType
    name: str
    detail: str


class DecisionRequest(BaseModel):
    """Request body for recording a claim decision."""

    decision: DecisionOutcome
    payout: float
    reason: str
    policy_section: str


class SignOffRequest(BaseModel):
    """Request body for handler sign-off on an over-limit payout."""

    handler_id: str


class PayClaimRequest(BaseModel):
    """Request body for paying an approved claim."""

    amount: float

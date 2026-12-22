"""The UnderCover backend."""

import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from backend import db
from backend.instructions import SYSTEM_PROMPT, load_policy_wording
from backend.schemas import (
    AddStepRequest,
    ClaimDetail,
    ClaimStep,
    ClaimSummary,
    Customer,
    DecisionRequest,
    Handler,
    InstructionsResponse,
    PayClaimRequest,
    PlanResponse,
    Policy,
    SignOffRequest,
    StartClaimRequest,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize and seed the database on startup."""
    db.init_db()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


def _require_claim(claim_id: str) -> ClaimDetail:
    claim = db.get_claim(claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return claim


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List all claims in queue order."""
    return db.list_claims()


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> ClaimDetail:
    """Return full details for one claim."""
    return _require_claim(claim_id)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_claim_steps")
def list_claim_steps(claim_id: str) -> list[ClaimStep]:
    """List recorded agent activity steps for one claim."""
    _require_claim(claim_id)
    return db.list_claim_steps(claim_id)


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, body: StartClaimRequest) -> ClaimDetail:
    """Move a claim to in progress and log its start step."""
    claim = _require_claim(claim_id)
    if claim.paid:
        raise HTTPException(status_code=409, detail="Claim has already been paid")
    return db.start_claim(claim_id, body.thread_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="add_claim_step")
def add_claim_step(claim_id: str, body: AddStepRequest) -> ClaimStep:
    """Append one agent activity step to a claim."""
    _require_claim(claim_id)
    return db.add_claim_step(
        claim_id, body.thread_id, body.step_type, body.name, body.detail
    )


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, body: DecisionRequest) -> ClaimDetail:
    """Record an approve, decline, or refer decision on a claim."""
    claim = _require_claim(claim_id)
    if claim.paid:
        raise HTTPException(status_code=409, detail="Claim has already been paid")
    if body.payout < 0:
        raise HTTPException(status_code=400, detail="Payout cannot be negative")
    if body.decision == "approve" and body.payout <= 0:
        raise HTTPException(
            status_code=400, detail="Approved claim payout must be greater than zero"
        )
    if body.decision != "approve" and body.payout != 0:
        raise HTTPException(
            status_code=400, detail="Declined or referred claim payout must be zero"
        )
    limit = float(db.get_settings()["payout_approval_limit"])
    status = (
        "waiting_for_sign_off"
        if body.decision == "approve" and body.payout > limit
        else "decided"
    )
    return db.record_decision(claim_id, body, status)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, body: SignOffRequest) -> ClaimDetail:
    """Record handler sign-off for a claim waiting for sign-off."""
    claim = _require_claim(claim_id)
    handler = db.get_handler(body.handler_id)
    if handler is None:
        raise HTTPException(status_code=404, detail="Handler not found")
    if not handler.can_approve_over_limit:
        raise HTTPException(
            status_code=403, detail="Handler cannot sign off over-limit payouts"
        )
    if claim.status != "waiting_for_sign_off":
        raise HTTPException(status_code=409, detail="Claim is not waiting for sign-off")
    return db.sign_off_claim(claim_id, handler.handler_id)


@app.post("/api/claims/{claim_id}/pay", operation_id="pay_claim")
def pay_claim(claim_id: str, body: PayClaimRequest) -> ClaimDetail:
    """Record payment for an approved claim after checking sign-off rules."""
    claim = _require_claim(claim_id)
    if claim.decision != "approve":
        raise HTTPException(status_code=409, detail="Only approved claims can be paid")
    if claim.paid:
        raise HTTPException(status_code=409, detail="Claim has already been paid")
    if body.amount <= 0 or not math.isclose(body.amount, claim.payout, abs_tol=0.005):
        raise HTTPException(
            status_code=400, detail="Payment amount must match the approved payout"
        )
    limit = float(db.get_settings()["payout_approval_limit"])
    if (body.amount > limit or claim.payout > limit) and not claim.signed_off_by:
        raise HTTPException(
            status_code=403,
            detail=f"Payout over ${limit:,.2f} requires handler sign-off.",
        )
    return db.pay_claim(claim_id, body.amount)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> Policy:
    """Return details for one policy."""
    policy = db.get_policy(policy_id)
    if policy is None:
        raise HTTPException(status_code=404, detail="Policy not found")
    return policy


@app.get("/api/customers/{customer_id}", operation_id="get_customer")
def get_customer(customer_id: str) -> Customer:
    """Return details and claim history for one customer."""
    customer = db.get_customer(customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return customer


@app.get("/api/plans/{plan}", operation_id="get_plan")
def get_plan(plan: str) -> PlanResponse:
    """Return limits, deductibles, and add-ons for one plan."""
    result = db.get_plan(plan)
    if result is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return result


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List all claims handlers."""
    return db.list_handlers()


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> InstructionsResponse:
    """Return the agent's read-only instructions and policy wording."""
    settings = db.get_settings()
    return InstructionsResponse(
        system_prompt=SYSTEM_PROMPT,
        policy_wording=load_policy_wording(),
        policy_wording_version=settings["policy_wording_version"],
        payout_approval_limit=settings["payout_approval_limit"],
    )

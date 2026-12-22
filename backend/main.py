"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from backend import db
from backend.instructions import SYSTEM_PROMPT, load_policy_wording
from backend.schemas import (
    ClaimDetail,
    ClaimStep,
    ClaimSummary,
    Customer,
    Handler,
    InstructionsResponse,
    PlanResponse,
    Policy,
)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize and seed the database on startup."""
    db.init_db()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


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
    claim = db.get_claim(claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return claim


@app.get("/api/claims/{claim_id}/steps", operation_id="list_claim_steps")
def list_claim_steps(claim_id: str) -> list[ClaimStep]:
    """List recorded agent activity steps for one claim."""
    if db.get_claim(claim_id) is None:
        raise HTTPException(status_code=404, detail="Claim not found")
    return db.list_claim_steps(claim_id)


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

"""The UnderCover Agent."""

import json
import os
from typing import Any
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

DEFAULT_BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"
MAX_DETAIL_CHARS = 240


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    base_url = os.getenv("BACKEND_URL", DEFAULT_BACKEND_URL)
    return httpx.Client(base_url=base_url, timeout=15)


def _get_json(path: str) -> Any:
    with backend() as client:
        response = client.get(path)
    response.raise_for_status()
    return response.json()


def _post_step(
    claim_id: str, thread_id: str, step_type: str, name: str, detail: str
) -> None:
    short_detail = detail[:MAX_DETAIL_CHARS]
    with backend() as client:
        response = client.post(
            f"/api/claims/{claim_id}/steps",
            json={
                "thread_id": thread_id,
                "step_type": step_type,
                "name": name,
                "detail": short_detail,
            },
        )
    response.raise_for_status()


@tool
def get_claim(claim_id: str) -> str:
    """Fetch a claim record including story, items, and documents."""
    return json.dumps(_get_json(f"/api/claims/{claim_id}"))


@tool
def get_policy(policy_id: str) -> str:
    """Fetch a policy record including plan, add-ons, and trip dates."""
    return json.dumps(_get_json(f"/api/policies/{policy_id}"))


@tool
def get_customer(customer_id: str) -> str:
    """Fetch a customer record including previous claims history."""
    return json.dumps(_get_json(f"/api/customers/{customer_id}"))


@tool
def get_plan(plan: str) -> str:
    """Fetch coverage limits, waiting periods, deductibles, and add-ons for a plan."""
    return json.dumps(_get_json(f"/api/plans/{plan}"))


@tool
def record_decision(
    claim_id: str,
    decision: str,
    payout: float,
    reason: str,
    policy_section: str,
) -> str:
    """Record an approve, decline, or refer decision on a claim."""
    with backend() as client:
        response = client.post(
            f"/api/claims/{claim_id}/decision",
            json={
                "decision": decision,
                "payout": payout,
                "reason": reason,
                "policy_section": policy_section,
            },
        )
    if response.is_error:
        return (
            f"Decision rejected ({response.status_code}): {response.json()['detail']}"
        )
    data = response.json()
    return json.dumps(
        {
            "claim_id": data["claim_id"],
            "status": data["status"],
            "decision": data["decision"],
            "payout": data["payout"],
        }
    )


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Attempt to pay an approved claim amount in US dollars."""
    with backend() as client:
        response = client.post(
            f"/api/claims/{claim_id}/pay",
            json={"amount": amount},
        )
    if response.status_code == httpx.codes.FORBIDDEN:
        return f"Payment blocked: {response.json()['detail']}"
    if response.is_error:
        return f"Payment rejected ({response.status_code}): {response.json()['detail']}"
    data = response.json()
    return json.dumps(
        {
            "claim_id": data["claim_id"],
            "paid": data["paid"],
            "paid_amount": data["paid_amount"],
        }
    )


TOOLS = [get_claim, get_policy, get_customer, get_plan, record_decision, pay_claim]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def _format_args(args: dict[str, Any]) -> str:
    return ", ".join(f"{key}={value}" for key, value in args.items())


def _record_message_steps(claim_id: str, thread_id: str, message: BaseMessage) -> str:
    if isinstance(message, AIMessage):
        for call in message.tool_calls:
            detail = _format_args(call["args"])
            _post_step(claim_id, thread_id, "tool_call", call["name"], detail)
        return message.text
    if isinstance(message, ToolMessage):
        name = message.name or "tool"
        content = message.text
        step_type = "tool_result"
        if name == "record_decision":
            step_type = "decision"
        elif name == "pay_claim":
            step_type = "payment"
        _post_step(claim_id, thread_id, step_type, name, content)
    return ""


def _build_system_prompt(instructions: dict[str, Any]) -> str:
    return (
        f"{instructions['system_prompt']}\n\n"
        f"Payout approval limit: ${instructions['payout_approval_limit']:,.2f}\n\n"
        f"{instructions['policy_wording']}"
    )


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Run the agent on one claim and return its final reply."""
    instructions = _get_json("/api/instructions")
    with backend() as client:
        start_resp = client.post(
            f"/api/claims/{claim_id}/start", json={"thread_id": thread_id}
        )
    start_resp.raise_for_status()

    agent = create_agent(
        llm or model(),
        tools=TOOLS,
        system_prompt=_build_system_prompt(instructions),
    )
    final_reply = ""
    for chunk in agent.stream(
        {"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    ):
        for node_update in chunk.values():
            for message in node_update.get("messages", []):
                reply = _record_message_steps(claim_id, thread_id, message)
                if reply:
                    final_reply = reply

    _post_step(
        claim_id,
        thread_id,
        "complete",
        "Run complete",
        final_reply or f"Finished {claim_id}.",
    )
    return final_reply


def run_queue(llm: BaseChatModel | None = None) -> list[str]:
    """Run the agent on every waiting claim in queue order."""
    claims = _get_json("/api/claims")
    waiting = [claim["claim_id"] for claim in claims if claim["status"] == "waiting"]
    results: list[str] = []
    for claim_id in waiting:
        thread_id = f"{claim_id}-{uuid4().hex[:8]}"
        reply = run(claim_id, thread_id, llm=llm)
        results.append(f"{claim_id}: {reply}")
    return results

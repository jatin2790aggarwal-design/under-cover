from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from agent import __main__ as cli
from agent import main
from backend.main import app


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    def bind_tools(self, tools, **kwargs):
        return self


@pytest.fixture
def test_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "agent_test.db"))
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    with TestClient(app) as client:
        yield client


def test_run_approve_and_pay_within_limit(test_client: TestClient):
    replies = [
        AIMessage(
            content="",
            tool_calls=[
                {"name": "get_claim", "args": {"claim_id": "CLM-1001"}, "id": "1"}
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {"name": "get_policy", "args": {"policy_id": "POL-2001"}, "id": "2"},
                {
                    "name": "get_customer",
                    "args": {"customer_id": "CUS-3001"},
                    "id": "3",
                },
                {"name": "get_plan", "args": {"plan": "premium"}, "id": "4"},
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1001",
                        "decision": "approve",
                        "payout": 420.0,
                        "reason": "Covered crew cancellation over waiting period.",
                        "policy_section": "Section 3. Trip Delay",
                    },
                    "id": "5",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "pay_claim",
                    "args": {"claim_id": "CLM-1001", "amount": 420.0},
                    "id": "6",
                }
            ],
        ),
        AIMessage(content="Approved CLM-1001 for $420.00 and recorded payment."),
    ]
    result = main.run("CLM-1001", "thread-1", StubModel(messages=iter(replies)))
    assert result == "Approved CLM-1001 for $420.00 and recorded payment."

    claim = test_client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["decision"] == "approve"
    assert claim["payout"] == 420.0
    assert claim["paid"] is True
    assert claim["paid_amount"] == 420.0

    steps = test_client.get("/api/claims/CLM-1001/steps").json()
    step_types = [step["step_type"] for step in steps]
    assert step_types[0] == "start"
    assert "decision" in step_types
    assert "payment" in step_types
    assert step_types[-1] == "complete"


def test_run_over_limit_payment_is_blocked(test_client: TestClient):
    replies = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1002",
                        "decision": "approve",
                        "payout": 1250.0,
                        "reason": "Covered loss exceeding approval limit.",
                        "policy_section": "Section 5. Baggage and Personal Effects",
                    },
                    "id": "1",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "pay_claim",
                    "args": {"claim_id": "CLM-1002", "amount": 1250.0},
                    "id": "2",
                }
            ],
        ),
        AIMessage(content="Approved CLM-1002 for $1,250.00; waiting for sign-off."),
    ]
    result = main.run("CLM-1002", "thread-2", StubModel(messages=iter(replies)))
    assert "waiting for sign-off" in result

    claim = test_client.get("/api/claims/CLM-1002").json()
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["paid"] is False

    steps = test_client.get("/api/claims/CLM-1002/steps").json()
    assert any(
        step["step_type"] == "payment" and "Payment blocked" in step["detail"]
        for step in steps
    )


def test_run_decline_and_error_responses(test_client: TestClient):
    replies = [
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1003",
                        "decision": "decline",
                        "payout": 50.0,
                        "reason": "Invalid payout.",
                        "policy_section": "Section 9",
                    },
                    "id": "1",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "record_decision",
                    "args": {
                        "claim_id": "CLM-1003",
                        "decision": "decline",
                        "payout": 0.0,
                        "reason": "Excluded event.",
                        "policy_section": "Section 9. General exclusions",
                    },
                    "id": "2",
                }
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "pay_claim",
                    "args": {"claim_id": "CLM-1003", "amount": 10.0},
                    "id": "3",
                }
            ],
        ),
        AIMessage(content="Declined CLM-1003."),
    ]
    main.run("CLM-1003", "thread-3", StubModel(messages=iter(replies)))
    claim = test_client.get("/api/claims/CLM-1003").json()
    assert claim["status"] == "decided"
    assert claim["decision"] == "decline"
    assert claim["payout"] == 0.0
    assert claim["paid"] is False


def test_run_queue_skips_non_waiting_claims(
    test_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    test_client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "decline",
            "payout": 0.0,
            "reason": "Already done.",
            "policy_section": "Section 9",
        },
    )
    seen: list[str] = []

    def fake_run(claim_id: str, thread_id: str, llm=None) -> str:
        seen.append(claim_id)
        return "ok"

    monkeypatch.setattr(main, "run", fake_run)
    results = main.run_queue()
    assert len(results) == 24
    assert "CLM-1001" not in seen
    assert seen[0] == "CLM-1002"


def test_cli_modes(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    monkeypatch.setattr(main, "run_queue", lambda: ["CLM-1001: done"])
    assert cli.main([]) == 0
    assert "CLM-1001: done" in capsys.readouterr().out

    seen: list[str] = []
    monkeypatch.setattr(main, "run", lambda cid, tid: seen.append(cid) or "one done")
    assert cli.main(["CLM-1001"]) == 0
    assert seen == ["CLM-1001"]
    assert "one done" in capsys.readouterr().out

    assert cli.main(["--help"]) == 0
    assert "Usage:" in capsys.readouterr().out

    assert cli.main(["A", "B"]) == 2
    assert "Usage:" in capsys.readouterr().err


def test_model_provider_selection_and_no_data_dir_access(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.delenv("USE_OPEN_ROUTER", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        main.model()

    monkeypatch.setenv("GOOGLE_API_KEY", "google-test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    default_llm = main.model()
    assert isinstance(default_llm, ChatGoogleGenerativeAI)
    assert default_llm.model == "gemini-2.5-flash"

    monkeypatch.setenv("MODEL_NAME", "gemini-test-model")
    override_google_llm = main.model()
    assert isinstance(override_google_llm, ChatGoogleGenerativeAI)
    assert override_google_llm.model == "gemini-test-model"

    monkeypatch.setenv("USE_OPEN_ROUTER", "true")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        main.model()

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    default_openrouter_llm = main.model()
    assert isinstance(default_openrouter_llm, ChatOpenAI)
    assert default_openrouter_llm.model_name == "openai/gpt-6-luna"
    assert default_openrouter_llm.reasoning_effort == "low"

    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    override_openrouter_llm = main.model()
    assert isinstance(override_openrouter_llm, ChatOpenAI)
    assert override_openrouter_llm.model_name == "openrouter/free"
    assert override_openrouter_llm.reasoning_effort is None

    monkeypatch.setenv("USE_OPEN_ROUTER", "sometimes")
    with pytest.raises(ValueError, match="USE_OPEN_ROUTER"):
        main.model()

    source = Path(main.__file__).read_text(encoding="utf-8")
    assert "data/" not in source
    assert "policy_wording.md" not in source
    assert "claims_manual" not in source
    assert "evals" not in source

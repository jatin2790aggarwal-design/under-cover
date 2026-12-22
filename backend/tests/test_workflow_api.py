from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as test_client:
        yield test_client


def test_approve_and_pay_within_limit(client: TestClient):
    started = client.post("/api/claims/CLM-1001/start", json={"thread_id": "t-1"})
    assert started.status_code == 200
    assert started.json()["status"] == "in_progress"

    decided = client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "approve",
            "payout": 420.0,
            "reason": "Covered crew cancellation over the waiting period.",
            "policy_section": "Section 3. Trip Delay",
        },
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "decided"
    assert decided.json()["payout"] == 420.0
    assert not decided.json()["paid"]

    paid = client.post("/api/claims/CLM-1001/pay", json={"amount": 420.0})
    assert paid.status_code == 200
    assert paid.json()["paid"] is True
    assert paid.json()["paid_amount"] == 420.0

    # Cannot start or re-decide or double-pay once paid
    assert (
        client.post("/api/claims/CLM-1001/pay", json={"amount": 420.0}).status_code
        == 409
    )
    assert (
        client.post("/api/claims/CLM-1001/start", json={"thread_id": "t-2"}).status_code
        == 409
    )
    assert (
        client.post(
            "/api/claims/CLM-1001/decision",
            json={
                "decision": "decline",
                "payout": 0.0,
                "reason": "Retry",
                "policy_section": "Section 9",
            },
        ).status_code
        == 409
    )


def test_over_limit_payout_blocked_until_handler_signs_off(client: TestClient):
    decided = client.post(
        "/api/claims/CLM-1002/decision",
        json={
            "decision": "approve",
            "payout": 1250.0,
            "reason": "Covered baggage loss over the approval limit.",
            "policy_section": "Section 5. Baggage and Personal Effects",
        },
    )
    assert decided.status_code == 200
    assert decided.json()["status"] == "waiting_for_sign_off"
    assert decided.json()["paid"] is False

    blocked = client.post("/api/claims/CLM-1002/pay", json={"amount": 1250.0})
    assert blocked.status_code == 403
    assert "sign-off" in blocked.json()["detail"]
    assert client.get("/api/claims/CLM-1002").json()["paid"] is False

    # Wrong amount rejected before sign-off check
    wrong = client.post("/api/claims/CLM-1002/pay", json={"amount": 900.0})
    assert wrong.status_code == 400

    # Unknown handler and non-waiting claim rejected
    assert (
        client.post(
            "/api/claims/CLM-1002/sign-off", json={"handler_id": "HND-99"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/claims/CLM-1001/sign-off", json={"handler_id": "HND-01"}
        ).status_code
        == 409
    )

    signed = client.post("/api/claims/CLM-1002/sign-off", json={"handler_id": "HND-01"})
    assert signed.status_code == 200
    assert signed.json()["signed_off_by"] == "HND-01"
    assert signed.json()["signed_off_at"] is not None
    assert signed.json()["status"] == "decided"
    assert signed.json()["paid"] is False

    paid = client.post("/api/claims/CLM-1002/pay", json={"amount": 1250.0})
    assert paid.status_code == 200
    assert paid.json()["paid"] is True
    assert paid.json()["paid_amount"] == 1250.0


def test_handler_without_over_limit_permission_blocked(client: TestClient):
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO handlers (handler_id, name, role, email, can_approve_over_limit)
            VALUES ('HND-90', 'Junior Handler', 'Trainee', 'j@example.com', 0)
            """
        )
    client.post(
        "/api/claims/CLM-1002/decision",
        json={
            "decision": "approve",
            "payout": 1200.0,
            "reason": "Covered claim.",
            "policy_section": "Section 5",
        },
    )
    resp = client.post("/api/claims/CLM-1002/sign-off", json={"handler_id": "HND-90"})
    assert resp.status_code == 403


def test_decline_refer_and_validation_rules(client: TestClient):
    bad_neg = client.post(
        "/api/claims/CLM-1003/decision",
        json={
            "decision": "approve",
            "payout": -10.0,
            "reason": "Bad",
            "policy_section": "Section 1",
        },
    )
    assert bad_neg.status_code == 400

    bad_zero = client.post(
        "/api/claims/CLM-1003/decision",
        json={
            "decision": "approve",
            "payout": 0.0,
            "reason": "Bad",
            "policy_section": "Section 1",
        },
    )
    assert bad_zero.status_code == 400

    bad_decline = client.post(
        "/api/claims/CLM-1003/decision",
        json={
            "decision": "decline",
            "payout": 50.0,
            "reason": "Bad",
            "policy_section": "Section 9",
        },
    )
    assert bad_decline.status_code == 400

    declined = client.post(
        "/api/claims/CLM-1003/decision",
        json={
            "decision": "decline",
            "payout": 0.0,
            "reason": "Excluded by policy.",
            "policy_section": "Section 9. General exclusions",
        },
    )
    assert declined.status_code == 200
    assert declined.json()["status"] == "decided"
    assert (
        client.post("/api/claims/CLM-1003/pay", json={"amount": 10.0}).status_code
        == 409
    )


def test_steps_recorded_in_order(client: TestClient):
    first = client.post(
        "/api/claims/CLM-1001/steps",
        json={
            "thread_id": "t-1",
            "step_type": "tool_call",
            "name": "get_claim",
            "detail": "claim_id=CLM-1001",
        },
    )
    second = client.post(
        "/api/claims/CLM-1001/steps",
        json={
            "thread_id": "t-1",
            "step_type": "tool_result",
            "name": "get_claim",
            "detail": "Loaded CLM-1001",
        },
    )
    assert first.status_code == 200
    assert second.status_code == 200

    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert [s["step_type"] for s in steps] == ["tool_call", "tool_result"]
    assert steps[0]["step_id"] < steps[1]["step_id"]

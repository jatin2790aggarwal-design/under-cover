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


def test_list_claims_seeded_in_queue_order(client: TestClient):
    response = client.get("/api/claims")
    assert response.status_code == 200
    claims = response.json()
    assert len(claims) == 25
    assert claims[0]["claim_id"] == "CLM-1001"
    assert all(claim["status"] == "waiting" for claim in claims)
    assert all(not claim["paid"] for claim in claims)


def test_init_db_is_idempotent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "idempotent.db"))
    db.init_db()
    with db.connect() as conn:
        conn.execute("UPDATE claims SET status = 'decided' WHERE claim_id = 'CLM-1001'")
    db.init_db()
    claim = db.get_claim("CLM-1001")
    assert claim is not None
    assert claim.status == "decided"


def test_get_claim_and_not_found(client: TestClient):
    response = client.get("/api/claims/CLM-1001")
    assert response.status_code == 200
    claim = response.json()
    assert claim["policy_id"] == "POL-2001"
    assert claim["customer_id"] == "CUS-3001"
    assert claim["customer_name"] == "Maya Patel"
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert client.get("/api/claims/CLM-9999").status_code == 404


def test_list_claim_steps_empty_and_not_found(client: TestClient):
    response = client.get("/api/claims/CLM-1001/steps")
    assert response.status_code == 200
    assert response.json() == []
    assert client.get("/api/claims/CLM-9999/steps").status_code == 404


def test_get_policy_customer_plan_handlers(client: TestClient):
    policy = client.get("/api/policies/POL-2001")
    assert policy.status_code == 200
    assert policy.json()["plan"] == "premium"
    assert client.get("/api/policies/POL-9999").status_code == 404

    customer = client.get("/api/customers/CUS-3001")
    assert customer.status_code == 200
    assert customer.json()["name"] == "Maya Patel"
    assert len(customer.json()["previous_claims"]) == 1
    assert client.get("/api/customers/CUS-9999").status_code == 404

    plan = client.get("/api/plans/premium")
    assert plan.status_code == 200
    assert plan.json()["plan"]["deductible"] == 50.0
    assert len(plan.json()["add_ons"]) == 3
    assert client.get("/api/plans/unknown").status_code == 404

    handlers = client.get("/api/handlers")
    assert handlers.status_code == 200
    assert len(handlers.json()) == 3
    assert handlers.json()[0]["handler_id"] == "HND-01"


def test_get_instructions_excludes_evals_and_manual(client: TestClient):
    response = client.get("/api/instructions")
    assert response.status_code == 200
    data = response.json()
    assert data["policy_wording_version"] == "2026.1"
    assert data["payout_approval_limit"] == 1000.0
    assert "UnderCover Agent" in data["system_prompt"]
    assert "UnderCover Travel Insurance: Policy Wording" in data["policy_wording"]
    assert "claims_manual" not in data["policy_wording"].lower()
    assert "wild animal" not in data["policy_wording"].lower()
    assert "third claim in 12 months" not in data["policy_wording"].lower()


def test_openapi_has_operation_ids_docstrings_and_no_optional_inputs(
    client: TestClient,
):
    schema = client.get("/openapi.json").json()
    for path, methods in schema["paths"].items():
        for method, op in methods.items():
            assert op.get("operationId"), f"Missing operationId for {method} {path}"
            summary = op.get("summary", "").strip()
            description = op.get("description", "").strip()
            assert summary, f"Missing docstring summary for {method} {path}"
            assert "\n" not in description, (
                f"Expected one-line docstring for {method} {path}"
            )
            for param in op.get("parameters", []):
                assert param.get("required") is True, (
                    f"Optional param {param['name']} in {method} {path}"
                )
            body = op.get("requestBody")
            if body:
                ref = body["content"]["application/json"]["schema"]["$ref"]
                model_name = ref.split("/")[-1]
                model_schema = schema["components"]["schemas"][model_name]
                props = set(model_schema.get("properties", {}).keys())
                required = set(model_schema.get("required", []))
                assert props == required, f"Optional body fields in {method} {path}"

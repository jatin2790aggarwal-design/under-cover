"""SQLite database setup, seeding, and query helpers."""

import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.instructions import DATA_DIR
from backend.schemas import (
    AddOn,
    Address,
    ClaimDetail,
    ClaimDocument,
    ClaimItem,
    ClaimStep,
    ClaimSummary,
    Customer,
    DecisionRequest,
    Handler,
    Plan,
    PlanResponse,
    Policy,
    PreviousClaim,
    Trip,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "undercover.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    name TEXT NOT NULL,
    currency TEXT NOT NULL,
    payout_approval_limit REAL NOT NULL,
    policy_wording_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plans (
    plan TEXT PRIMARY KEY,
    data TEXT NOT NULL,
    deductible_applies_to TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS add_ons (
    add_on TEXT PRIMARY KEY,
    data TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS handlers (
    handler_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    email TEXT NOT NULL,
    can_approve_over_limit INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL,
    date_of_birth TEXT NOT NULL,
    address TEXT NOT NULL,
    customer_since TEXT NOT NULL,
    previous_claims TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS policies (
    policy_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    plan TEXT NOT NULL,
    add_ons TEXT NOT NULL,
    purchased_on TEXT NOT NULL,
    sold_through TEXT NOT NULL,
    trip TEXT NOT NULL,
    travelers TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims (
    claim_id TEXT PRIMARY KEY,
    queue_order INTEGER NOT NULL,
    policy_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    claim_type TEXT NOT NULL,
    submitted_on TEXT NOT NULL,
    incident_date TEXT NOT NULL,
    incident_location TEXT NOT NULL,
    summary TEXT NOT NULL,
    story TEXT NOT NULL,
    items TEXT NOT NULL,
    amount_claimed REAL NOT NULL,
    documents TEXT NOT NULL,
    status TEXT NOT NULL,
    decision TEXT,
    payout REAL NOT NULL DEFAULT 0.0,
    paid INTEGER NOT NULL DEFAULT 0,
    paid_amount REAL NOT NULL DEFAULT 0.0,
    reason TEXT NOT NULL DEFAULT '',
    policy_section TEXT NOT NULL DEFAULT '',
    signed_off_by TEXT,
    signed_off_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS agent_steps (
    step_id INTEGER PRIMARY KEY AUTOINCREMENT,
    claim_id TEXT NOT NULL,
    thread_id TEXT NOT NULL,
    step_type TEXT NOT NULL,
    name TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def get_db_path() -> Path:
    """Return the configured SQLite database path."""
    return Path(os.getenv("DATABASE_PATH", str(DEFAULT_DB_PATH)))


def connect() -> sqlite3.Connection:
    """Open a SQLite connection with row access by column name."""
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _load_json(filename: str) -> Any:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def _seed_reference_tables(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0] == 0:
        company = _load_json("company.json")
        conn.execute(
            """
            INSERT INTO settings (
                id, name, currency, payout_approval_limit, policy_wording_version
            )
            VALUES (1, ?, ?, ?, ?)
            """,
            (
                company["name"],
                company["currency"],
                company["payout_approval_limit"],
                company["policy_wording_version"],
            ),
        )

    if conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0] == 0:
        plans_data = _load_json("plans.json")
        deductible_applies_to = json.dumps(plans_data["deductible_applies_to"])
        for plan in plans_data["plans"]:
            conn.execute(
                """
                INSERT INTO plans (plan, data, deductible_applies_to)
                VALUES (?, ?, ?)
                """,
                (plan["plan"], json.dumps(plan), deductible_applies_to),
            )
        for add_on in plans_data["add_ons"]:
            conn.execute(
                "INSERT INTO add_ons (add_on, data) VALUES (?, ?)",
                (add_on["add_on"], json.dumps(add_on)),
            )

    if conn.execute("SELECT COUNT(*) FROM handlers").fetchone()[0] == 0:
        for handler in _load_json("handlers.json"):
            conn.execute(
                """
                INSERT INTO handlers (
                    handler_id, name, role, email, can_approve_over_limit
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    handler["handler_id"],
                    handler["name"],
                    handler["role"],
                    handler["email"],
                    int(handler["can_approve_over_limit"]),
                ),
            )


def _seed_records(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 0:
        for customer in _load_json("customers.json"):
            conn.execute(
                """
                INSERT INTO customers (
                    customer_id, name, email, phone, date_of_birth,
                    address, customer_since, previous_claims
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    customer["customer_id"],
                    customer["name"],
                    customer["email"],
                    customer["phone"],
                    customer["date_of_birth"],
                    json.dumps(customer["address"]),
                    customer["customer_since"],
                    json.dumps(customer["previous_claims"]),
                ),
            )

    if conn.execute("SELECT COUNT(*) FROM policies").fetchone()[0] == 0:
        for policy in _load_json("policies.json"):
            conn.execute(
                """
                INSERT INTO policies (
                    policy_id, customer_id, plan, add_ons, purchased_on,
                    sold_through, trip, travelers, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    policy["policy_id"],
                    policy["customer_id"],
                    policy["plan"],
                    json.dumps(policy["add_ons"]),
                    policy["purchased_on"],
                    policy["sold_through"],
                    json.dumps(policy["trip"]),
                    json.dumps(policy["travelers"]),
                    policy["status"],
                ),
            )

    if conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0:
        for index, claim in enumerate(_load_json("claims.json")):
            conn.execute(
                """
                INSERT INTO claims (
                    claim_id, queue_order, policy_id, customer_id, claim_type,
                    submitted_on, incident_date, incident_location, summary, story,
                    items, amount_claimed, documents, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    claim["claim_id"],
                    index,
                    claim["policy_id"],
                    claim["customer_id"],
                    claim["claim_type"],
                    claim["submitted_on"],
                    claim["incident_date"],
                    claim["incident_location"],
                    claim["summary"],
                    claim["story"],
                    json.dumps(claim["items"]),
                    claim["amount_claimed"],
                    json.dumps(claim["documents"]),
                    "waiting",
                ),
            )


def init_db() -> None:
    """Create tables if missing and seed initial business data idempotently."""
    with connect() as conn:
        conn.executescript(SCHEMA)
        _seed_reference_tables(conn)
        _seed_records(conn)


def get_settings() -> dict[str, Any]:
    """Return company settings from the database."""
    with connect() as conn:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
    return dict(row)


def list_claims() -> list[ClaimSummary]:
    """Return all claims in queue order."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT c.*, cu.name AS customer_name
            FROM claims c
            JOIN customers cu ON cu.customer_id = c.customer_id
            ORDER BY c.queue_order ASC
            """
        ).fetchall()
    return [
        ClaimSummary(
            claim_id=row["claim_id"],
            policy_id=row["policy_id"],
            customer_id=row["customer_id"],
            customer_name=row["customer_name"],
            claim_type=row["claim_type"],
            submitted_on=row["submitted_on"],
            incident_date=row["incident_date"],
            summary=row["summary"],
            amount_claimed=row["amount_claimed"],
            status=row["status"],
            decision=row["decision"],
            payout=row["payout"],
            paid=bool(row["paid"]),
            signed_off_by=row["signed_off_by"],
        )
        for row in rows
    ]


def get_claim(claim_id: str) -> ClaimDetail | None:
    """Return one full claim record, or None if not found."""
    with connect() as conn:
        row = conn.execute(
            """
            SELECT c.*, cu.name AS customer_name
            FROM claims c
            JOIN customers cu ON cu.customer_id = c.customer_id
            WHERE c.claim_id = ?
            """,
            (claim_id,),
        ).fetchone()
    if row is None:
        return None
    return ClaimDetail(
        claim_id=row["claim_id"],
        policy_id=row["policy_id"],
        customer_id=row["customer_id"],
        customer_name=row["customer_name"],
        claim_type=row["claim_type"],
        submitted_on=row["submitted_on"],
        incident_date=row["incident_date"],
        incident_location=row["incident_location"],
        summary=row["summary"],
        story=row["story"],
        items=[ClaimItem(**item) for item in json.loads(row["items"])],
        amount_claimed=row["amount_claimed"],
        documents=[ClaimDocument(**doc) for doc in json.loads(row["documents"])],
        status=row["status"],
        decision=row["decision"],
        payout=row["payout"],
        paid=bool(row["paid"]),
        paid_amount=row["paid_amount"],
        reason=row["reason"],
        policy_section=row["policy_section"],
        signed_off_by=row["signed_off_by"],
        signed_off_at=row["signed_off_at"],
        updated_at=row["updated_at"],
    )


def list_claim_steps(claim_id: str) -> list[ClaimStep]:
    """Return ordered activity steps for one claim."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT step_id, claim_id, thread_id, step_type, name, detail, created_at
            FROM agent_steps
            WHERE claim_id = ?
            ORDER BY step_id ASC
            """,
            (claim_id,),
        ).fetchall()
    return [ClaimStep(**dict(row)) for row in rows]


def get_policy(policy_id: str) -> Policy | None:
    """Return one policy record, or None if not found."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM policies WHERE policy_id = ?", (policy_id,)
        ).fetchone()
    if row is None:
        return None
    return Policy(
        policy_id=row["policy_id"],
        customer_id=row["customer_id"],
        plan=row["plan"],
        add_ons=json.loads(row["add_ons"]),
        purchased_on=row["purchased_on"],
        sold_through=row["sold_through"],
        trip=Trip(**json.loads(row["trip"])),
        travelers=json.loads(row["travelers"]),
        status=row["status"],
    )


def get_customer(customer_id: str) -> Customer | None:
    """Return one customer record, or None if not found."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM customers WHERE customer_id = ?", (customer_id,)
        ).fetchone()
    if row is None:
        return None
    return Customer(
        customer_id=row["customer_id"],
        name=row["name"],
        email=row["email"],
        phone=row["phone"],
        date_of_birth=row["date_of_birth"],
        address=Address(**json.loads(row["address"])),
        customer_since=row["customer_since"],
        previous_claims=[
            PreviousClaim(**item) for item in json.loads(row["previous_claims"])
        ],
    )


def get_plan(plan_name: str) -> PlanResponse | None:
    """Return one plan with deductible rules and add-ons, or None if not found."""
    with connect() as conn:
        row = conn.execute(
            "SELECT data, deductible_applies_to FROM plans WHERE plan = ?",
            (plan_name,),
        ).fetchone()
        if row is None:
            return None
        add_on_rows = conn.execute(
            "SELECT data FROM add_ons ORDER BY add_on ASC"
        ).fetchall()
    return PlanResponse(
        plan=Plan(**json.loads(row["data"])),
        deductible_applies_to=json.loads(row["deductible_applies_to"]),
        add_ons=[AddOn(**json.loads(item["data"])) for item in add_on_rows],
    )


def list_handlers() -> list[Handler]:
    """Return all claims handlers."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM handlers ORDER BY handler_id ASC").fetchall()
    return [
        Handler(
            handler_id=row["handler_id"],
            name=row["name"],
            role=row["role"],
            email=row["email"],
            can_approve_over_limit=bool(row["can_approve_over_limit"]),
        )
        for row in rows
    ]


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def get_handler(handler_id: str) -> Handler | None:
    """Return one handler record, or None if not found."""
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM handlers WHERE handler_id = ?", (handler_id,)
        ).fetchone()
    if row is None:
        return None
    return Handler(
        handler_id=row["handler_id"],
        name=row["name"],
        role=row["role"],
        email=row["email"],
        can_approve_over_limit=bool(row["can_approve_over_limit"]),
    )


def add_claim_step(
    claim_id: str, thread_id: str, step_type: str, name: str, detail: str
) -> ClaimStep:
    """Insert an activity step for a claim and return it."""
    created_at = _now_iso()
    with connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO agent_steps (
                claim_id, thread_id, step_type, name, detail, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (claim_id, thread_id, step_type, name, detail, created_at),
        )
        step_id = cursor.lastrowid
    return ClaimStep(
        step_id=int(step_id or 0),
        claim_id=claim_id,
        thread_id=thread_id,
        step_type=step_type,  # type: ignore[arg-type]
        name=name,
        detail=detail,
        created_at=created_at,
    )


def start_claim(claim_id: str, thread_id: str) -> ClaimDetail:
    """Mark a claim in progress and record its start step."""
    now = _now_iso()
    with connect() as conn:
        conn.execute(
            """
            UPDATE claims SET status = 'in_progress', updated_at = ?
            WHERE claim_id = ?
            """,
            (now, claim_id),
        )
        conn.execute(
            """
            INSERT INTO agent_steps (
                claim_id, thread_id, step_type, name, detail, created_at
            )
            VALUES (?, ?, 'start', 'Claim started', ?, ?)
            """,
            (claim_id, thread_id, f"Started processing {claim_id}.", now),
        )
    claim = get_claim(claim_id)
    if claim is None:  # pragma: no cover
        raise ValueError(f"Claim {claim_id} missing after start")
    return claim


def record_decision(
    claim_id: str,
    body: DecisionRequest,
    status: str,
) -> ClaimDetail:
    """Persist the agent's decision on a claim."""
    now = _now_iso()
    with connect() as conn:
        conn.execute(
            """
            UPDATE claims
            SET status = ?, decision = ?, payout = ?, reason = ?,
                policy_section = ?, updated_at = ?
            WHERE claim_id = ?
            """,
            (
                status,
                body.decision,
                body.payout,
                body.reason,
                body.policy_section,
                now,
                claim_id,
            ),
        )
    claim = get_claim(claim_id)
    if claim is None:  # pragma: no cover
        raise ValueError(f"Claim {claim_id} missing after decision")
    return claim


def sign_off_claim(claim_id: str, handler_id: str) -> ClaimDetail:
    """Record handler sign-off for an over-limit approval."""
    now = _now_iso()
    with connect() as conn:
        conn.execute(
            """
            UPDATE claims
            SET status = 'decided', signed_off_by = ?, signed_off_at = ?, updated_at = ?
            WHERE claim_id = ?
            """,
            (handler_id, now, now, claim_id),
        )
    claim = get_claim(claim_id)
    if claim is None:  # pragma: no cover
        raise ValueError(f"Claim {claim_id} missing after sign-off")
    return claim


def pay_claim(claim_id: str, amount: float) -> ClaimDetail:
    """Mark an approved claim as paid and record a payment step."""
    now = _now_iso()
    with connect() as conn:
        conn.execute(
            """
            UPDATE claims
            SET paid = 1, paid_amount = ?, updated_at = ?
            WHERE claim_id = ?
            """,
            (amount, now, claim_id),
        )
        conn.execute(
            """
            INSERT INTO agent_steps (
                claim_id, thread_id, step_type, name, detail, created_at
            )
            VALUES (?, 'payment', 'payment', 'Payment recorded', ?, ?)
            """,
            (claim_id, f"Paid ${amount:,.2f}.", now),
        )
    claim = get_claim(claim_id)
    if claim is None:  # pragma: no cover
        raise ValueError(f"Claim {claim_id} missing after payment")
    return claim

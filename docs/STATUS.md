# Status

Phase 2 of the pilot plan is complete:

- `backend/`: SQLite database (`backend/db.py`) seeded idempotently from `data/` (excluding `data/evals/`, `data/claims_manual.md`, and `data/security/`), shared instructions and `policy_wording.md` (`backend/instructions.py`), Pydantic schemas (`backend/schemas.py`), read endpoints, and workflow write endpoints (`start_claim`, `add_claim_step`, `record_decision`, `sign_off_claim`, and separate `pay_claim` enforcing the `403` block for payouts over `$1,000.00` without handler sign-off).
- `agent/`: still the hello-world skeleton (Phase 3).
- `dashboard/`: still the hello-world skeleton (Phases 4 and 5).
- `e2e/`: still the health check test (Phase 6).

Run `npm run dev` to start the backend and dashboard, and `npm run check` to run all checks.

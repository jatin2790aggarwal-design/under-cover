# Status

Phase 1 of the pilot plan is complete:

- `backend/`: SQLite database (`backend/db.py`) seeded idempotently from `data/` (excluding `data/evals/`, `data/claims_manual.md`, and `data/security/`), shared instructions and `policy_wording.md` (`backend/instructions.py`), Pydantic schemas (`backend/schemas.py`), and read endpoints for health, claims, claim steps, policies, customers, plans, handlers, and instructions.
- `agent/`: still the hello-world skeleton (Phase 3).
- `dashboard/`: still the hello-world skeleton (Phases 4 and 5).
- `e2e/`: still the health check test (Phase 6).

Run `npm run dev` to start the backend and dashboard, and `npm run check` to run all checks.

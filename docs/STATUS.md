# Status

Phase 3 of the pilot plan is complete:

- `backend/`: SQLite database (`backend/db.py`) seeded idempotently from `data/` (excluding `data/evals/`, `data/claims_manual.md`, and `data/security/`), shared instructions and `policy_wording.md` (`backend/instructions.py`), Pydantic schemas (`backend/schemas.py`), read endpoints, and workflow write endpoints (`start_claim`, `add_claim_step`, `record_decision`, `sign_off_claim`, and separate `pay_claim` enforcing the `403` block for payouts over `$1,000.00` without handler sign-off).
- `agent/`: LangChain `create_agent` on OpenRouter (`agent/main.py`) fetching instructions and records strictly over the backend API, streaming step-by-step updates to `/api/claims/{claim_id}/steps`, handling `403` blocked payments cleanly, and CLI runner (`agent/__main__.py`).
- `dashboard/`: still the hello-world skeleton (Phases 4 and 5).
- `e2e/`: still the health check test (Phase 6).

Commands:

- `npm run dev` — start the backend and dashboard
- `npm run check` — run all checks
- `uv run -m agent` — work every waiting claim in queue order
- `uv run -m agent CLM-1001` — work one claim

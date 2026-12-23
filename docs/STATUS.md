# Status

The UnderCover pilot plan is complete. See [PILOT_OVERVIEW.md](PILOT_OVERVIEW.md) for a plain-language diagram of the application's architecture and claim-processing flow.

- `backend/`: SQLite database (`backend/db.py`) seeded idempotently from `data/` (excluding `data/evals/`, `data/claims_manual.md`, and `data/security/`), shared instructions and `policy_wording.md` (`backend/instructions.py`), Pydantic schemas (`backend/schemas.py`), read endpoints, and workflow write endpoints (`start_claim`, `add_claim_step`, `record_decision`, `sign_off_claim`, and separate `pay_claim` enforcing the `403` block for payouts over `$1,000.00` without handler sign-off).
- `agent/`: LangChain `create_agent` defaults to Google Gemini (`gemini-2.5-flash`) and can use OpenRouter (`openai/gpt-6-luna`) with `USE_OPEN_ROUTER=true`. It fetches instructions and records strictly over the backend API, streams step-by-step updates to `/api/claims/{claim_id}/steps`, handles `403` blocked payments cleanly, and includes the CLI runner (`agent/__main__.py`).
- `dashboard/`: brand typography and light/dark CSS tokens (`dashboard/src/styles.css`), queue view with status counts and filtering, full claim detail view with policy/customer history, live polling agent activity trace, handler sign-off and payment controls, and read-only instructions and policy wording view (`MarkdownView`).
- `e2e/`: Playwright end-to-end coverage for the queue, claim detail, live steps, instructions, sign-off/payment flow, and light/dark themes using an isolated SQLite database.

Commands:

- `npm run dev` — start the backend and dashboard
- `npm run check` — run all checks
- `uv run -m agent` — work every waiting claim in queue order
- `uv run -m agent CLM-1001` — work one claim

The default Google provider needs `GOOGLE_API_KEY` in `.env`. Set `USE_OPEN_ROUTER=true` and `OPENROUTER_API_KEY` to select OpenRouter instead. `MODEL_NAME` overrides the model name for the selected provider.

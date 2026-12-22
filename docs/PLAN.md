# UnderCover Pilot Plan

This plan covers the pilot described in [SPEC.md](SPEC.md), following the stack in [TECH_STACK.md](TECH_STACK.md), the standards in [CODE_STANDARDS.md](CODE_STANDARDS.md), the brand in [BRAND.md](BRAND.md), and the workflow in [PROCESS.md](PROCESS.md).

## Approach

- **Keep data and rules in the backend.** `backend/` owns a local SQLite database seeded from `data/` (never `data/evals/`, `data/claims_manual.md`, or `data/security/`). All business rules, especially blocking payouts over $1,000.00 until a handler signs off, are enforced server-side.
- **Strict API contracts.** Every FastAPI route has an `operation_id`, a one-line docstring, and no optional inputs (required path/query parameters and required Pydantic fields). Paying a claim is a separate operation that takes the amount.
- **Agent isolated behind HTTP.** `agent/` uses LangChain's `create_agent` on OpenRouter (`openai/gpt-6-luna` with low reasoning effort by default, or `MODEL_NAME` if set) and reads claims, policies, customers, plans, and its instructions only through the backend's API. It never reads `data/` directly.
- **CLI-driven agent, polling dashboard.** Following [AGENTS.md](../AGENTS.md), the agent runs from the command line (`uv run -m agent` for all waiting claims in queue order, or `uv run -m agent CLM-1001` for one claim). While working, it posts step-by-step updates to the backend, and the dashboard polls to show live progress.
- **Out of scope for the pilot.** No claims manual in the agent's context (policy wording only), no sign-in, no real payments, no customer messages, and no automated tests calling a live LLM.

## Architecture Overview

```text
data/ (excluding evals/, claims_manual.md, security/)
        |
        v (idempotent startup seed)
backend/ (FastAPI + SQLite)
  - Read endpoints: claims, steps, policies, customers, plans, handlers, instructions
  - Write endpoints: start, steps, decision, sign-off, pay (enforces >$1,000 sign-off block)
        ^                        ^
        | HTTP (tools + steps)   | HTTP (Vite /api proxy)
agent/ (LangChain create_agent   dashboard/ (React + Vite + TS)
  on OpenRouter + CLI runner)      - Queue view with statuses
                                   - Claim detail + live steps + sign-off/pay
                                   - Read-only instructions & policy wording
```

## Phase 1: Backend database and read API

### What this builds

- `backend/db.py`: SQLite connection helpers, schema creation, and idempotent seeding from `data/company.json`, `data/plans.json`, `data/handlers.json`, `data/policies.json`, `data/customers.json`, and `data/claims.json` (mapping initial `open` status to `waiting`). Uses `DATABASE_PATH` environment variable if set, defaulting to `backend/undercover.db` (ignored by git via `*.db`).
- `backend/instructions.py`: holds the pilot agent's system prompt (working strictly from policy wording, no claims manual, explaining decisions in two or three sentences with the policy section, respecting the $1,000.00 sign-off rule) and loads `data/policy_wording.md` once.
- `backend/schemas.py`: Pydantic response models with strict types and no optional input models.
- `backend/main.py`: FastAPI routes with `operation_id`, one-line docstring, and no optional inputs:
  - `GET /api/health` (`health`) — existing health check
  - `GET /api/claims` (`list_claims`) — queue order summary list (includes customer name, status, decision, payout, paid, signed_off_by)
  - `GET /api/claims/{claim_id}` (`get_claim`) — full claim with story, items, documents, decision, payout, paid status, reason, policy section, and sign-off fields
  - `GET /api/claims/{claim_id}/steps` (`list_claim_steps`) — ordered agent activity steps for a claim
  - `GET /api/policies/{policy_id}` (`get_policy`) — policy record with plan, add-ons, trip, travelers, purchase date
  - `GET /api/customers/{customer_id}` (`get_customer`) — customer record with `previous_claims`
  - `GET /api/plans/{plan}` (`get_plan`) — plan limits, waiting periods, deductible, and add-ons
  - `GET /api/handlers` (`list_handlers`) — handlers list for sign-off
  - `GET /api/instructions` (`get_instructions`) — read-only system prompt, `policy_wording.md` content, version, and `payout_approval_limit`
- FastAPI lifespan initializes and seeds the DB on startup without overwriting existing decisions/steps on restart.
- `backend/tests/test_read_api.py`: tests using a temporary SQLite DB (`tmp_path`) covering schema seeding, idempotency, every read endpoint, 404 responses, OpenAPI contract checks (`operation_id`, docstring, zero optional inputs), and verifying `data/evals/` and `data/claims_manual.md` are never exposed.

### Why this approach

- Built-in `sqlite3` avoids adding an ORM dependency and keeps the code easy to read and debug.
- Serving instructions and `policy_wording.md` from one backend endpoint guarantees the agent and dashboard always display the exact same instructions.

### Success criteria

- [x] `uv run pytest backend -q` passes with at least 80% coverage across `backend/`.
- [x] `uv run ruff format --check && uv run ruff check && pyright` reports zero errors on `backend/`.
- [x] Starting the backend and calling `GET /api/claims` returns 25 claims in queue order (`CLM-1001` first), all with status `waiting`.
- [x] `GET /api/claims/CLM-1001` returns full story, items, and documents; `GET /api/claims/CLM-9999` returns `404`.
- [x] `GET /api/policies/POL-2001`, `GET /api/customers/CUS-3001`, `GET /api/plans/premium`, and `GET /api/handlers` return `200` with the seeded records.
- [x] `GET /api/instructions` returns the system prompt, `policy_wording.md` version `2026.1` text, and `payout_approval_limit: 1000.0`, with no content from `data/evals/` or `data/claims_manual.md`.
- [x] OpenAPI schema test confirms every operation has an `operation_id`, a one-line docstring, and no optional parameters or optional request body fields.

## Phase 2: Backend workflow, payment guard, and sign-off API

### What this builds

- Request schemas in `backend/schemas.py` with all fields required (no defaults, no `None` unions):
  - `StartClaimRequest`: `thread_id: str`
  - `AddStepRequest`: `thread_id: str`, `step_type: Literal["start", "tool_call", "tool_result", "decision", "payment", "error", "complete"]`, `name: str`, `detail: str`
  - `DecisionRequest`: `decision: Literal["approve", "decline", "refer"]`, `payout: float`, `reason: str`, `policy_section: str`
  - `SignOffRequest`: `handler_id: str`
  - `PayClaimRequest`: `amount: float`
- Write routes in `backend/main.py` (each with `operation_id`, one-line docstring, no optional inputs):
  - `POST /api/claims/{claim_id}/start` (`start_claim`) — moves a claim to `in_progress`, logs a `start` step, returns updated claim
  - `POST /api/claims/{claim_id}/steps` (`add_claim_step`) — appends an ordered step for the claim
  - `POST /api/claims/{claim_id}/decision` (`record_decision`) — validates `payout >= 0` (`payout == 0` for `decline` and `refer`, `payout > 0` for `approve`); saves decision, payout, reason, and policy section; sets `status = "waiting_for_sign_off"` when `decision == "approve"` and `payout > payout_approval_limit`, otherwise sets `status = "decided"`
  - `POST /api/claims/{claim_id}/sign-off` (`sign_off_claim`) — validates handler exists with `can_approve_over_limit` and claim status is `waiting_for_sign_off`; records `signed_off_by` and `signed_off_at`; moves `status` to `decided` (leaving `paid = false` until paid)
  - `POST /api/claims/{claim_id}/pay` (`pay_claim`) — separate payment endpoint enforcing:
    1. claim exists (`404` otherwise)
    2. `decision == "approve"` (`409` otherwise)
    3. not already paid (`409` otherwise)
    4. `amount > 0` and `amount == approved payout` (`400` otherwise)
    5. if `amount > payout_approval_limit` or `payout > payout_approval_limit`, `signed_off_by` must be non-empty (`403` otherwise — blocks payment even if the agent tries to pay)
    6. on success sets `paid = true`, `paid_amount = amount`, `updated_at`, and logs a `payment` step
- `backend/tests/test_workflow_api.py`: tests covering normal approve + pay (<= $1,000), decline/refer rejection of non-zero payout and pay attempt, > $1,000 approve -> `waiting_for_sign_off` -> blocked `403` pay attempt -> handler sign-off -> successful pay, double-pay `409`, wrong amount `400`, invalid handler `404`/`403`, step ordering, and OpenAPI contract check across all routes including writes.

### Why this approach

- Keeping `sign-off` and `pay` as distinct endpoints ensures the $1,000.00 rule is enforced directly on the payment operation regardless of caller (agent or handler).
- Recording every state transition and step in SQLite lets the dashboard display reliable progress with simple polling.

### Success criteria

- [ ] `uv run pytest backend -q` passes with at least 80% coverage across `backend/`.
- [ ] `uv run ruff format --check && uv run ruff check && pyright` reports zero errors on `backend/`.
- [ ] Calling `POST /api/claims/CLM-1001/start`, `decision` with `approve` and `payout: 420.0`, and `pay` with `amount: 420.0` sets `status: "decided"` and `paid: true`, `paid_amount: 420.0`.
- [ ] Calling `POST /api/claims/CLM-1002/decision` with `approve` and `payout: 1250.0` sets `status: "waiting_for_sign_off"` and `paid: false`.
- [ ] Calling `POST /api/claims/CLM-1002/pay` with `amount: 1250.0` before sign-off returns `403` and leaves `paid: false`.
- [ ] Calling `POST /api/claims/CLM-1002/sign-off` with `handler_id: "HND-01"` sets `signed_off_by: "HND-01"` and `status: "decided"`, after which `POST /api/claims/CLM-1002/pay` with `amount: 1250.0` returns `200` and sets `paid: true`.
- [ ] Calling `POST /api/claims/CLM-1002/pay` a second time returns `409`.
- [ ] Calling `POST /api/claims/CLM-1001/steps` and then `GET /api/claims/CLM-1001/steps` returns steps in insertion order.
- [ ] OpenAPI schema test still passes with zero optional inputs across all read and write endpoints.

## Phase 3: UnderCover Agent and CLI runner

### What this builds

- `agent/main.py`: updates the existing agent while keeping `run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str` and `model()` (`openai/gpt-6-luna` with `reasoning_effort="low"` by default, or `MODEL_NAME` if set):
  - Fetches system prompt and policy wording from `GET /api/instructions` before creating the agent.
  - Starts the claim via `POST /api/claims/{claim_id}/start` with `thread_id`.
  - Tools calling only the backend HTTP API:
    - `get_claim(claim_id)`
    - `get_policy(policy_id)`
    - `get_customer(customer_id)`
    - `get_plan(plan)`
    - `record_decision(claim_id, decision, payout, reason, policy_section)`
    - `pay_claim(claim_id, amount)` — handles `403` cleanly by returning a message explaining payment is blocked pending handler sign-off (so the agent can finish cleanly without crashing)
  - Streams execution with `agent.stream(..., stream_mode="updates")`, posting concise `tool_call`, `tool_result`, `decision`/`payment`, and `complete` steps to `POST /api/claims/{claim_id}/steps` as each chunk arrives.
  - Adds `run_queue()` helper that fetches `GET /api/claims` and calls `run(claim_id, thread_id)` for each claim with `status == "waiting"` in queue order.
  - Uses `BACKEND_URL` env var defaulting to `http://localhost:8000`.
- `agent/__main__.py`: CLI entry point supporting:
  - `uv run -m agent` — runs every waiting claim in queue order and prints a short summary per claim
  - `uv run -m agent CLM-1001` — runs a single claim and prints the agent's final reply
- `agent/tests/test_agent.py`: replaces hello-world tests with `StubModel` tests using `TestClient(app)` against an isolated temp DB covering:
  - approve <= $1,000 (reads claim/policy/customer/plan, records decision, pays claim, logs ordered steps)
  - approve > $1,000 where agent attempts `pay_claim` (backend returns 403, agent logs blocked payment step, claim stays `waiting_for_sign_off` and unpaid, agent completes cleanly)
  - decline decision (no payment attempted, `status == "decided"`, `payout == 0`)
  - CLI single-claim and queue runs (`run_queue` skips non-waiting claims)
  - `MODEL_NAME` default (`openai/gpt-6-luna` with low reasoning effort) and override (`openrouter/free`)
  - Static check / test confirming `agent/` does not reference `data/` paths.

### Why this approach

- Using `agent.stream(..., stream_mode="updates")` captures tool calls and outputs natively from LangChain's `create_agent`, giving live step-by-step visibility in the dashboard with minimal code.
- Keeping `llm` injection in `run()` makes the entire agent lifecycle deterministic and fast to test with zero API cost.

### Success criteria

- [ ] `uv run pytest agent -q` passes with at least 80% coverage across `agent/`.
- [ ] `uv run ruff format --check && uv run ruff check && pyright` reports zero errors across `backend/` and `agent/`.
- [ ] Test verifies `agent` reads instructions from `GET /api/instructions` and never opens files under `data/`.
- [ ] Test verifies when `StubModel` approves $1,250.00 and calls `pay_claim`, the backend blocks payment (`403`), the claim ends in `waiting_for_sign_off` with `paid: false`, and steps record the blocked attempt.
- [ ] Test verifies `uv run -m agent CLM-1001` (with stubbed `run`) invokes only `CLM-1001`, and `uv run -m agent` processes only waiting claims in queue order.
- [ ] `uv run python -m agent --help` or invalid argument usage behaves cleanly with a short usage message.

## Phase 4: Dashboard foundation, branding, and claims queue

### What this builds

- `dashboard/index.html`: loads Google Fonts (`Instrument Sans`, `Instrument Serif`, `JetBrains Mono`) and sets page title to `UnderCover Claims`.
- `dashboard/src/styles.css`: CSS custom properties implementing [BRAND.md](BRAND.md):
  - Light mode (`#F0F4F5` page, `#FFFFFF` panels, `#073B4C` ink) and dark mode (`#04232E` page, `#000000` panels, `#CDD8DB` ink) toggled via a subtle button and respected with `data-theme`.
  - Palette tokens: Sea Green `#06D6A0`, Marigold `#FFC145`, Coral `#F78C6B`, Cerulean `#118AB2`, Raspberry `#EF476F`, with darkened text variants on light surfaces and lightened variants on dark surfaces for accessible contrast.
  - Rounded panels with no outlines, no single-edge panel borders, no thin top-bar lines, and no heavy gradients.
- `dashboard/src/api.ts`: typed fetch wrappers matching backend response schemas (strict TypeScript, zero `any`), plus `formatUsd(amount)` and plain-English label helpers (`waiting` -> `Waiting`, `in_progress` -> `In progress`, `waiting_for_sign_off` -> `Waiting for sign-off`, `decided` -> `Decided`).
- `dashboard/src/components/StatusBadge.tsx`: color-coded pill badges using the brand palette (Sea Green for decided/approved, Marigold for waiting for sign-off, Coral for in progress, Cerulean for waiting, Raspberry for declined/error).
- `dashboard/src/components/QueueView.tsx`: summary counts for the four claim states, simple status filter controls, and clean queue table/list showing claim ID (JetBrains Mono), customer name, claim type, submitted date, amount claimed (USD), status badge, and decision/payout when decided.
- `dashboard/src/App.tsx`: header with UnderCover wordmark (Instrument Sans + subtle Instrument Serif tagline), navigation between `Queue` and `Instructions`, theme toggle, backend status error banner if unreachable, and automatic queue polling every 2 seconds while any claim is `in_progress` (or on a modest interval so CLI runs show up automatically).
- `dashboard/src/QueueView.test.tsx` and updated `dashboard/src/App.test.tsx`: vitest + React Testing Library tests covering rendering, status counts, filtering, USD formatting, theme toggle, error state, and clicking a claim to select it.

### Why this approach

- Plain CSS variables keep the bundle tiny and match the exact brand tokens with zero extra UI library dependencies.
- Using React state for switching between Queue, Claim Detail, and Instructions avoids adding a router dependency for three screens (simple per [CODE_STANDARDS.md](CODE_STANDARDS.md)).

### Success criteria

- [ ] `npm run check:ts` passes (Prettier, ESLint with zero errors including `jsx-a11y`, tsc strict mode, vitest with at least 80% statement coverage).
- [ ] Starting backend and dashboard with `npm run dev` and opening `http://localhost:5173` in the browser (checked via Playwright MCP server) shows the UnderCover Queue with 25 claims, status counts (`25` waiting initially), Instrument Sans / Serif / JetBrains Mono fonts loaded, and rounded borderless panels on `#F0F4F5` (light) and `#04232E` (dark).
- [ ] Filtering by status updates the displayed rows accurately.
- [ ] No exclamation marks appear in visible UI copy, and all money values format as US dollars (e.g., `$420.00`).
- [ ] Switching between light and dark mode preserves readable text contrast with no horizontal overflow.

## Phase 5: Claim detail view, live activity trace, sign-off, and instructions page

### What this builds

- `dashboard/src/components/ClaimDetailView.tsx`: full view for one selected claim with a back link to the queue:
  - Header with claim ID, summary, status badge, claim type, submitted date, incident date and location, and amount claimed.
  - Decision panel showing outcome (`Approve`, `Decline`, `Refer`), payout amount, payment status (`Paid` / `Unpaid` / `Blocked pending sign-off`), 2–3 sentence reason, and cited policy section.
  - Sign-off controls when status is `waiting_for_sign_off`: select a handler from `GET /api/handlers` and click `Sign off`, calling `POST /api/claims/{claim_id}/sign-off` and refreshing the claim.
  - Payment release button (`Pay claim`) when `decision === "approve"`, `!paid`, and either `payout <= 1000` or `signed_off_by` is present, calling `POST /api/claims/{claim_id}/pay` with the approved payout amount. Shows a clear message if the backend blocks payment (`403`).
  - Customer and policy panel: plan name, add-ons, trip destination/dates/cost, travelers, purchase date, contact info, and `previous_claims` table.
  - Claim story, claimed items table (with USD total), and supporting documents rendered cleanly.
  - Live step-by-step agent activity panel (`GET /api/claims/{claim_id}/steps`), ordered chronologically with step type badges, tool/step name, detail text, and timestamps. Polls every 1.5 seconds while the claim is `in_progress` and refreshes the claim when status changes.
- `dashboard/src/components/InstructionsView.tsx`: read-only view fetching `GET /api/instructions`, displaying the agent's system prompt, the policy wording version and approval limit (`$1,000.00`), and the rendered policy wording sections (cleanly formatted without raw markdown clutter or extra dependencies).
- Tests: `dashboard/src/ClaimDetailView.test.tsx` and `dashboard/src/InstructionsView.test.tsx` covering full claim display, policy/customer history, live step polling stopping once decided, sign-off flow, payment release, blocked payment error message, and read-only instructions rendering.

### Why this approach

- Rendering `policy_wording.md` with a tiny, safe React helper (headings, paragraphs, bullet lists, tables) keeps the bundle small, avoids `dangerouslySetInnerHTML`, and preserves readability.
- Polling only while a claim is `in_progress` keeps the dashboard responsive during CLI runs without hammering the backend once claims finish.

### Success criteria

- [ ] `npm run check:ts` passes (Prettier, ESLint, tsc, vitest >= 80% coverage).
- [ ] In the browser (checked via Playwright MCP server), clicking `CLM-1001` shows the full story, items, documents, policy (`POL-2001`), customer (`CUS-3001`) with previous claims, and empty activity panel before the agent runs.
- [ ] Sending `start` and `steps` calls to the backend API while viewing a claim causes the steps to appear automatically in the activity panel without refreshing the page.
- [ ] When a claim is approved for `$1,250.00`, the detail view shows `Waiting for sign-off`, displays the handler picker and `Sign off` button, and hides/blocks payment until signed off. Signing off switches it to `Decided` and enables `Pay claim`, which marks it `Paid` (`$1,250.00`).
- [ ] Opening the `Instructions` tab displays the agent's system prompt, policy wording version `2026.1`, approval limit `$1,000.00`, and policy wording sections, read only (no edit controls).

## Phase 6: End-to-end tests, full verification, and status docs

### What this builds

- `playwright.config.ts`: uses an isolated temporary database path (`DATABASE_PATH` pointing to a fresh test DB cleaned/created before e2e starts via a small cross-platform `.mjs` helper if needed) so Playwright runs never mutate the student's working DB and work on Windows and macOS.
- `e2e/claims.spec.ts`: replaces the hello-world `health.spec.ts` (or keeps a quick health assertion alongside) with end-to-end scenarios driven through the real backend and dashboard with zero LLM calls:
  1. Queue loads 25 seeded claims in order with status counts and status filtering.
  2. Opening `CLM-1001` displays customer, policy, previous claims, story, items, and documents.
  3. Opening `Instructions` displays read-only system instructions and policy wording (`2026.1`).
  4. Driving `CLM-1002` through the API (`start`, step log, `decision` approving `$1,250.00`) verifies the backend returns `403` on premature `pay`, the dashboard shows `Waiting for sign-off` and live steps, selecting a handler and clicking `Sign off` succeeds, and clicking `Pay claim` completes payment (`Paid $1,250.00`).
  5. Toggling light and dark mode works cleanly.
- `docs/STATUS.md`: updated to describe the completed pilot, database seeding, API overview, CLI commands (`uv run -m agent`, `uv run -m agent CLM-1001`), dev command (`npm run dev`), check command (`npm run check`), and a note on testing against a real OpenRouter model via `OPENROUTER_API_KEY` and optional `MODEL_NAME`.

### Why this approach

- Driving the e2e test through real HTTP calls to the backend tests the entire contract end-to-end without depending on a paid/flaky LLM.
- Isolating the e2e database ensures `npm run check` is repeatable and never pollutes the student's local queue.

### Success criteria

- [ ] `npm run check` exits with code 0 (ruff format, ruff lint, pyright, pytest >= 80%, prettier, eslint, tsc, vitest >= 80%, Playwright e2e).
- [ ] `e2e/claims.spec.ts` passes all scenarios cleanly with zero console errors.
- [ ] Browser spot-check with Playwright MCP server confirms Queue, Claim Detail, Sign-off/Pay state, and Instructions pages look clean in both light and dark modes.
- [ ] `docs/STATUS.md` lists exact commands to run the app (`npm run dev`), all checks (`npm run check`), the full queue agent (`uv run -m agent`), and a single-claim run (`uv run -m agent CLM-1001`).
- [ ] `git status` shows no stray databases, debug files, or modifications to `data/`.

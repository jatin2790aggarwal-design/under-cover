# UnderCover Pilot Overview

UnderCover is a claims desk for travel insurance. It gives claims handlers a queue, a full view of each claim, and an AI agent that can prepare decisions. Handlers remain responsible for decisions over $1,000.00 and for releasing any payment.

## System at a glance

```mermaid
flowchart LR
    Data[Business data] --> DB[(SQLite database)]
    API[FastAPI backend] <--> DB
    Dashboard[React dashboard] -->|Read and update claims| API
    Agent[UnderCover agent] -->|Read data and record work| API
    Model[Gemini by default, or OpenRouter] <--> Agent

    subgraph User experience
        Dashboard
    end

    subgraph Application
        API
        DB
        Agent
    end

    subgraph AI provider
        Model
    end
```

## What each part does

| Part | Responsibility |
|---|---|
| Data files | Supply policies, claims, customers, plans, handlers, and policy wording for the pilot. |
| SQLite database | Stores the live claims queue, decisions, sign-offs, payments, and agent activity. |
| FastAPI backend | Owns business rules and provides the API used by both the dashboard and agent. |
| React dashboard | Lets handlers browse, filter, inspect, sign off, and pay claims. |
| UnderCover agent | Reads a claim and policy information, makes a recommendation, and records its work. |
| Google Gemini or OpenRouter | Runs the language model selected for the agent. Gemini is the default; OpenRouter is an optional provider. |

## How a claim moves through the pilot

```mermaid
stateDiagram-v2
    [*] --> Waiting
    Waiting --> InProgress: Agent starts claim
    InProgress --> WaitingForSignOff: Approval is over $1,000.00
    InProgress --> Decided: Approved at $1,000.00 or less
    InProgress --> Decided: Declined or referred
    WaitingForSignOff --> Decided: Handler signs off
    Decided --> Paid: Handler or system releases approved payment
    Paid --> [*]
```

`Waiting`, `In progress`, `Waiting for sign-off`, `Decided`, and `Paid` describe the claim's current position. Agent decisions and actual payments are separate, so a claim can be decided without yet being paid.

## Normal claim-processing flow

```mermaid
sequenceDiagram
    actor Handler
    participant Queue as Dashboard queue
    participant API as Claims API
    participant Agent
    participant Model as Gemini or OpenRouter model

    Handler->>Queue: Select a claim or start the agent
    Queue->>API: Read claim and status
    Agent->>API: Start claim
    API-->>Queue: Status becomes In progress

    Agent->>API: Read claim, policy, customer, plan, and instructions
    Agent->>Model: Ask model to decide the claim
    Model-->>Agent: Decision, payout, reason, and policy section

    Agent->>API: Record decision
    alt Approval over $1,000.00
        API-->>Queue: Waiting for sign-off
        Handler->>Queue: Select authorized handler and sign off
        Queue->>API: Record sign-off
    else Approval at or below $1,000.00
        API-->>Queue: Decided
    else Decline or refer
        API-->>Queue: Decided
    end

    opt Claim is approved
        Handler->>Queue: Release payment
        Queue->>API: Pay approved amount
        API-->>Queue: Paid
    end
```

## What handlers can do

### Queue

- See all claims in queue order.
- View counts for waiting, in progress, waiting for sign-off, and decided claims.
- Filter the queue by status.
- Open a claim for full details.

### Claim detail

- Review the claim story, submitted items, supporting documents, and amount claimed.
- Review the customer's policy and previous claim history.
- Read the agent decision, payout, reason, and policy section.
- Watch agent activity as the agent reads and records work.
- Sign off an approved payout over $1,000.00.
- Release an approved payment when it is allowed.

### Instructions

- Read the agent system prompt.
- Read the policy wording and its version.
- Confirm the payout approval limit.

## Payment and sign-off rule

The backend enforces the payment rule for every caller. The agent and dashboard use the same API, and a payment cannot bypass the rule.

1. A claim must have an `approve` decision.
2. The payment amount must match the approved payout.
3. Payouts at or below $1,000.00 can be paid without sign-off.
4. Payouts over $1,000.00 require sign-off from an authorized handler.
5. A payment call made before sign-off returns `403` and does not change the claim.
6. After sign-off, the claim can be paid once.

```mermaid
flowchart TD
    A[Payment requested] --> B{Claim approved?}
    B -->|No| C[Reject: 409]
    B -->|Yes| D{Amount matches payout and is positive?}
    D -->|No| E[Reject: 400]
    D -->|Yes| F{Payout over $1,000.00?}
    F -->|No| G[Record paid]
    F -->|Yes| H{Handler signed off?}
    H -->|No| I[Reject: 403]
    H -->|Yes| J{Already paid?}
    J -->|Yes| K[Reject: 409]
    J -->|No| G
```

## Data boundaries

The agent receives its work through the backend API. It does not open the business data files directly and cannot read held-out evaluations.

```text
Included in the pilot data layer:
- claims queue
- policies
- customers
- plans
- handlers
- policy wording

Excluded from the agent and dashboard:
- data/evals/            held-out handler answers
- data/claims_manual.md  outside the pilot scope
- data/security/         future security material
```

## Running the pilot

Start the backend and dashboard:

```bash
npm run dev
```

Open:

- Dashboard: `http://localhost:5173`
- API documentation: `http://localhost:8000/docs`

Process one claim:

```bash
uv run -m agent CLM-1001
```

Process every claim currently marked as waiting:

```bash
uv run -m agent
```

Run all project checks:

```bash
npm run check
```

The default Google Gemini provider needs `GOOGLE_API_KEY` in `.env` and uses `gemini-2.5-flash`. To use OpenRouter instead, set `USE_OPEN_ROUTER=true` and provide `OPENROUTER_API_KEY`. `MODEL_NAME` overrides the model name for the selected provider. Tests use stub models and do not call a live provider.

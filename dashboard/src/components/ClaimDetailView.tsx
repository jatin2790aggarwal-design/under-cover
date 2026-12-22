import { useEffect, useState } from "react";
import {
  type ClaimDetail,
  type ClaimStep,
  type Customer,
  fetchClaim,
  fetchClaimSteps,
  fetchCustomer,
  fetchHandlers,
  fetchPolicy,
  formatClaimType,
  formatUsd,
  type Handler,
  payClaim,
  type Policy,
  signOffClaim,
} from "../api";
import { DecisionBadge, StatusBadge } from "./StatusBadge";

interface ClaimDetailViewProps {
  claimId: string;
  onBack: () => void;
  onClaimUpdated: () => void;
}

const APPROVAL_LIMIT = 1000;

export function ClaimDetailView({
  claimId,
  onBack,
  onClaimUpdated,
}: Readonly<ClaimDetailViewProps>) {
  const [claim, setClaim] = useState<ClaimDetail | null>(null);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [customer, setCustomer] = useState<Customer | null>(null);
  const [handlers, setHandlers] = useState<Handler[]>([]);
  const [steps, setSteps] = useState<ClaimStep[]>([]);
  const [selectedHandler, setSelectedHandler] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      try {
        const [claimData, stepData, handlerData] = await Promise.all([
          fetchClaim(claimId),
          fetchClaimSteps(claimId),
          fetchHandlers(),
        ]);
        const [policyData, customerData] = await Promise.all([
          fetchPolicy(claimData.policy_id),
          fetchCustomer(claimData.customer_id),
        ]);
        if (!active) return;
        setClaim(claimData);
        setSteps(stepData);
        setHandlers(handlerData);
        setSelectedHandler(handlerData[0]?.handler_id ?? "");
        setPolicy(policyData);
        setCustomer(customerData);
        setError(null);
      } catch (err: unknown) {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Could not load claim.");
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [claimId]);

  useEffect(() => {
    if (claim?.status !== "in_progress") return;
    let active = true;
    const timer = window.setInterval(() => {
      Promise.all([fetchClaim(claimId), fetchClaimSteps(claimId)])
        .then(([nextClaim, nextSteps]) => {
          if (!active) return;
          setClaim(nextClaim);
          setSteps(nextSteps);
          if (nextClaim.status !== "in_progress") {
            onClaimUpdated();
          }
        })
        .catch(() => {
          // Next poll will retry while the claim is in progress.
        });
    }, 1500);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [claim, claimId, onClaimUpdated]);

  async function handleSignOff() {
    if (!claim || !selectedHandler) return;
    setBusy(true);
    setActionError(null);
    try {
      const updated = await signOffClaim(claim.claim_id, selectedHandler);
      setClaim(updated);
      onClaimUpdated();
    } catch (err: unknown) {
      setActionError(err instanceof Error ? err.message : "Sign-off failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePay() {
    if (!claim) return;
    setBusy(true);
    setActionError(null);
    try {
      const updated = await payClaim(claim.claim_id, claim.payout);
      const nextSteps = await fetchClaimSteps(claim.claim_id);
      setClaim(updated);
      setSteps(nextSteps);
      onClaimUpdated();
    } catch (err: unknown) {
      setActionError(err instanceof Error ? err.message : "Payment failed.");
    } finally {
      setBusy(false);
    }
  }

  if (error) {
    return (
      <section className="stack">
        <button type="button" className="btn-secondary" onClick={onBack}>
          Back to queue
        </button>
        <div className="banner-error" role="alert">
          {error}
        </div>
      </section>
    );
  }

  if (!claim) {
    return (
      <div className="panel">
        <p className="muted">Loading claim {claimId}.</p>
      </div>
    );
  }

  return (
    <section className="stack" aria-label={`Claim ${claim.claim_id}`}>
      <div>
        <button type="button" className="btn-secondary" onClick={onBack}>
          Back to queue
        </button>
      </div>
      <ClaimHeaderPanel claim={claim} />
      <DecisionPanel
        claim={claim}
        handlers={handlers}
        selectedHandler={selectedHandler}
        onSelectHandler={setSelectedHandler}
        onSignOff={() => {
          void handleSignOff();
        }}
        onPay={() => {
          void handlePay();
        }}
        busy={busy}
        actionError={actionError}
      />
      <ActivityPanel steps={steps} />
      <div className="detail-grid">
        <StoryAndItemsPanel claim={claim} />
        <PolicyCustomerPanel policy={policy} customer={customer} />
      </div>
      <DocumentsPanel claim={claim} />
    </section>
  );
}

function ClaimHeaderPanel({ claim }: Readonly<{ claim: ClaimDetail }>) {
  return (
    <div className="panel">
      <div className="section-head">
        <div>
          <p className="mono claim-id-large">{claim.claim_id}</p>
          <h2 className="claim-heading">{claim.summary}</h2>
        </div>
        <StatusBadge status={claim.status} />
      </div>
      <div className="meta-row">
        <div>
          <span className="meta-label">Type</span>
          <span>{formatClaimType(claim.claim_type)}</span>
        </div>
        <div>
          <span className="meta-label">Submitted</span>
          <span className="mono">{claim.submitted_on}</span>
        </div>
        <div>
          <span className="meta-label">Incident date</span>
          <span className="mono">{claim.incident_date}</span>
        </div>
        <div>
          <span className="meta-label">Location</span>
          <span>{claim.incident_location}</span>
        </div>
        <div>
          <span className="meta-label">Amount claimed</span>
          <span className="mono">{formatUsd(claim.amount_claimed)}</span>
        </div>
      </div>
    </div>
  );
}

interface DecisionPanelProps {
  claim: ClaimDetail;
  handlers: Handler[];
  selectedHandler: string;
  onSelectHandler: (id: string) => void;
  onSignOff: () => void;
  onPay: () => void;
  busy: boolean;
  actionError: string | null;
}

function DecisionPanel({
  claim,
  handlers,
  selectedHandler,
  onSelectHandler,
  onSignOff,
  onPay,
  busy,
  actionError,
}: Readonly<DecisionPanelProps>) {
  const needsSignOff = claim.status === "waiting_for_sign_off";
  const canPay =
    claim.decision === "approve" &&
    !claim.paid &&
    (claim.payout <= APPROVAL_LIMIT || Boolean(claim.signed_off_by));

  return (
    <div className="panel">
      <h3>Agent decision</h3>
      {claim.decision ? (
        <div className="decision-body">
          <div className="meta-row">
            <div>
              <span className="meta-label">Outcome</span>
              <DecisionBadge decision={claim.decision} />
            </div>
            <div>
              <span className="meta-label">Payout</span>
              <span className="mono">{formatUsd(claim.payout)}</span>
            </div>
            <div>
              <span className="meta-label">Payment</span>
              <span>{paymentStatusLabel(claim)}</span>
            </div>
            <div>
              <span className="meta-label">Policy section</span>
              <span>{claim.policy_section || "—"}</span>
            </div>
          </div>
          <p>{claim.reason}</p>
          {claim.signed_off_by ? (
            <p className="muted">
              Signed off by <span className="mono">{claim.signed_off_by}</span>
              {claim.signed_off_at ? ` at ${claim.signed_off_at}` : ""}
            </p>
          ) : null}
        </div>
      ) : (
        <p className="muted">No decision recorded yet.</p>
      )}
      {actionError ? (
        <div className="banner-error" role="alert">
          {actionError}
        </div>
      ) : null}
      {needsSignOff ? (
        <div className="action-bar">
          <label htmlFor="handler-select" className="meta-label">
            Handler sign-off
          </label>
          <select
            id="handler-select"
            value={selectedHandler}
            onChange={(event) => {
              onSelectHandler(event.target.value);
            }}
            className="select-input"
          >
            {handlers.map((handler) => (
              <option key={handler.handler_id} value={handler.handler_id}>
                {handler.name} ({handler.role})
              </option>
            ))}
          </select>
          <button
            type="button"
            className="btn-primary"
            disabled={busy}
            onClick={onSignOff}
          >
            Sign off
          </button>
        </div>
      ) : null}
      {canPay ? (
        <div className="action-bar">
          <button
            type="button"
            className="btn-primary"
            disabled={busy}
            onClick={onPay}
          >
            Pay claim ({formatUsd(claim.payout)})
          </button>
        </div>
      ) : null}
    </div>
  );
}

function ActivityPanel({ steps }: Readonly<{ steps: ClaimStep[] }>) {
  return (
    <div className="panel">
      <h3>Agent activity</h3>
      {steps.length === 0 ? (
        <p className="muted">No agent activity recorded yet.</p>
      ) : (
        <ol className="step-list">
          {steps.map((step) => (
            <li key={step.step_id} className="step-item">
              <div className="step-head">
                <span className="badge badge-waiting">{step.step_type}</span>
                <strong>{step.name}</strong>
                <span className="mono muted step-time">{step.created_at}</span>
              </div>
              <p className="step-detail">{step.detail}</p>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function StoryAndItemsPanel({ claim }: Readonly<{ claim: ClaimDetail }>) {
  return (
    <div className="panel">
      <h3>Claim story</h3>
      <p>{claim.story}</p>
      <h4>Claimed items</h4>
      <div className="table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>Item</th>
              <th>Category</th>
              <th>Amount</th>
            </tr>
          </thead>
          <tbody>
            {claim.items.map((item, idx) => (
              <tr key={`${item.description}-${String(idx)}`}>
                <td>{item.description}</td>
                <td>{formatClaimType(item.category)}</td>
                <td className="mono">{formatUsd(item.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function PolicyCustomerPanel({
  policy,
  customer,
}: Readonly<{ policy: Policy | null; customer: Customer | null }>) {
  return (
    <div className="panel">
      <h3>Policy and customer</h3>
      {policy ? (
        <div className="meta-stack">
          <div>
            <span className="meta-label">Policy</span>
            <span className="mono">{policy.policy_id}</span> (
            {formatClaimType(policy.plan)})
          </div>
          <div>
            <span className="meta-label">Add-ons</span>
            <span>
              {policy.add_ons.length > 0
                ? policy.add_ons.map(formatClaimType).join(", ")
                : "None"}
            </span>
          </div>
          <div>
            <span className="meta-label">Trip</span>
            <span>
              {policy.trip.destination} ({policy.trip.departs_on} to{" "}
              {policy.trip.returns_on})
            </span>
          </div>
          <div>
            <span className="meta-label">Trip cost</span>
            <span className="mono">{formatUsd(policy.trip.trip_cost)}</span>
          </div>
          <div>
            <span className="meta-label">Purchased</span>
            <span className="mono">{policy.purchased_on}</span>
          </div>
        </div>
      ) : null}
      {customer ? (
        <div className="customer-block">
          <h4>Customer</h4>
          <p>
            {customer.name} ·{" "}
            <span className="mono">{customer.customer_id}</span>
          </p>
          <p className="muted">
            {customer.email} · {customer.phone}
          </p>
          <h4>Previous claims</h4>
          {customer.previous_claims.length === 0 ? (
            <p className="muted">No previous claims.</p>
          ) : (
            <ul className="prev-claims">
              {customer.previous_claims.map((prev) => (
                <li key={prev.claim_id}>
                  <span className="mono">{prev.claim_id}</span> (
                  {prev.incident_date}): {prev.summary} —{" "}
                  {formatUsd(prev.amount_paid)}
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}

function DocumentsPanel({ claim }: Readonly<{ claim: ClaimDetail }>) {
  return (
    <div className="panel">
      <h3>Supporting documents</h3>
      {claim.documents.length === 0 ? (
        <p className="muted">No supporting documents attached.</p>
      ) : (
        <div className="doc-list">
          {claim.documents.map((doc) => (
            <article key={doc.name} className="doc-card">
              <div className="step-head">
                <strong>{doc.name}</strong>
                <span className="badge badge-decided">
                  {formatClaimType(doc.type)}
                </span>
              </div>
              <p>{doc.content}</p>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}

function paymentStatusLabel(claim: ClaimDetail): string {
  if (claim.paid) return `Paid ${formatUsd(claim.paid_amount)}`;
  if (claim.status === "waiting_for_sign_off") {
    return "Blocked pending sign-off";
  }
  if (claim.decision === "approve") return "Unpaid";
  return "Not applicable";
}

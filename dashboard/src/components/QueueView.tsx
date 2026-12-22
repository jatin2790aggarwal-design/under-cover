import { useState } from "react";
import {
  type ClaimStatus,
  type ClaimSummary,
  formatClaimType,
  formatDecision,
  formatUsd,
  statusLabel,
} from "../api";
import { StatusBadge } from "./StatusBadge";

type FilterValue = "all" | ClaimStatus;

const FILTERS: { value: FilterValue; label: string }[] = [
  { value: "all", label: "All" },
  { value: "waiting", label: statusLabel("waiting") },
  { value: "in_progress", label: statusLabel("in_progress") },
  { value: "waiting_for_sign_off", label: statusLabel("waiting_for_sign_off") },
  { value: "decided", label: statusLabel("decided") },
];

interface QueueViewProps {
  claims: ClaimSummary[];
  onSelectClaim: (claimId: string) => void;
}

export function QueueView({ claims, onSelectClaim }: Readonly<QueueViewProps>) {
  const [filter, setFilter] = useState<FilterValue>("all");

  const counts = {
    waiting: claims.filter((c) => c.status === "waiting").length,
    in_progress: claims.filter((c) => c.status === "in_progress").length,
    waiting_for_sign_off: claims.filter(
      (c) => c.status === "waiting_for_sign_off",
    ).length,
    decided: claims.filter((c) => c.status === "decided").length,
  };

  const visibleClaims =
    filter === "all"
      ? claims
      : claims.filter((claim) => claim.status === filter);

  return (
    <section aria-label="Claims queue">
      <div className="summary-grid">
        <div className="stat-card stat-waiting">
          <span className="stat-label">Waiting</span>
          <span className="stat-value" data-testid="count-waiting">
            {counts.waiting}
          </span>
        </div>
        <div className="stat-card stat-progress">
          <span className="stat-label">In progress</span>
          <span className="stat-value" data-testid="count-in-progress">
            {counts.in_progress}
          </span>
        </div>
        <div className="stat-card stat-signoff">
          <span className="stat-label">Waiting for sign-off</span>
          <span className="stat-value" data-testid="count-sign-off">
            {counts.waiting_for_sign_off}
          </span>
        </div>
        <div className="stat-card stat-decided">
          <span className="stat-label">Decided</span>
          <span className="stat-value" data-testid="count-decided">
            {counts.decided}
          </span>
        </div>
      </div>

      <div className="panel">
        <div className="filter-bar" role="group" aria-label="Filter by status">
          {FILTERS.map((item) => (
            <button
              key={item.value}
              type="button"
              className={`filter-chip${filter === item.value ? " active" : ""}`}
              onClick={() => {
                setFilter(item.value);
              }}
              aria-pressed={filter === item.value}
            >
              {item.label}
            </button>
          ))}
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Claim</th>
                <th>Customer</th>
                <th>Type</th>
                <th>Submitted</th>
                <th>Claimed</th>
                <th>Status</th>
                <th>Decision</th>
              </tr>
            </thead>
            <tbody>
              {visibleClaims.map((claim) => (
                <tr key={claim.claim_id}>
                  <td>
                    <button
                      type="button"
                      className="claim-link"
                      onClick={() => {
                        onSelectClaim(claim.claim_id);
                      }}
                    >
                      {claim.claim_id}
                    </button>
                  </td>
                  <td>{claim.customer_name}</td>
                  <td>{formatClaimType(claim.claim_type)}</td>
                  <td className="mono">{claim.submitted_on}</td>
                  <td className="mono">{formatUsd(claim.amount_claimed)}</td>
                  <td>
                    <StatusBadge status={claim.status} />
                  </td>
                  <td>{formatQueueDecision(claim)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {visibleClaims.length === 0 ? (
            <p className="empty-state">No claims match this filter.</p>
          ) : null}
        </div>
      </div>
    </section>
  );
}

function formatQueueDecision(claim: ClaimSummary): string {
  if (!claim.decision) return "—";
  if (claim.decision === "approve") {
    const suffix = claim.paid ? " (paid)" : "";
    return `${formatDecision(claim.decision)} ${formatUsd(claim.payout)}${suffix}`;
  }
  return formatDecision(claim.decision);
}

import { type ClaimStatus, type DecisionOutcome, statusLabel } from "../api";

interface StatusBadgeProps {
  status: ClaimStatus;
}

const STATUS_CLASS: Record<ClaimStatus, string> = {
  waiting: "badge badge-waiting",
  in_progress: "badge badge-in-progress",
  waiting_for_sign_off: "badge badge-sign-off",
  decided: "badge badge-decided",
};

export function StatusBadge({ status }: Readonly<StatusBadgeProps>) {
  return <span className={STATUS_CLASS[status]}>{statusLabel(status)}</span>;
}

interface DecisionBadgeProps {
  decision: DecisionOutcome;
}

const DECISION_CLASS: Record<DecisionOutcome, string> = {
  approve: "badge badge-decided",
  decline: "badge badge-decline",
  refer: "badge badge-refer",
};

const DECISION_TEXT: Record<DecisionOutcome, string> = {
  approve: "Approved",
  decline: "Declined",
  refer: "Referred",
};

export function DecisionBadge({ decision }: Readonly<DecisionBadgeProps>) {
  return (
    <span className={DECISION_CLASS[decision]}>{DECISION_TEXT[decision]}</span>
  );
}

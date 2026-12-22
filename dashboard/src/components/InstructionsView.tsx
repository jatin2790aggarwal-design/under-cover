import { useEffect, useState } from "react";
import {
  fetchInstructions,
  formatUsd,
  type InstructionsResponse,
} from "../api";
import { MarkdownView } from "./MarkdownView";

export function InstructionsView() {
  const [data, setData] = useState<InstructionsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchInstructions()
      .then((result) => {
        if (!active) return;
        setData(result);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : "Could not load instructions.",
        );
      });
    return () => {
      active = false;
    };
  }, []);

  if (error) {
    return (
      <div className="banner-error" role="alert">
        {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="panel">
        <p className="muted">Loading agent instructions.</p>
      </div>
    );
  }

  return (
    <section className="stack" aria-label="Agent instructions">
      <div className="panel">
        <div className="section-head">
          <h2>Agent instructions</h2>
          <span className="badge badge-waiting">Read only</span>
        </div>
        <div className="meta-row">
          <div>
            <span className="meta-label">Policy wording version</span>
            <span className="mono">{data.policy_wording_version}</span>
          </div>
          <div>
            <span className="meta-label">Payout approval limit</span>
            <span className="mono">
              {formatUsd(data.payout_approval_limit)}
            </span>
          </div>
        </div>
        <pre className="prompt-block">{data.system_prompt}</pre>
      </div>

      <div className="panel">
        <MarkdownView text={data.policy_wording} />
      </div>
    </section>
  );
}

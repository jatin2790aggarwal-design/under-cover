import { useCallback, useEffect, useState } from "react";
import { type ClaimSummary, fetchClaims } from "./api";
import { ClaimDetailView } from "./components/ClaimDetailView";
import { InstructionsView } from "./components/InstructionsView";
import { QueueView } from "./components/QueueView";

type Tab = "queue" | "instructions";
type Theme = "light" | "dark";

export function App() {
  const [claims, setClaims] = useState<ClaimSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<Tab>("queue");
  const [selectedClaimId, setSelectedClaimId] = useState<string | null>(null);
  const [theme, setTheme] = useState<Theme>("light");

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  const loadClaims = useCallback(async () => {
    try {
      const data = await fetchClaims();
      setClaims(data);
      setError(null);
    } catch {
      setError("Backend is unavailable. Check that the server is running.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchClaims()
      .then((data) => {
        if (!active) return;
        setClaims(data);
        setError(null);
      })
      .catch(() => {
        if (!active) return;
        setError("Backend is unavailable. Check that the server is running.");
      })
      .finally(() => {
        if (!active) return;
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const hasInProgress = claims.some((claim) => claim.status === "in_progress");

  useEffect(() => {
    const intervalMs = hasInProgress ? 2000 : 10000;
    const timer = window.setInterval(() => {
      void loadClaims();
    }, intervalMs);
    return () => {
      window.clearInterval(timer);
    };
  }, [hasInProgress, loadClaims]);

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand-group">
          <h1 className="brand-name">UnderCover</h1>
          <p className="brand-tagline">Travel insurance claims desk</p>
        </div>

        <div className="header-controls">
          <nav className="nav-pills" aria-label="Main navigation">
            <button
              type="button"
              className={`nav-btn${tab === "queue" ? " active" : ""}`}
              onClick={() => {
                setTab("queue");
                setSelectedClaimId(null);
                void loadClaims();
              }}
            >
              Queue
            </button>
            <button
              type="button"
              className={`nav-btn${tab === "instructions" ? " active" : ""}`}
              onClick={() => {
                setTab("instructions");
                setSelectedClaimId(null);
              }}
            >
              Instructions
            </button>
          </nav>

          <button
            type="button"
            className="theme-btn"
            onClick={() => {
              setTheme((current) => (current === "light" ? "dark" : "light"));
            }}
          >
            {theme === "light" ? "Dark mode" : "Light mode"}
          </button>
        </div>
      </header>

      {error ? (
        <div className="banner-error" role="alert">
          {error}
        </div>
      ) : null}

      <main>{renderContent()}</main>
    </div>
  );

  function renderContent() {
    if (loading) {
      return (
        <div className="panel">
          <p className="muted">Loading claims queue.</p>
        </div>
      );
    }
    if (tab === "instructions") {
      return <InstructionsView />;
    }
    if (selectedClaimId) {
      return (
        <ClaimDetailView
          claimId={selectedClaimId}
          onBack={() => {
            setSelectedClaimId(null);
          }}
          onClaimUpdated={() => {
            void loadClaims();
          }}
        />
      );
    }
    return <QueueView claims={claims} onSelectClaim={setSelectedClaimId} />;
  }
}

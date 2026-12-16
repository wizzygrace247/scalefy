import { useEffect, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { ApiError, runScan } from "./lib/api";
import { supabase } from "./lib/supabase";
import type { ScanResponse, ScanSource } from "./types";
import { AuthModal } from "./components/AuthModal";
import { ResultsView } from "./components/ResultsView";
import { ScanView } from "./components/ScanView";
import { ScanningView } from "./components/ScanningView";

type Screen = "scan" | "score" | "fix";
interface RecentScan {
  id: string;
  source: ScanSource;
  data: ScanResponse;
  label: string;
}

function sourceLabel(source: ScanSource): string {
  return source.type === "github"
    ? source.url.replace(/^https?:\/\//, "").replace(/\/$/, "")
    : source.file.name;
}

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [pendingSource, setPendingSource] = useState<ScanSource | null>(null);
  const [screen, setScreen] = useState<Screen>("scan");
  const [scanning, setScanning] = useState(false);
  const [activeSource, setActiveSource] = useState<ScanSource | null>(null);
  const [scanResult, setScanResult] = useState<ScanResponse | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);
  const [quotaExhausted, setQuotaExhausted] = useState(false);
  const [history, setHistory] = useState<RecentScan[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [authNotice, setAuthNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!supabase) return;
    void supabase.auth.getSession()
      .then(({ data }) => setSession(data.session))
      .catch(() => setAuthNotice("Could not restore your sign-in session. Please sign in again."));
    const { data: listener } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession);
    });
    return () => listener.subscription.unsubscribe();
  }, []);

  async function executeScan(source: ScanSource, activeSession: Session | null) {
    if (!activeSession?.access_token) {
      setPendingSource(source);
      setAuthOpen(true);
      return;
    }

    setScanError(null);
    setScanResult(null);
    setActiveSource(source);
    setScanning(true);
    setScreen("scan");
    try {
      const result = await runScan(source, activeSession.access_token);
      setScanResult(result);
      setQuotaExhausted(false);
      setScreen("score");
      setHistory((previous) => [
        {
          id: `${Date.now()}`,
          source,
          data: result,
          label: sourceLabel(source),
        },
        ...previous.filter((item) => item.label !== sourceLabel(source)),
      ].slice(0, 5));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setPendingSource(source);
        setAuthOpen(true);
        setScanError("Your session expired. Sign in again to run the scan.");
      } else if (err instanceof ApiError && err.status === 429) {
        setQuotaExhausted(true);
        setScanError("You've used today's free scans.");
      } else if (err instanceof ApiError && err.status === 400 && source.type === "github") {
        setScanError(`Repository scan failed: ${err.message}`);
      } else {
        setScanError(err instanceof Error
          ? `We couldn't complete the scan. ${err.message} You can retry.`
          : "We couldn't complete the scan. Please retry.");
      }
      setScreen("scan");
    } finally {
      setScanning(false);
    }
  }

  async function handleAuthSuccess() {
    setAuthOpen(false);
    if (!supabase) return;
    try {
      const { data } = await supabase.auth.getSession();
      const freshSession = data.session;
      setSession(freshSession);
      if (pendingSource && freshSession) {
        const next = pendingSource;
        setPendingSource(null);
        await executeScan(next, freshSession);
      }
    } catch {
      setAuthNotice("Sign-in succeeded, but the session could not be loaded. Please try again.");
    }
  }

  async function handleSignOut() {
    if (!supabase) return;
    try {
      await supabase.auth.signOut();
      setSession(null);
    } catch {
      setAuthNotice("Could not sign out. Please try again.");
    }
  }

  function resetToScan() {
    setScreen("scan");
    setScanResult(null);
    setActiveSource(null);
    setScanError(null);
    setNotice(null);
  }

  const scanLabel = activeSource ? sourceLabel(activeSource) : "repository";
  const step = screen === "scan" ? 0 : screen === "score" ? 1 : 2;

  return (
    <main className="app-shell">
      <header className="appbar">
        <div className="appbar-inner">
          <button type="button" className="brand" onClick={resetToScan} aria-label="Scalefy home">
            <svg className="logo-mark" viewBox="0 0 64 64" aria-hidden="true">
              <rect x="2" y="2" width="60" height="60" rx="13" fill="#141310" />
              <rect x="13" y="43" width="16" height="7" rx="2" fill="#f3efe6" />
              <rect x="13" y="33" width="24" height="7" rx="2" fill="#b7e62e" />
              <rect x="13" y="23" width="29" height="7" rx="2" fill="#b7e62e" />
              <path d="M44 19.5 52.5 26.5 44 33.5 46.8 26.5Z" fill="#e8442e" />
              <rect x="47" y="11" width="5" height="5" fill="#b7e62e" />
            </svg>
            <span>scalefy<span className="word-dot" aria-hidden="true" /></span>
          </button>
          <div className="quota-pills">
            <span className="quota-pill"><b>Repository check</b> read-only</span>
            <span className="quota-pill"><b>Source</b> GitHub or .zip</span>
          </div>
          <button type="button" className="upgrade-button" onClick={() => setNotice("Upgrade is not connected to the current backend.")}>
            Upgrade
          </button>
        </div>
      </header>

      <div className="wrap">
        {notice && (
          <div className="notice" role="status">
            <span>{notice}</span>
            <button type="button" onClick={() => setNotice(null)} aria-label="Dismiss notice">Dismiss</button>
          </div>
        )}
        {authNotice && (
          <div className="notice notice-error" role="alert">
            <span>{authNotice}</span>
            <button type="button" onClick={() => setAuthNotice(null)} aria-label="Dismiss notice">Dismiss</button>
          </div>
        )}

        <nav className="stepper" aria-label="Progress">
          {(["Scan", "Score", "Fix"] as const).map((label, index) => (
            <div className="step-group" key={label}>
              {index > 0 && <span className={`step-line ${step >= index ? "done" : ""}`} />}
              <button
                type="button"
                className={`step ${step === index ? "active" : ""} ${step > index ? "done" : ""}`}
                onClick={() => {
                  if (index === 0) resetToScan();
                  if (index === 1 && scanResult) setScreen("score");
                  if (index === 2 && scanResult) setScreen("fix");
                }}
                disabled={index > 0 && !scanResult}
                aria-current={step === index ? "step" : undefined}
              >
                <span className="step-number">{step > index ? "✓" : `0${index + 1}`}</span>
                <span className="step-label">{label}</span>
              </button>
            </div>
          ))}
        </nav>

        {scanning ? (
          <ScanningView label={scanLabel} />
        ) : screen === "score" && scanResult && activeSource && session?.access_token ? (
          <ResultsView
            data={scanResult}
            source={activeSource}
            accessToken={session.access_token}
            onAuthExpired={() => setAuthOpen(true)}
            onNewScan={resetToScan}
            onRunAgain={() => {
              if (activeSource) void executeScan(activeSource, session);
            }}
            onOpenFix={() => setScreen("fix")}
            onCloseFix={() => setScreen("score")}
          />
        ) : screen === "fix" && scanResult && activeSource && session?.access_token ? (
          <ResultsView
            data={scanResult}
            source={activeSource}
            accessToken={session.access_token}
            onAuthExpired={() => setAuthOpen(true)}
            onNewScan={resetToScan}
            onRunAgain={() => {
              if (activeSource) void executeScan(activeSource, session);
            }}
            onOpenFix={() => setScreen("fix")}
            onCloseFix={() => setScreen("score")}
            initialScreen="fix"
          />
        ) : (
          <ScanView
            onSubmit={(source) => void executeScan(source, session)}
            error={scanError}
            history={history}
            onOpenRecent={(entry) => {
              setActiveSource(entry.source);
              setScanResult(entry.data);
              setScreen("score");
            }}
            onSignIn={() => setAuthOpen(true)}
            onUpgrade={() => setNotice("Upgrade is not connected to the current backend.")}
            signedInAs={session?.user.email ?? null}
            onSignOut={() => void handleSignOut()}
            quotaExhausted={quotaExhausted}
          />
        )}
      </div>

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onSuccess={() => void handleAuthSuccess()}
      />
    </main>
  );
}

export default App;

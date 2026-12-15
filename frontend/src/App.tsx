import { useEffect, useState } from "react";
import type { Session } from "@supabase/supabase-js";
import { ApiError, runScan } from "./lib/api";
import { supabase } from "./lib/supabase";
import type { ScanResponse, ScanSource } from "./types";
import { AuthModal } from "./components/AuthModal";
import { ResultsView } from "./components/ResultsView";
import { ScanView } from "./components/ScanView";
import { ScanningView } from "./components/ScanningView";

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [authOpen, setAuthOpen] = useState(false);
  const [pendingSource, setPendingSource] = useState<ScanSource | null>(null);

  const [scanning, setScanning] = useState(false);
  const [activeSource, setActiveSource] = useState<ScanSource | null>(null);
  const [scanResult, setScanResult] = useState<ScanResponse | null>(null);
  const [scanError, setScanError] = useState<string | null>(null);

  useEffect(() => {
    if (!supabase) return;
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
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
    setActiveSource(source);
    setScanning(true);

    try {
      const result = await runScan(source, activeSession.access_token);
      setScanResult(result);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setPendingSource(source);
        setAuthOpen(true);
        setScanError("Your session expired. Sign in again to run the scan.");
      } else {
        setScanError(err instanceof Error ? err.message : "Scan failed.");
      }
      setScanResult(null);
    } finally {
      setScanning(false);
    }
  }

  async function handleAuthSuccess() {
    setAuthOpen(false);
    if (!supabase) return;
    const { data } = await supabase.auth.getSession();
    const freshSession = data.session;
    setSession(freshSession);
    if (pendingSource && freshSession) {
      const next = pendingSource;
      setPendingSource(null);
      void executeScan(next, freshSession);
    }
  }

  async function handleSignOut() {
    if (supabase) await supabase.auth.signOut();
    setSession(null);
  }

  function handleReset() {
    setScanResult(null);
    setActiveSource(null);
    setScanError(null);
  }

  const scanningLabel =
    activeSource?.type === "github"
      ? activeSource.url.replace(/^https?:\/\//, "")
      : activeSource?.file.name ?? "repository";

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100">
      <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
        {/* Whisper-quiet Header */}
        <header className="mb-8 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={handleReset}
            className="flex items-center gap-2 text-left"
          >
            <span className="h-2.5 w-2.5 rounded-full bg-indigo-500" />
            <span className="text-base font-semibold tracking-tight text-zinc-100">scalefy</span>
          </button>

          <div className="flex items-center gap-4 text-xs text-zinc-400">
            {scanResult && !scanning && (
              <button
                type="button"
                onClick={handleReset}
                className="transition hover:text-zinc-100"
              >
                New scan
              </button>
            )}
            {session?.user ? (
              <div className="flex items-center gap-3">
                <span className="hidden text-zinc-500 sm:inline">{session.user.email}</span>
                <button
                  type="button"
                  onClick={handleSignOut}
                  className="transition hover:text-zinc-100"
                >
                  Sign out
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setAuthOpen(true)}
                className="rounded-lg border border-zinc-800 px-3 py-1.5 text-zinc-200 transition hover:border-zinc-700"
              >
                Sign in
              </button>
            )}
          </div>
        </header>

        {/* Main Flow */}
        {scanning ? (
          <ScanningView label={scanningLabel} />
        ) : scanResult && activeSource && session?.access_token ? (
          <ResultsView
            data={scanResult}
            source={activeSource}
            accessToken={session.access_token}
            onAuthExpired={() => setAuthOpen(true)}
          />
        ) : (
          <ScanView
            onSubmit={(source) => void executeScan(source, session)}
            error={scanError}
          />
        )}
      </div>

      <AuthModal
        open={authOpen}
        onClose={() => setAuthOpen(false)}
        onSuccess={() => void handleAuthSuccess()}
      />
    </div>
  );
}

export default App;

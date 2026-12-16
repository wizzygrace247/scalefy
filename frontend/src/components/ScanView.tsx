import { useRef, useState, type DragEvent, type FormEvent, type KeyboardEvent } from "react";
import type { ScanResponse, ScanSource } from "../types";

interface RecentScan {
  id: string;
  source: ScanSource;
  data: ScanResponse;
  label: string;
}

interface ScanViewProps {
  onSubmit: (source: ScanSource) => void;
  error: string | null;
  history: RecentScan[];
  onOpenRecent: (entry: RecentScan) => void;
  onSignIn: () => void;
  onUpgrade: () => void;
  signedInAs: string | null;
  onSignOut: () => void;
  quotaExhausted: boolean;
}

const MAX_ZIP_SIZE = 100 * 1024 * 1024;

export function ScanView({
  onSubmit,
  error,
  history,
  onOpenRecent,
  onSignIn,
  onUpgrade,
  signedInAs,
  onSignOut,
  quotaExhausted,
}: ScanViewProps) {
  const [mode, setMode] = useState<"github" | "zip">("github");
  const [githubUrl, setGithubUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [zipError, setZipError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  function setFile(file: File | undefined) {
    if (!file) return;
    if (!/\.zip$/i.test(file.name)) {
      setZipFile(null);
      setZipError("That file is not a .zip. Choose a project zip and try again.");
      return;
    }
    if (file.size > MAX_ZIP_SIZE) {
      setZipFile(null);
      setZipError("That .zip is over 100 MB. Remove node_modules and try again.");
      return;
    }
    setZipError(null);
    setZipFile(file);
  }

  function submitCurrentScan() {
    if (mode === "github") {
      const url = githubUrl.trim();
      if (url) onSubmit({ type: "github", url });
    } else if (zipFile) {
      onSubmit({ type: "zip", file: zipFile });
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    submitCurrentScan();
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    setFile(event.dataTransfer.files?.[0]);
  }

  function handleDropzoneKey(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      fileInputRef.current?.click();
    }
  }

  return (
    <section className="card scan-card">
      <div className="card-head">
        <span className="eyebrow"><span className="eyebrow-square" />01 — Scan</span>
        <span className="eyebrow">Readiness check</span>
      </div>
      <div className="scan-heading">
        <h1>Will it survive <span className="marker">launch day?</span></h1>
        <p className="subcopy">
          Paste a GitHub repo or drop a <code>.zip</code>. scalefy finds the scaling limits and launch
          risks vibe-coded apps hit first — then writes the fix prompt for your AI coding tool.
        </p>
      </div>

      <div className="scan-toolbar" aria-label="Account">
        {signedInAs ? (
          <>
            <span className="account-label">{signedInAs}</span>
            <button type="button" className="text-button" onClick={onSignOut}>Sign out</button>
          </>
        ) : (
          <button type="button" className="text-button" onClick={onSignIn}>Sign in</button>
        )}
      </div>

      <div className="segmented" role="tablist" aria-label="Input method">
        <button id="github-input-tab" type="button" role="tab" aria-controls="github-input-panel" aria-selected={mode === "github"} className={mode === "github" ? "selected" : ""} onClick={() => setMode("github")}>
          GitHub repo
        </button>
        <button id="zip-input-tab" type="button" role="tab" aria-controls="zip-input-panel" aria-selected={mode === "zip"} className={mode === "zip" ? "selected" : ""} onClick={() => setMode("zip")}>
          Upload .zip
        </button>
      </div>

      <form onSubmit={handleSubmit}>
        {mode === "github" ? (
          <div id="github-input-panel" role="tabpanel" aria-labelledby="github-input-tab" className="url-row">
            <label className="url-field">
                  <span aria-hidden="true" className="url-glyph">&gt;_</span>
              <input
                type="text"
                value={githubUrl}
                onChange={(event) => setGithubUrl(event.target.value)}
                placeholder="github.com/you/your-app"
                aria-label="GitHub repository URL"
                spellCheck={false}
                autoComplete="url"
              />
            </label>
            {quotaExhausted ? (
              <button type="button" className="primary-button" onClick={onUpgrade}>Upgrade</button>
            ) : (
              <button type="submit" className="primary-button" disabled={!githubUrl.trim()}>Run check →</button>
            )}
          </div>
        ) : (
          <div id="zip-input-panel" role="tabpanel" aria-labelledby="zip-input-tab" className="zip-input-group">
            <input
              ref={fileInputRef}
              type="file"
              accept=".zip,application/zip"
              className="sr-only"
              aria-label="Choose a project zip"
              onChange={(event) => setFile(event.target.files?.[0])}
            />
            <div
              className={`dropzone ${dragging ? "dragging" : ""}`}
              role="button"
              tabIndex={0}
              aria-label="Upload a project zip, up to 100 megabytes"
              onClick={() => fileInputRef.current?.click()}
              onKeyDown={handleDropzoneKey}
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
            >
              <strong>{zipFile ? "Project zip selected" : "Drop your project .zip here"}</strong>
              <span>{zipFile ? `${zipFile.name} · ${(zipFile.size / 1024 / 1024).toFixed(1)} MB` : "or click to browse · up to 100 MB · node_modules ignored"}</span>
            </div>
            {quotaExhausted ? (
              <button type="button" className="primary-button zip-run" onClick={onUpgrade}>Upgrade</button>
            ) : (
              <button type="submit" className="primary-button zip-run" disabled={!zipFile}>Run check →</button>
            )}
          </div>
        )}
      </form>

      {(zipError || error) && (
        <div className="inline-error" role="alert">
          <span>{quotaExhausted ? "You've used today's free scans." : zipError ?? error}</span>
          {error && !quotaExhausted && <button type="button" className="retry-button" onClick={submitCurrentScan}>Retry</button>}
        </div>
      )}

      <div className="trust-row" aria-label="Scan details">
        <span>Read-only access</span>
        <span>Code is never stored</span>
        <span>Results in ~40 seconds</span>
      </div>

      <section className="recent-scans" aria-labelledby="recent-heading">
        <h2 id="recent-heading">Recent scans <span>(this session)</span></h2>
        {history.length ? history.map((entry) => {
          const score = entry.data.scalability.score;
          const tone = score < 50 ? "bad" : score < 75 ? "mid" : "good";
          return (
            <button type="button" className="recent-row" key={entry.id} onClick={() => onOpenRecent(entry)}>
              <span className="recent-name">{entry.label}</span>
              <span className={`score-chip ${tone}`}>{score}</span>
            </button>
          );
        }) : (
          <p className="empty-recent">No scans yet — your first check takes ~40 seconds.</p>
        )}
      </section>
    </section>
  );
}

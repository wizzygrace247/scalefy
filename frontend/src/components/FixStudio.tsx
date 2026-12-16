import { useEffect, useState } from "react";
import { ApiError, applyFindingFix } from "../lib/api";
import type { ApplyFixResponse, ScanSource, UIFinding } from "../types";

interface FixStudioProps {
  finding: UIFinding;
  source: ScanSource;
  accessToken: string;
  patchCache: Record<string, ApplyFixResponse>;
  onPatchGenerated: (findingId: string, patch: ApplyFixResponse) => void;
  onAuthExpired: () => void;
  onBack: () => void;
  onMarkFixed: () => void;
  onPrevious: () => void;
  onNext: () => void;
  issueIndex: number;
  issueCount: number;
  isFixed: boolean;
}

export function FixStudio({
  finding,
  source,
  accessToken,
  patchCache,
  onPatchGenerated,
  onAuthExpired,
  onBack,
  onMarkFixed,
  onPrevious,
  onNext,
  issueIndex,
  issueCount,
  isFixed,
}: FixStudioProps) {
  const [activeTab, setActiveTab] = useState<"prompt" | "patch">("prompt");
  const [copied, setCopied] = useState(false);
  const [patching, setPatching] = useState(false);
  const [patchError, setPatchError] = useState<string | null>(null);
  const patch = patchCache[finding.id];
  const isBlocker = finding.severity === "high";
  const prompt = finding.fix_prompt;
  const diffLines = patch?.diff ? patch.diff.split("\n") : [];

  useEffect(() => {
    setActiveTab("prompt");
    setPatchError(null);
    setCopied(false);
  }, [finding.id]);

  async function copyPrompt() {
    if (!prompt) return;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(prompt);
      } else {
        const area = document.createElement("textarea");
        area.value = prompt;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        const copiedSuccessfully = document.execCommand("copy");
        area.remove();
        if (!copiedSuccessfully) throw new Error("Clipboard access was denied.");
      }
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch (error) {
      setPatchError(error instanceof Error ? `Could not copy the prompt: ${error.message}` : "Could not copy the prompt.");
    }
  }

  async function generatePatch() {
    if (patch || patching) return;
    setPatching(true);
    setPatchError(null);
    try {
      const result = await applyFindingFix(source, finding, accessToken);
      onPatchGenerated(finding.id, result);
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) {
        onAuthExpired();
      } else {
        setPatchError(error instanceof Error ? error.message : "Could not generate the patch. Please retry.");
      }
    } finally {
      setPatching(false);
    }
  }

  function chooseTab(tab: "prompt" | "patch") {
    setActiveTab(tab);
    if (tab === "patch" && !patch && !patchError) void generatePatch();
  }

  return (
    <div className="fix-content">
      <button type="button" className="back-button" onClick={onBack}>← Back to score</button>
      <div className="fix-title-row">
        <div className="fix-title-copy">
          <h1>{finding.title}</h1>
          <p className="fix-file">{finding.file}:{finding.line}</p>
        </div>
        <span className={`severity-chip ${isBlocker ? "blocker" : "warning"}`}>{isBlocker ? "Blocker" : "Warning"}</span>
      </div>
      <div className="fix-chips">
        <span className="fix-chip"><b>{finding.severity}</b> severity</span>
        <span className="fix-chip">{finding.category === "scalability" ? "Scalability check" : "Risk flag check"}</span>
      </div>

      <section className="explanation-card">
        <h2>Finding details</h2>
        <p>{finding.message}</p>
      </section>
      <p className="backend-limitation">
        The current API does not include separate scale-impact details, score gains, or effort estimates for this finding.
      </p>

      <div className="fix-tabs" role="tablist" aria-label="Fix method">
        <button id="prompt-tab" type="button" role="tab" aria-controls="prompt-panel" aria-selected={activeTab === "prompt"} className={activeTab === "prompt" ? "selected" : ""} onClick={() => chooseTab("prompt")}>
          AI fix prompt
        </button>
        <button id="patch-tab" type="button" role="tab" aria-controls="patch-panel" aria-selected={activeTab === "patch"} className={activeTab === "patch" ? "selected" : ""} onClick={() => chooseTab("patch")}>
          Auto-patch
        </button>
      </div>

      {activeTab === "prompt" ? (
        <section id="prompt-panel" aria-labelledby="prompt-tab" className="prompt-card" role="tabpanel">
          <div className="prompt-header">
            <span>Paste into Cursor, Lovable, or Claude</span>
            <button type="button" className={`copy-button ${copied ? "copied" : ""}`} onClick={() => void copyPrompt()} disabled={!prompt}>
              {copied ? "Copied ✓" : "Copy prompt"}
            </button>
          </div>
          {prompt
            ? <p className="prompt-text">{prompt}</p>
            : <p className="prompt-unavailable">No AI fix prompt was returned for this finding.</p>}
          <span className="sr-only" aria-live="polite">{copied ? "Prompt copied to clipboard." : ""}</span>
        </section>
      ) : (
        <section id="patch-panel" aria-labelledby="patch-tab" className="patch-panel" role="tabpanel">
          <p className="patch-note">
            Generated patch — review before merging. The current backend uses the daily usage limit for patches; it does not expose a separate patch-credit balance.
          </p>
          {patching ? (
            <div className="patch-state" role="status"><span className="spinner" />Generating code patch…</div>
          ) : patch ? (
            <div className="diff-card" aria-label="Generated code patch">
              <div className="diff-file">{patch.file}</div>
              <div className="diff-lines">
                {diffLines.map((line, index) => {
                  const added = line.startsWith("+") && !line.startsWith("+++");
                  const removed = line.startsWith("-") && !line.startsWith("---");
                  return <div key={`${index}-${line}`} className={added ? "diff-add" : removed ? "diff-remove" : "diff-context"}>{line || " "}</div>;
                })}
                {!diffLines.length && <div className="diff-context">No changes detected in diff.</div>}
              </div>
            </div>
          ) : (
            <div className="patch-state">
              <p>{patchError ?? "Generate a patch for this finding. The backend charges its current usage counter only after success."}</p>
              <button type="button" className="primary-button patch-generate" onClick={() => void generatePatch()} disabled={patching}>
                {patchError ? "Retry patch" : "Generate patch"}
              </button>
            </div>
          )}
        </section>
      )}
      {patchError && activeTab === "prompt" && <p className="inline-error" role="alert">{patchError}</p>}

      <div className="fix-actions">
        <button type="button" className="secondary-button mark-fixed" onClick={() => {
          onMarkFixed();
          onBack();
        }} disabled={isFixed}>
          {isFixed ? "✓ Marked fixed" : "Mark as fixed"}
        </button>
        <span className="fixed-session-note">Status is kept for this page session only.</span>
      </div>
      <footer className="fix-footer">
        <button type="button" className="secondary-button" onClick={onPrevious} disabled={issueIndex <= 0}>← Previous</button>
        <span className="issue-position">Issue {issueIndex + 1} of {issueCount}</span>
        <button type="button" className="primary-button" onClick={onNext}>
          {issueIndex >= issueCount - 1 ? "Back to score" : "Next issue →"}
        </button>
      </footer>
    </div>
  );
}

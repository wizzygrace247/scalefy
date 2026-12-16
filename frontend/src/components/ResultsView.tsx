import { useEffect, useMemo, useState } from "react";
import { normalizeFindings } from "../lib/api";
import type { ApplyFixResponse, ScanResponse, ScanSource, UIFinding } from "../types";
import { FixStudio } from "./FixStudio";

interface ResultsViewProps {
  data: ScanResponse;
  source: ScanSource;
  accessToken: string;
  onAuthExpired: () => void;
  onNewScan: () => void;
  onRunAgain: () => void;
  onOpenFix: () => void;
  onCloseFix: () => void;
  initialScreen?: "score" | "fix";
}

function scoreBand(score: number): "bad" | "mid" | "good" {
  if (score < 50) return "bad";
  if (score < 75) return "mid";
  return "good";
}

function ScoreMeter({ score }: { score: number }) {
  const [shownScore, setShownScore] = useState(() =>
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ? score : 0,
  );

  useEffect(() => {
    const preference = window.matchMedia("(prefers-reduced-motion: reduce)");
    if (preference.matches) {
      setShownScore(score);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const progress = Math.min((now - start) / 900, 1);
      setShownScore(Math.round(score * progress));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [score]);

  const band = scoreBand(score);
  return (
    <div className="score-meter" role="img" aria-label={`Readiness score ${score} out of 100`}>
      <div className="eyebrow">Readiness score</div>
      <div className="score-num"><strong>{shownScore}</strong><span>/ 100</span></div>
      <div className="meter" aria-hidden="true">
        {Array.from({ length: 20 }, (_, index) => (
          <i className={index < Math.round(score / 5) ? `on-${band}` : ""} key={index} />
        ))}
      </div>
      <div className="meter-ticks" aria-hidden="true"><span>0</span><span>50</span><span>100</span></div>
    </div>
  );
}

export function ResultsView({
  data,
  source,
  accessToken,
  onAuthExpired,
  onNewScan,
  onRunAgain,
  onOpenFix,
  onCloseFix,
  initialScreen = "score",
}: ResultsViewProps) {
  const findings = useMemo(() => normalizeFindings(data), [data]);
  const [selectedId, setSelectedId] = useState<string | null>(() => findings[0]?.id ?? null);
  const [fixedIds, setFixedIds] = useState<Set<string>>(() => new Set());
  const [patchCache, setPatchCache] = useState<Record<string, ApplyFixResponse>>({});
  const [showAllWarnings, setShowAllWarnings] = useState(false);
  const selected = findings.find((finding) => finding.id === selectedId) ?? findings[0] ?? null;
  const blockers = findings.filter((finding) => finding.severity === "high");
  const warnings = findings.filter((finding) => finding.severity !== "high");
  const score = data.scalability.score;
  const band = scoreBand(score);
  const verdict = score < 50 ? "Not launch-ready yet" : score < 75 ? "Close — a few fixes away" : "Ready to ship";
  const repoLabel = source.type === "github"
    ? source.url.replace(/^https?:\/\//, "").split("/").slice(-2).join("/")
    : source.file.name;
  const warningsToShow = warnings.length > 10 && !showAllWarnings ? warnings.slice(0, 10) : warnings;
  const scoreScreen = initialScreen === "score";

  useEffect(() => {
    if (findings.length && !findings.some((finding) => finding.id === selectedId)) {
      setSelectedId(findings[0].id);
    }
  }, [findings, selectedId]);

  function openIssue(id: string) {
    setSelectedId(id);
    onOpenFix();
  }

  function markFixed(id: string) {
    setFixedIds((previous) => new Set(previous).add(id));
  }

  function changeIssue(delta: number) {
    if (!selected || !findings.length) return;
    const currentIndex = findings.findIndex((finding) => finding.id === selected.id);
    const nextIndex = currentIndex + delta;
    if (nextIndex >= 0 && nextIndex < findings.length) setSelectedId(findings[nextIndex].id);
    else if (delta > 0) onCloseFix();
  }

  if (!scoreScreen && selected) {
    return (
      <section className="card fix-screen">
        <div className="card-head">
          <span className="eyebrow"><span className="eyebrow-square" />03 — Fix</span>
          <span className="eyebrow">Fix sheet</span>
        </div>
        <FixStudio
          finding={selected}
          source={source}
          accessToken={accessToken}
          patchCache={patchCache}
          onPatchGenerated={(id, patch) => setPatchCache((previous) => ({ ...previous, [id]: patch }))}
          onAuthExpired={onAuthExpired}
          onBack={onCloseFix}
          onMarkFixed={() => markFixed(selected.id)}
          onPrevious={() => changeIssue(-1)}
          onNext={() => changeIssue(1)}
          issueIndex={findings.findIndex((finding) => finding.id === selected.id)}
          issueCount={findings.length}
          isFixed={fixedIds.has(selected.id)}
        />
      </section>
    );
  }

  return (
    <section className="card score-screen">
      <div className="card-head">
        <span className="eyebrow"><span className="eyebrow-square" />02 — Score</span>
        <span className="eyebrow">Readiness report</span>
      </div>
      <div className="score-head">
        <ScoreMeter score={score} />
        <div className="verdict">
          <div className="score-actions">
            <button type="button" className="text-button" onClick={onNewScan}>New scan</button>
            <button type="button" className="text-button" onClick={onRunAgain}>Run again</button>
          </div>
          <span className={`stamp ${band}`}>{verdict}</span>
          <p>
            <span className="repo">{repoLabel}</span> scored {score}/100 on Scalefy's scalability
            checks. Review the findings below before launch.
          </p>
          <p className="data-note">The report analyzed {data.file_count} files and found {findings.length} issue{findings.length === 1 ? "" : "s"}.</p>
        </div>
      </div>

      <div className="engine-summary" aria-label="Scan engines">
        <div className="engine-status">
          <span className="engine-status-icon" aria-hidden="true">✓</span>
          <span><strong>Scalability engine</strong><small>{data.scalability.findings.length} finding{data.scalability.findings.length === 1 ? "" : "s"}</small></span>
        </div>
        <div className="engine-status">
          <span className="engine-status-icon" aria-hidden="true">✓</span>
          <span><strong>Risk flags engine</strong><small>{data.risk_flags.summary.total_findings} finding{data.risk_flags.summary.total_findings === 1 ? "" : "s"}</small></span>
        </div>
      </div>

      {blockers.length > 0 && (
        <IssueGroup
          title="Blockers — fix before launch"
          severity="blockers"
          items={blockers}
          totalCount={blockers.length}
          fixedIds={fixedIds}
          onOpen={openIssue}
        />
      )}
      {warnings.length > 0 && (
        <IssueGroup
          title="Warnings — fix soon after"
          severity="warnings"
          items={warningsToShow}
          totalCount={warnings.length}
          fixedIds={fixedIds}
          onOpen={openIssue}
        />
      )}
      {warnings.length > 10 && (
        <button type="button" className="show-warnings" onClick={() => setShowAllWarnings((show) => !show)}>
          {showAllWarnings ? "Show fewer warnings" : "Show all warnings"}
        </button>
      )}
      {findings.length === 0 && (
        <div className="empty-findings">No findings were returned for this scan.</div>
      )}
      {fixedIds.size > 0 && (
        <p className="local-status-note" role="status">
          {fixedIds.size} issue{fixedIds.size === 1 ? "" : "s"} marked fixed in this page session. The current backend does not persist issue status.
        </p>
      )}
    </section>
  );
}

function IssueGroup({
  title,
  severity,
  items,
  totalCount,
  fixedIds,
  onOpen,
}: {
  title: string;
  severity: "blockers" | "warnings";
  items: UIFinding[];
  totalCount: number;
  fixedIds: Set<string>;
  onOpen: (id: string) => void;
}) {
  return (
    <section className={`issue-group ${severity}`}>
      <h2 className={`group-title ${severity}`}>
        {title}<span className="count-chip">{totalCount}</span>
      </h2>
      <div className="issue-list">
        {items.map((finding, index) => {
          const fixed = fixedIds.has(finding.id);
          const isBlocker = finding.severity === "high";
          return (
            <button
              type="button"
              className={`issue-row ${fixed ? "fixed" : ""}`}
              key={finding.id}
              onClick={() => onOpen(finding.id)}
              aria-label={`Fix: ${finding.title}`}
            >
              <span className="issue-index">{String(index + 1).padStart(2, "0")}</span>
              <span className={`severity-chip ${isBlocker ? "blocker" : "warning"}`}>{isBlocker ? "Blocker" : "Warning"}</span>
              <span className="issue-body">
                <strong className="issue-title">{finding.title}{fixed && <span className="fixed-check"> ✓ Fixed</span>}</strong>
                <span className="issue-impact">{finding.message}</span>
                <span className="issue-file">{finding.file}:{finding.line}</span>
              </span>
              <span className="issue-chevron" aria-hidden="true">›</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

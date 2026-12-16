import { useEffect, useState } from "react";

const STEPS = [
  "Fetching repository",
  "Mapping your stack",
  "Checking API & traffic limits",
  "Inspecting database queries",
  "Reviewing auth & sessions",
  "Scoring launch readiness",
];

interface ScanningViewProps {
  label: string;
}

export function ScanningView({ label }: ScanningViewProps) {
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setActiveIndex((index) => Math.min(index + 1, STEPS.length - 1));
    }, 5000);
    return () => window.clearInterval(timer);
  }, []);

  const progress = Math.min(86, Math.round(((activeIndex + 1) / STEPS.length) * 100));

  return (
    <section className="card scanning-card" aria-live="polite">
      <div className="scanning-heading">
        <div>
          <h1>Checking your project…</h1>
          <p className="mono scanning-label">{label}</p>
        </div>
        <span className="scanning-indicator" aria-hidden="true" />
      </div>
      <div className="scan-progress" role="progressbar" aria-label="Scan progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}>
        {STEPS.map((item, index) => <i className={index <= activeIndex ? "on" : ""} key={item} />)}
      </div>
      <ul className="scan-checklist">
        {STEPS.map((item, index) => {
          const done = index < activeIndex;
          const running = index === activeIndex;
          return (
            <li className={done ? "complete" : running ? "running" : ""} key={item}>
              <span className="check-icon" aria-hidden="true">{done ? "✓" : running ? "·" : " "}</span>
              <span>{item}</span>
            </li>
          );
        })}
      </ul>
      <p className="scan-wait-note">The current API returns results when the scan finishes. This screen stays open until then.</p>
    </section>
  );
}

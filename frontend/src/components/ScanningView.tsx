import { useEffect, useState } from "react";

const STEPS = [
  "Fetching source into sandbox…",
  "Mapping supported files…",
  "Running scalability & risk checks…",
  "Writing AI fix prompts…",
];

interface ScanningViewProps {
  label: string;
}

export function ScanningView({ label }: ScanningViewProps) {
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => {
      setStepIndex((prev) => (prev < STEPS.length - 1 ? prev + 1 : prev));
    }, 1400);
    return () => clearInterval(timer);
  }, []);

  const progress = Math.min(95, (stepIndex + 1) * 23);

  return (
    <section className="py-16 sm:py-24">
      <div className="mx-auto max-w-md space-y-4 rounded-2xl border border-zinc-800 bg-zinc-900/70 p-6">
        <div className="flex items-center justify-between gap-3">
          <span className="text-sm font-semibold text-zinc-100">Checking codebase…</span>
          <span className="truncate font-mono text-xs text-zinc-500">{label}</span>
        </div>

        <div className="h-1.5 w-full overflow-hidden rounded-full bg-zinc-950">
          <div
            className="h-full rounded-full bg-indigo-500 transition-all duration-500"
            style={{ width: `${progress}%` }}
          />
        </div>

        <p className="text-xs text-zinc-400">{STEPS[stepIndex]}</p>
      </div>
    </section>
  );
}

import { useMemo, useState } from "react";
import { normalizeFindings } from "../lib/api";
import type { ApplyFixResponse, FindingCategory, ScanResponse, ScanSource } from "../types";
import { FixStudio } from "./FixStudio";

interface ResultsViewProps {
  data: ScanResponse;
  source: ScanSource;
  accessToken: string;
  onAuthExpired: () => void;
}

export function ResultsView({ data, source, accessToken, onAuthExpired }: ResultsViewProps) {
  const findings = useMemo(() => normalizeFindings(data), [data]);
  const [category, setCategory] = useState<"all" | FindingCategory>("all");
  const [selectedId, setSelectedId] = useState<string | null>(() => findings[0]?.id ?? null);
  const [mobileShowDetail, setMobileShowDetail] = useState(false);
  const [patchCache, setPatchCache] = useState<Record<string, ApplyFixResponse>>({});

  const visibleFindings = useMemo(
    () => findings.filter((f) => category === "all" || f.category === category),
    [findings, category],
  );

  const selected =
    visibleFindings.find((f) => f.id === selectedId) ?? visibleFindings[0] ?? null;

  const sourceLabel = source.type === "github" ? source.url.replace(/^https?:\/\//, "") : source.file.name;
  const highCount = findings.filter((f) => f.severity === "high").length;
  const otherCount = findings.length - highCount;

  const score = data.scalability.score;
  const verdictText =
    data.file_count === 0
      ? "No supported source files found"
      : findings.length === 0
        ? "Ready to ship · No issues found"
        : `${highCount} high · ${otherCount} other`;

  const verdictColor =
    data.file_count === 0
      ? "text-amber-400"
      : findings.length === 0
        ? "text-emerald-400"
        : highCount > 0
          ? "text-rose-400"
          : "text-amber-400";

  return (
    <section className="space-y-6">
      {/* Minimal Score Header */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-zinc-800/80 pb-5">
        <div className="space-y-1">
          <div className="font-mono text-xs text-zinc-500">
            {sourceLabel} · {data.file_count} files
          </div>
          <div className="flex items-baseline gap-2.5">
            <span className="text-4xl font-bold tracking-tight tabular-nums text-zinc-100">
              {data.file_count === 0 ? "—" : score}
            </span>
            {data.file_count > 0 && <span className="text-sm text-zinc-500">/ 100</span>}
            <span className={`text-xs font-medium ${verdictColor}`}>{verdictText}</span>
          </div>
        </div>

        <div className="flex items-center gap-1.5 text-xs">
          {(
            [
              ["all", "All"],
              ["scalability", "Scalability"],
              ["risk_flags", "Risk Flags"],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => {
                setCategory(key);
                setMobileShowDetail(false);
              }}
              className={`rounded-lg px-2.5 py-1 transition ${
                category === key
                  ? "border border-zinc-700 bg-zinc-900 font-medium text-zinc-100"
                  : "text-zinc-500 hover:text-zinc-300"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {data.file_count === 0 ? (
        <div className="rounded-2xl border border-zinc-800 bg-zinc-900/50 p-8 text-center text-sm text-zinc-400">
          No supported source files (Python, JS/TS, Go, Rust, PHP, Ruby, Java, Kotlin, C#) were found.
        </div>
      ) : findings.length === 0 ? (
        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/5 p-8 text-center text-sm text-emerald-300">
          Clean scan—no scalability bottlenecks or risk flags detected.
        </div>
      ) : (
        <div className="grid grid-cols-1 items-start gap-6 md:grid-cols-12">
          {/* Left: Airy Findings List */}
          <div
            className={`divide-y divide-zinc-800/70 overflow-hidden rounded-2xl border border-zinc-800 bg-zinc-900/50 md:col-span-5 ${
              mobileShowDetail ? "hidden md:block" : "block"
            }`}
          >
            {visibleFindings.length === 0 ? (
              <div className="p-6 text-center text-xs text-zinc-500">
                No issues in this category.
              </div>
            ) : (
              visibleFindings.map((f) => {
                const isSelected = selected?.id === f.id;
                const dotColor =
                  f.severity === "high"
                    ? "bg-rose-400"
                    : f.severity === "medium"
                      ? "bg-amber-400"
                      : "bg-zinc-500";
                return (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => {
                      setSelectedId(f.id);
                      setMobileShowDetail(true);
                    }}
                    className={`flex w-full items-center justify-between gap-3 px-4 py-3.5 text-left transition hover:bg-zinc-900 ${
                      isSelected ? "md:bg-zinc-900" : ""
                    }`}
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex items-center gap-2">
                        <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dotColor}`} />
                        <span className="truncate text-sm font-medium text-zinc-100">{f.title}</span>
                      </div>
                      <div className="truncate pl-3.5 font-mono text-xs text-zinc-500">
                        {f.file}:{f.line}
                      </div>
                    </div>
                    <span className="shrink-0 text-xs text-zinc-500">Fix →</span>
                  </button>
                );
              })
            )}
          </div>

          {/* Right: Focused Fix View */}
          <div
            className={`rounded-2xl border border-zinc-800 bg-zinc-900/50 p-5 md:col-span-7 ${
              mobileShowDetail ? "block" : "hidden md:block"
            }`}
          >
            <button
              type="button"
              onClick={() => setMobileShowDetail(false)}
              className="mb-4 text-xs font-medium text-zinc-400 hover:text-zinc-100 md:hidden"
            >
              ← All findings
            </button>
            <FixStudio
              key={selected?.id ?? "empty"}
              finding={selected}
              source={source}
              accessToken={accessToken}
              patchCache={patchCache}
              onPatchGenerated={(id, patch) =>
                setPatchCache((prev) => ({ ...prev, [id]: patch }))
              }
              onAuthExpired={onAuthExpired}
            />
          </div>
        </div>
      )}
    </section>
  );
}

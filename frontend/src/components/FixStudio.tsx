import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";
import { applyFindingFix, ApiError } from "../lib/api";
import type { ApplyFixResponse, ScanSource, UIFinding } from "../types";

interface FixStudioProps {
  finding: UIFinding | null;
  source: ScanSource;
  accessToken: string;
  patchCache: Record<string, ApplyFixResponse>;
  onPatchGenerated: (findingId: string, patch: ApplyFixResponse) => void;
  onAuthExpired: () => void;
}

export function FixStudio({
  finding,
  source,
  accessToken,
  patchCache,
  onPatchGenerated,
  onAuthExpired,
}: FixStudioProps) {
  const [copiedPrompt, setCopiedPrompt] = useState(false);
  const [copiedFile, setCopiedFile] = useState(false);
  const [patching, setPatching] = useState(false);
  const [patchError, setPatchError] = useState<string | null>(null);

  if (!finding) {
    return (
      <div className="py-12 text-center text-xs text-zinc-500">
        Select an issue to view its fix prompt and patch options.
      </div>
    );
  }

  const patch = patchCache[finding.id];
  const promptText =
    finding.fix_prompt ??
    `Fix ${finding.rule} in ${finding.file} at line ${finding.line}: ${finding.message}`;

  async function handleCopyPrompt() {
    await navigator.clipboard.writeText(promptText);
    setCopiedPrompt(true);
    setTimeout(() => setCopiedPrompt(false), 1400);
  }

  async function handleGeneratePatch() {
    if (!finding) return;
    setPatching(true);
    setPatchError(null);
    try {
      const result = await applyFindingFix(source, finding, accessToken);
      onPatchGenerated(finding.id, result);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onAuthExpired();
        return;
      }
      setPatchError(err instanceof Error ? err.message : "Could not generate patch.");
    } finally {
      setPatching(false);
    }
  }

  async function handleCopyFile() {
    if (!patch) return;
    await navigator.clipboard.writeText(patch.content);
    setCopiedFile(true);
    setTimeout(() => setCopiedFile(false), 1400);
  }

  function handleDownloadFile() {
    if (!patch) return;
    const blob = new Blob([patch.content], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = patch.file.split("/").pop() || "patched.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  const severityColor =
    finding.severity === "high"
      ? "text-rose-400"
      : finding.severity === "medium"
        ? "text-amber-400"
        : "text-zinc-400";

  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-zinc-100">{finding.title}</h2>
          <span className={`text-xs font-medium capitalize ${severityColor}`}>
            {finding.severity}
          </span>
        </div>
        <p className="break-all font-mono text-xs text-zinc-500">
          {finding.file}:{finding.line}
        </p>
      </div>

      <p className="text-sm leading-relaxed text-zinc-400">{finding.message}</p>

      {/* Primary Action: AI Fix Prompt */}
      <div className="space-y-2.5 rounded-xl border border-zinc-800 bg-zinc-950 p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-medium text-indigo-400">AI Fix Prompt</span>
          <button
            type="button"
            onClick={handleCopyPrompt}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-500 px-3 py-1 text-xs font-semibold text-white transition hover:bg-indigo-400"
          >
            {copiedPrompt ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
            {copiedPrompt ? "Copied" : "Copy Prompt"}
          </button>
        </div>
        <p className="text-xs leading-relaxed text-zinc-200 sm:text-sm">{promptText}</p>
      </div>

      {/* Quiet Secondary Action: Auto-Generate Code Patch */}
      <div className="space-y-2.5">
        {patch ? (
          <div className="overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800 bg-zinc-900/60 px-3.5 py-2 text-xs">
              <span className="truncate font-mono text-zinc-300">{patch.file}</span>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={handleCopyFile}
                  className="inline-flex items-center gap-1 text-zinc-400 hover:text-zinc-100"
                >
                  {copiedFile ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedFile ? "Copied" : "Copy file"}
                </button>
                <button
                  type="button"
                  onClick={handleDownloadFile}
                  className="inline-flex items-center gap-1 font-medium text-indigo-400 hover:text-indigo-300"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download
                </button>
              </div>
            </div>
            <div className="max-h-72 overflow-auto py-2 font-mono text-xs">
              {patch.diff ? (
                patch.diff.split("\n").map((line, i) => {
                  const isAdd = line.startsWith("+") && !line.startsWith("+++");
                  const isDel = line.startsWith("-") && !line.startsWith("---");
                  const cls = isAdd
                    ? "bg-emerald-500/10 text-emerald-300"
                    : isDel
                      ? "bg-rose-500/10 text-rose-300"
                      : "text-zinc-500";
                  return (
                    <div key={i} className={`whitespace-pre px-3.5 py-0.5 ${cls}`}>
                      {line || " "}
                    </div>
                  );
                })
              ) : (
                <div className="px-3.5 py-2 text-zinc-500">No changes detected in diff.</div>
              )}
            </div>
          </div>
        ) : (
          <div className="space-y-2">
            <button
              type="button"
              onClick={handleGeneratePatch}
              disabled={patching}
              className="text-xs text-zinc-400 underline underline-offset-4 transition hover:text-zinc-100 disabled:opacity-50"
            >
              {patching
                ? "Generating code patch…"
                : "Or auto-generate code patch (uses 1 daily credit) →"}
            </button>
            {patchError && (
              <p className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                {patchError}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

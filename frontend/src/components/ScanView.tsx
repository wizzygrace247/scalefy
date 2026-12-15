import { useRef, useState, type DragEvent, type FormEvent } from "react";
import { Upload } from "lucide-react";
import type { ScanSource } from "../types";

interface ScanViewProps {
  onSubmit: (source: ScanSource) => void;
  error: string | null;
}

export function ScanView({ onSubmit, error }: ScanViewProps) {
  const [mode, setMode] = useState<"github" | "zip">("github");
  const [githubUrl, setGithubUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (mode === "github") {
      if (!githubUrl.trim()) return;
      onSubmit({ type: "github", url: githubUrl.trim() });
    } else if (zipFile) {
      onSubmit({ type: "zip", file: zipFile });
    }
  }

  function handleDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      setZipFile(file);
      onSubmit({ type: "zip", file });
    }
  }

  return (
    <section className="py-10 sm:py-20">
      <div className="mx-auto max-w-lg space-y-6">
        <div className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-100 sm:text-3xl">
            Check before you ship.
          </h1>
          <p className="text-sm leading-relaxed text-zinc-400">
            Paste a public GitHub repo or drop a <span className="font-mono text-zinc-300">.zip</span>. Get a
            readiness score, plain-English blockers, and copy-paste prompts to fix them.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="space-y-3.5 rounded-2xl border border-zinc-800 bg-zinc-900/70 p-4 sm:p-5"
        >
          <div className="flex items-center gap-4 border-b border-zinc-800/80 pb-2.5 text-xs">
            <button
              type="button"
              onClick={() => setMode("github")}
              className={
                mode === "github"
                  ? "font-semibold text-zinc-100"
                  : "text-zinc-500 transition hover:text-zinc-300"
              }
            >
              GitHub URL
            </button>
            <button
              type="button"
              onClick={() => setMode("zip")}
              className={
                mode === "zip"
                  ? "font-semibold text-zinc-100"
                  : "text-zinc-500 transition hover:text-zinc-300"
              }
            >
              Upload .zip
            </button>
          </div>

          {mode === "github" ? (
            <div className="flex flex-col gap-2 sm:flex-row">
              <input
                type="url"
                required
                value={githubUrl}
                onChange={(e) => setGithubUrl(e.target.value)}
                placeholder="https://github.com/username/repo"
                className="flex-1 rounded-xl border border-zinc-800 bg-zinc-950 px-3.5 py-2.5 font-mono text-xs text-zinc-100 placeholder:text-zinc-600 focus:border-indigo-500 focus:outline-none sm:text-sm"
              />
              <button
                type="submit"
                className="shrink-0 rounded-xl bg-indigo-500 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-400"
              >
                Run Check
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              <input
                ref={fileInputRef}
                type="file"
                accept=".zip,application/zip"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0] ?? null;
                  setZipFile(file);
                }}
              />
              <div
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={handleDrop}
                className={`cursor-pointer rounded-xl border border-dashed p-6 text-center transition ${
                  dragging
                    ? "border-indigo-400 bg-indigo-500/10"
                    : "border-zinc-800 bg-zinc-950 hover:border-zinc-700"
                }`}
              >
                <Upload className="mx-auto mb-2 h-5 w-5 text-zinc-500" />
                {zipFile ? (
                  <p className="font-mono text-xs text-zinc-200">
                    {zipFile.name} ({(zipFile.size / (1024 * 1024)).toFixed(2)} MB)
                  </p>
                ) : (
                  <>
                    <p className="text-sm font-medium text-zinc-200">
                      Drop a project <span className="font-mono">.zip</span> here, or click to browse
                    </p>
                    <p className="mt-1 text-xs text-zinc-500">
                      Up to 100 MB · Deleted immediately after scan
                    </p>
                  </>
                )}
              </div>

              {zipFile && (
                <button
                  type="submit"
                  className="w-full rounded-xl bg-indigo-500 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-400"
                >
                  Run Check
                </button>
              )}
            </div>
          )}
        </form>

        {error && (
          <p className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300">
            {error}
          </p>
        )}
      </div>
    </section>
  );
}

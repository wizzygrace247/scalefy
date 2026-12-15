import type { ApplyFixResponse, RawFinding, ScanResponse, ScanSource, UIFinding } from "../types";

const API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/+$/, "") || "http://localhost:8000";

const RULE_TITLES: Record<string, string> = {
  "missing-rate-limiting": "No API rate limiting",
  "missing-pagination": "Unbounded list query",
  "in-memory-sessions": "In-memory sessions",
  "sync-blocking-work": "Synchronous blocking work in route",
  "connection-per-request": "Raw DB connection per request",
  "no-consent-flow-detected": "Analytics without consent flow",
  "pii-without-consent": "PII field missing consent notice",
  "card-data-outside-pci-sdk": "Raw card data outside PCI SDK",
  "unencrypted-sensitive-field": "Sensitive field written unhashed",
};

export function titleForRule(rule: string): string {
  return RULE_TITLES[rule] ?? rule.replace(/-/g, " ").replace(/^\w/, (c) => c.toUpperCase());
}

export function normalizeFindings(data: ScanResponse): UIFinding[] {
  const mapList = (items: RawFinding[], category: "scalability" | "risk_flags"): UIFinding[] =>
    items.map((item, idx) => ({
      ...item,
      id: `${category}-${item.rule}-${item.file}-${item.line}-${idx}`,
      category,
      title: titleForRule(item.rule),
    }));

  const combined = [
    ...mapList(data.scalability.findings, "scalability"),
    ...mapList(data.risk_flags.findings, "risk_flags"),
  ];

  const rank: Record<string, number> = { high: 0, medium: 1, low: 2 };
  return combined.sort((a, b) => (rank[a.severity] ?? 3) - (rank[b.severity] ?? 3));
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function parseError(res: Response): Promise<never> {
  let detail = `Request failed (${res.status})`;
  try {
    const body = (await res.json()) as { detail?: string };
    if (body?.detail) detail = body.detail;
  } catch {
    // keep generic message
  }
  throw new ApiError(res.status, detail);
}

function appendSource(form: FormData, source: ScanSource) {
  if (source.type === "github") {
    form.append("github_url", source.url.trim());
  } else {
    form.append("zip_file", source.file);
  }
}

export async function runScan(source: ScanSource, accessToken: string): Promise<ScanResponse> {
  const form = new FormData();
  appendSource(form, source);

  const res = await fetch(`${API_BASE}/scan`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: form,
  });

  if (!res.ok) await parseError(res);
  return (await res.json()) as ScanResponse;
}

export async function applyFindingFix(
  source: ScanSource,
  finding: UIFinding,
  accessToken: string,
): Promise<ApplyFixResponse> {
  const form = new FormData();
  form.append("target_file", finding.file);
  form.append("line", String(finding.line));
  form.append("rule", finding.rule);
  form.append("message", finding.message);
  appendSource(form, source);

  const res = await fetch(`${API_BASE}/apply-fix`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: form,
  });

  if (!res.ok) await parseError(res);
  return (await res.json()) as ApplyFixResponse;
}

export type Severity = "low" | "medium" | "high";

export type FindingCategory = "scalability" | "risk_flags";

export interface RawFinding {
  file: string;
  line: number;
  rule: string;
  severity: Severity;
  message: string;
  fix_prompt: string | null;
}

export interface UIFinding extends RawFinding {
  id: string;
  category: FindingCategory;
  title: string;
}

export interface ScannedFile {
  path: string;
  language: string;
}

export interface ScanResponse {
  file_count: number;
  files: ScannedFile[];
  scalability: {
    score: number;
    deductions: Record<string, number>;
    findings: RawFinding[];
  };
  risk_flags: {
    findings: RawFinding[];
    summary: {
      total_findings: number;
      by_severity: Record<string, number>;
      by_rule: Record<string, number>;
    };
  };
}

export interface ApplyFixResponse {
  file: string;
  content: string;
  diff: string;
}

export type ScanSource =
  | { type: "github"; url: string }
  | { type: "zip"; file: File };

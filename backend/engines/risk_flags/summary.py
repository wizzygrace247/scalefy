# backend/engines/risk_flags/summary.py
from engines.models import Finding

def compute_risk_summary(findings: list[Finding]) -> dict:
    by_severity = {"high": 0, "medium": 0, "low": 0}
    by_rule: dict[str, int] = {}

    for f in findings:
        by_severity[f.severity] = by_severity.get(f.severity, 0) + 1
        by_rule[f.rule] = by_rule.get(f.rule, 0) + 1

    return {
        "total_findings": len(findings),
        "by_severity": by_severity,
        "by_rule": by_rule,
    }
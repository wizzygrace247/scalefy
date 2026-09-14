# backend/engines/scalability/scoring.py
from engines.models import Finding

# Whole-codebase absence checks — these can only ever fire 0 or 1 times per run,
# so they get a flat penalty rather than a per-occurrence one.
FLAT_PENALTY_RULES = {
    "missing-rate-limiting": 25,
    "in-memory-sessions": 20,
}

# Per-call-site checks — can fire many times, so penalty scales with count,
# but capped so one rule alone can't tank the score to zero on a large repo.
PER_FINDING_RULES = {
    "missing-pagination": {"per_finding": 8, "cap": 32},
    "sync-blocking-work": {"per_finding": 6, "cap": 24},
    "connection-per-request": {"per_finding": 10, "cap": 30},
}

def compute_scalability_score(findings: list[Finding]) -> dict:
    findings_by_rule: dict[str, list[Finding]] = {}
    for f in findings:
        findings_by_rule.setdefault(f.rule, []).append(f)

    breakdown = {}
    total_deduction = 0

    for rule, penalty in FLAT_PENALTY_RULES.items():
        if rule in findings_by_rule:
            breakdown[rule] = penalty
            total_deduction += penalty

    for rule, config in PER_FINDING_RULES.items():
        count = len(findings_by_rule.get(rule, []))
        if count == 0:
            continue
        deduction = min(count * config["per_finding"], config["cap"])
        breakdown[rule] = deduction
        total_deduction += deduction

    return {
        "score": max(0, 100 - total_deduction),
        "deductions": breakdown,
        "finding_count": len(findings),
    }
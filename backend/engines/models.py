# backend/engines/models.py
from dataclasses import dataclass

@dataclass
class Finding:
    file: str
    line: int
    rule: str
    severity: str  # "low" | "medium" | "high"
    message: str
    fix_prompt: str | None = None
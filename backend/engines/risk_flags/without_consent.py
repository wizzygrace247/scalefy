import os
from engines.models import Finding

CONTEXT_WINDOW = 8

PII_FIELD_SIGNATURES = {
    "python": [
        "email = models.", "email = Column(", "email: EmailStr",
        "phone = models.", "phone = Column(", "phone_number = models.", "phone_number = Column(",
        "ssn = ", "social_security",
        "date_of_birth = models.", "date_of_birth = Column(", "dob = Column(",
        "address = models.", "address = Column(",
    ],
    "javascript": [
        'type="email"', "type='email'", 'name="phone"', 'name="ssn"',
        'name="dob"', 'name="date_of_birth"', 'name="address"',
        "email: z.string().email()",
    ],
    "typescript": [
        'type="email"', "type='email'", 'name="phone"', 'name="ssn"',
        'name="dob"', 'name="date_of_birth"', 'name="address"',
        "email: z.string().email()",
    ],
    "go": [
        'type:"email"', 'type:"phone"', 'type:"ssn"', 'type:"dob"',
        'type:"date_of_birth"', 'type:"address"',
    ],
    "rust": [
        'type="email"', 'type="phone"', 'type="ssn"', 'type="dob"',
        'type="date_of_birth"', 'type="address"',
    ],
    "php": [
        'type="email"', 'type="phone"', 'type="ssn"', 'type="dob"',
        'type="date_of_birth"', 'type="address"',
    ],
    "ruby": [
        'type="email"', 'type="phone"', 'type="ssn"', 'type="dob"',
        'type="date_of_birth"', 'type="address"',
    ],
    "java": [
        'type="email"', 'type="phone"', 'type="ssn"', 'type="dob"',
        'type="date_of_birth"', 'type="address"',
    ],
    "kotlin": [
        'type="email"', 'type="phone"', 'type="ssn"', 'type="dob"',
        'type="date_of_birth"', 'type="address"',
    ],
    "csharp": [
        'type="email"', 'type="phone"', 'type="ssn"', 'type="dob"',
        'type="date_of_birth"', 'type="address"',
    ],
}

CONSENT_LANGUAGE_SIGNATURES = [
    "consent", "privacy-policy", "privacy_policy", "PrivacyPolicy",
    "agree to", "opt-in", "opt_in", "gdpr", "terms and conditions", "TermsOfService",
]


def check_pii_without_consent(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []

    for entry in file_tree:
        language = entry["language"]
        pii_sigs = PII_FIELD_SIGNATURES.get(language)
        if not pii_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            matched_sig = next((sig for sig in pii_sigs if sig in line), None)
            if not matched_sig:
                continue

            window_start = max(0, i - CONTEXT_WINDOW)
            window_end = min(len(lines), i + CONTEXT_WINDOW + 1)
            window = "".join(lines[window_start:window_end])

            if not any(sig in window for sig in CONSENT_LANGUAGE_SIGNATURES):
                findings.append(Finding(
                    file=entry["path"], line=i + 1,
                    rule="pii-without-consent", severity="medium",
                    message=f"PII-typed field detected ({matched_sig.strip()}) with no consent or "
                            "privacy-policy language found nearby. Pattern detected only — not a "
                            "compliance determination. Worth confirming this data is collected with "
                            "informed user consent.",
                ))

    return findings
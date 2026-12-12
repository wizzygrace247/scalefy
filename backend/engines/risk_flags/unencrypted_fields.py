# backend/engines/risk_flags/unencrypted_fields.py
import os
from engines.models import Finding
from engines.scalability.route_context import is_in_route_handler

CONTEXT_WINDOW = 8

SENSITIVE_WRITE_SIGNATURES = {
    "python": ["password =", ".password =", '["password"]', "ssn =", "secret =", "api_key ="],
    "javascript": [".password =", ".ssn =", ".secret =", ".apiKey ="],
    "typescript": [".password =", ".ssn =", ".secret =", ".apiKey ="],
    "go": ["Password =", "Password:", "SSN =", "Secret ="],
    "rust": ["password:", "password =", "ssn:", "secret:"],
    "php": ["'password' =>", "$password =", "'ssn' =>", "'secret' =>"],
    "ruby": ["password =", "password:", "ssn =", "secret ="],
    "java": ["setPassword(", ".password =", "setSsn(", "setSecret("],
    "kotlin": ["setPassword(", ".password =", "setSsn(", "setSecret("],
    "csharp": [".Password =", "Password =", ".Ssn =", ".Secret ="],
}

HASH_OR_ENCRYPT_SIGNATURES = {
    "python": [
        "bcrypt.hashpw(", "bcrypt.checkpw(", "hashlib.", "argon2", "pbkdf2",
        "generate_password_hash(", "check_password_hash(", "Fernet(", "passlib", "CryptContext",
    ],
    "javascript": ["bcrypt.hash(", "bcrypt.compare(", "argon2.", "crypto.createHash(", "crypto.subtle", "CryptoJS", "scrypt"],
    "typescript": ["bcrypt.hash(", "bcrypt.compare(", "argon2.", "crypto.createHash(", "crypto.subtle", "CryptoJS", "scrypt"],
    "go": ["bcrypt.GenerateFromPassword(", "bcrypt.CompareHashAndPassword(", "sha256.Sum256(", "argon2.IDKey("],
    "rust": ["bcrypt::hash(", "bcrypt::verify(", "argon2::", "Sha256::"],
    "php": ["password_hash(", "password_verify(", "hash(", "Crypt::", "Hash::make("],
    "ruby": ["BCrypt::Password", "Digest::SHA256", "has_secure_password"],
    "java": ["BCrypt.hashpw(", "BCryptPasswordEncoder", "PasswordEncoder", "MessageDigest.getInstance(", "Argon2"],
    "kotlin": ["BCrypt.hashpw(", "BCryptPasswordEncoder", "PasswordEncoder", "MessageDigest.getInstance(", "Argon2"],
    "csharp": ["BCrypt.Net", "SHA256.Create(", "Rfc2898DeriveBytes", "PasswordHasher"],
}


def check_unencrypted_sensitive_fields(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []

    for entry in file_tree:
        language = entry["language"]
        write_sigs = SENSITIVE_WRITE_SIGNATURES.get(language)
        hash_sigs = HASH_OR_ENCRYPT_SIGNATURES.get(language)
        if not write_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            matched = next((sig for sig in write_sigs if sig in line), None)
            if not matched:
                continue
            if not is_in_route_handler(lines, i, language):
                continue

            window_start = max(0, i - CONTEXT_WINDOW)
            window_end = min(len(lines), i + CONTEXT_WINDOW + 1)
            window = "".join(lines[window_start:window_end])

            if not any(sig in window for sig in hash_sigs):
                findings.append(Finding(
                    file=entry["path"], line=i + 1,
                    rule="unencrypted-sensitive-field", severity="high",
                    message=f"Sensitive field write detected ({matched.strip()}) with no hashing or "
                            "encryption call found nearby. Pattern detected only — not a compliance "
                            "determination. Worth confirming this value is hashed/encrypted before storage.",
                ))

    return findings
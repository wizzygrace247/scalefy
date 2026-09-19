# backend/services/fix_prompt.py
import os
from dotenv import load_dotenv
from groq import Groq

from engines.models import Finding
from services.normalize import LANGUAGE_MAP

load_dotenv()
client = Groq(api_key=os.environ["GROQ_API_KEY"])

_template_cache: dict[str, str] = {}

RULE_DESCRIPTIONS = {
    "missing-rate-limiting": "no rate-limiting middleware protecting the API",
    "missing-pagination": "a list-returning query with no pagination",
    "in-memory-sessions": "session state stored in memory instead of an external store",
    "sync-blocking-work": "a blocking call running synchronously inside a request handler",
    "connection-per-request": "a raw database connection opened per request instead of pooled",
    "no-consent-flow-detected": "analytics/tracking firing with no consent mechanism detected",
    "pii-without-consent": "a PII field collected with no nearby consent language",
    "card-data-outside-pci-sdk": "raw card-data handling outside a PCI-compliant SDK",
    "unencrypted-sensitive-field": "a sensitive field written without hashing/encryption nearby",
}

def _language_for(file_path: str) -> str:
    ext = os.path.splitext(file_path)[1]
    return LANGUAGE_MAP.get(ext, "the codebase's language")

def _build_template(rule: str, language: str) -> str:
    cache_key = f"{language}:{rule}"
    if cache_key in _template_cache:
        return _template_cache[cache_key]

    issue_description = RULE_DESCRIPTIONS.get(rule, rule)
    system_prompt = (
        "You write short, copy-paste-ready prompts that a developer will hand to their own "
        "AI coding assistant to fix a specific issue. Output ONLY the prompt text itself, "
        "3-5 sentences: state the issue, why it matters, and the fix intent. No code, no "
        "preamble, no sign-off. Use {file} and {line} as literal placeholders — do not fill them in."
    )
    user_prompt = f"Language: {language}\nIssue: {issue_description}\nWrite the fix prompt template now."

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=200,
            temperature=0.3,
        )
        template = response.choices[0].message.content.strip()
    except Exception:
        template = (
            f"Fix the following issue in {{file}} at line {{line}}: {issue_description}. "
            "Review the surrounding code and address it following current best practices."
        )

    _template_cache[cache_key] = template
    return template

def generate_fix_prompt(finding: Finding) -> str:
    language = _language_for(finding.file)
    template = _build_template(finding.rule, language)
    return template.replace("{file}", finding.file).replace("{line}", str(finding.line))
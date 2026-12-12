import difflib
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MODEL = "llama-3.3-70b-versatile"
MAX_FILE_CHARS = 100_000
_FENCED_BLOCK_RE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)


def _client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")
    return Groq(api_key=api_key, timeout=60.0)


def _extract_code(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        lines = content.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        content = "\n".join(lines).strip()
    elif "```" in content:
        match = _FENCED_BLOCK_RE.search(content)
        if match:
            content = match.group(1).strip()

    if not content:
        raise ValueError("The fix model returned empty file content")
    return content + "\n"


def apply_fix(root_path: str, target_file: str, line: int, rule: str, message: str) -> dict:
    if line < 1:
        raise ValueError("line must be >= 1")
    if not rule or len(rule) > 100:
        raise ValueError("Invalid rule identifier")
    if not message or len(message) > 2000:
        raise ValueError("Invalid finding message")

    root = Path(root_path).resolve()
    target = (root / target_file).resolve()
    if root not in target.parents or not target.is_file():
        raise ValueError("Target file is not inside the scanned workspace")

    original = target.read_text(encoding="utf-8", errors="ignore")
    if len(original) > MAX_FILE_CHARS:
        raise ValueError("Target file is too large for automatic patching; use the fix prompt instead.")

    prompt = (
        "You are editing one source file to fix a reported static-analysis finding. "
        "Return ONLY the complete updated file content, with no Markdown fences or explanation.\n\n"
        f"Rule: {rule}\nFinding: {message}\nReported line: {line}\n\n"
        f"File: {target_file}\n--- BEGIN FILE ---\n{original}\n--- END FILE ---"
    )
    response = _client().chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": "Make the smallest correct change. Preserve unrelated code and formatting.",
            },
            {"role": "user", "content": prompt},
        ],
        max_tokens=8000,
        temperature=0,
    )
    choice = response.choices[0]
    if getattr(choice, "finish_reason", None) == "length":
        raise RuntimeError(
            "Fix output was truncated because the file is too large for automatic patching."
        )

    updated = _extract_code(choice.message.content or "")
    target.write_text(updated, encoding="utf-8")
    diff = "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            updated.splitlines(keepends=True),
            fromfile=target_file,
            tofile=target_file,
        )
    )
    return {"file": target_file, "content": updated, "diff": diff}

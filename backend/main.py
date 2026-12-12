import os
import sys
import tempfile
import zipfile
import zlib
from dataclasses import asdict
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
for entry in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

load_dotenv(BACKEND_DIR / ".env")

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from git.exc import GitCommandError

from engines.risk_flags import run_risk_flags_engine
from engines.risk_flags.summary import compute_risk_summary
from engines.scalability import run_scalability_engine
from engines.scalability.scoring import compute_scalability_score
from services.apply_fix import apply_fix
from services.auth import get_current_user_id
from services.fix_promt import generate_fix_prompt
from services.github_fetch import fetch_github_repo
from services.normalize import normalize_file_tree
from services.sandbox import cleanup_workspace
from services.usage_limit import check_usage_limit, increment_usage
from services.zip_upload import extract_zip_upload

MAX_UPLOAD_ZIP_BYTES = 100 * 1024 * 1024  # 100 MB compressed upload cap
_UPLOAD_CHUNK_SIZE = 64 * 1024

_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
ALLOWED_ORIGINS = [origin.strip() for origin in _raw_origins.split(",") if origin.strip()]

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _ingest_source(github_url: str | None, zip_file: UploadFile | None) -> str:
    """Clone or unzip the submitted source into a sandbox workspace and return its path."""
    cleaned_url = github_url.strip() if github_url else None
    has_url = bool(cleaned_url)
    has_zip = zip_file is not None and bool(zip_file.filename)

    if has_url == has_zip:
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one of github_url or zip_file, not both or neither.",
        )

    try:
        if has_url and cleaned_url:
            return fetch_github_repo(cleaned_url)

        assert zip_file is not None
        fd, tmp_zip_path = tempfile.mkstemp(suffix=".zip")
        try:
            total_written = 0
            with os.fdopen(fd, "wb") as f:
                while True:
                    chunk = zip_file.file.read(_UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    total_written += len(chunk)
                    if total_written > MAX_UPLOAD_ZIP_BYTES:
                        raise ValueError("Uploaded zip exceeds maximum allowed size (100MB).")
                    f.write(chunk)
            return extract_zip_upload(tmp_zip_path)
        finally:
            if os.path.exists(tmp_zip_path):
                os.remove(tmp_zip_path)
    except GitCommandError:
        raise HTTPException(
            status_code=400,
            detail="Could not clone repository. Check the URL and that it's public.",
        )
    except (zipfile.BadZipFile, RuntimeError, zlib.error, EOFError):
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is not a valid or unencrypted zip archive.",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/scan")
def scan(
    github_url: str | None = Form(None),
    zip_file: UploadFile | None = File(None),
    user_id: str = Depends(get_current_user_id),
):
    check_usage_limit(user_id)
    local_path = _ingest_source(github_url, zip_file)
    try:
        file_tree = normalize_file_tree(local_path)

        findings = run_scalability_engine(file_tree, local_path)
        for f in findings:
            f.fix_prompt = generate_fix_prompt(f)
        score_result = compute_scalability_score(findings)

        risk_findings = run_risk_flags_engine(file_tree, local_path)
        for f in risk_findings:
            f.fix_prompt = generate_fix_prompt(f)
        risk_summary = compute_risk_summary(risk_findings)

        increment_usage(user_id)
        return {
            "file_count": len(file_tree),
            "files": file_tree,
            "scalability": {
                "score": score_result["score"],
                "deductions": score_result["deductions"],
                "findings": [asdict(f) for f in findings],
            },
            "risk_flags": {
                "findings": [asdict(f) for f in risk_findings],
                "summary": risk_summary,
            },
        }
    finally:
        cleanup_workspace(local_path)


@app.post("/apply-fix")
def apply_finding_fix(
    target_file: str = Form(...),
    line: int = Form(...),
    rule: str = Form(...),
    message: str = Form(...),
    github_url: str | None = Form(None),
    zip_file: UploadFile | None = File(None),
    user_id: str = Depends(get_current_user_id),
):
    check_usage_limit(user_id)
    local_path = _ingest_source(github_url, zip_file)
    try:
        try:
            result = apply_fix(local_path, target_file, line, rule, message)
        except (ValueError, RuntimeError) as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Could not apply fix: {e}")

        increment_usage(user_id)
        return result
    finally:
        cleanup_workspace(local_path)
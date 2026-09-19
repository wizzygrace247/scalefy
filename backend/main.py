import os
import shutil
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
for entry in (str(BACKEND_DIR), str(PROJECT_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from dataclasses import asdict

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from git.exc import GitCommandError
from engines.risk_flags import run_risk_flags_engine
from services.github_fetch import fetch_github_repo
from services.zip_upload import extract_zip_upload
from services.normalize import normalize_file_tree
from engines.scalability import run_scalability_engine
from engines.risk_flags.summary import compute_risk_summary
from engines.scalability.scoring import compute_scalability_score
from services.apply_fix import apply_fix
from services.fix_promt import generate_fix_prompt

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/scan")
async def scan(
    github_url: str | None = Form(None),
    zip_file: UploadFile | None = File(None),
):
    if bool(github_url) == bool(zip_file):
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one of github_url or zip_file, not both or neither.",
        )

    try:
        if github_url:
            local_path = fetch_github_repo(github_url)
        else:
            tmp_zip_path = os.path.join(tempfile.gettempdir(), zip_file.filename)
            with open(tmp_zip_path, "wb") as f:
                shutil.copyfileobj(zip_file.file, f)
            local_path = extract_zip_upload(tmp_zip_path)
    except GitCommandError:
        raise HTTPException(status_code=400, detail="Could not clone repository. Check the URL and that it's public.")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    file_tree = normalize_file_tree(local_path)
    findings = run_scalability_engine(file_tree, local_path)
    for f in findings:
        f.fix_prompt = generate_fix_prompt(f)
    score_result = compute_scalability_score(findings)
    risk_findings = run_risk_flags_engine(file_tree, local_path)
    for f in risk_findings:
        f.fix_prompt = generate_fix_prompt(f)
    risk_summary = compute_risk_summary(risk_findings)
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
          "summary": risk_summary
      },
    }


@app.post("/apply-fix")
async def apply_finding_fix(
    target_file: str = Form(...),
    line: int = Form(...),
    rule: str = Form(...),
    message: str = Form(...),
    github_url: str | None = Form(None),
    zip_file: UploadFile | None = File(None),
):
    if bool(github_url) == bool(zip_file):
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one of github_url or zip_file, not both or neither.",
        )

    try:
        if github_url:
            local_path = fetch_github_repo(github_url)
        else:
            tmp_zip_path = os.path.join(tempfile.gettempdir(), zip_file.filename)
            with open(tmp_zip_path, "wb") as f:
                shutil.copyfileobj(zip_file.file, f)
            local_path = extract_zip_upload(tmp_zip_path)

        return apply_fix(local_path, target_file, line, rule, message)
    except GitCommandError:
        raise HTTPException(status_code=400, detail="Could not clone repository.")
    except (ValueError, RuntimeError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Could not apply fix: {e}")
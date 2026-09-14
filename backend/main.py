import os
import shutil
import tempfile

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from git.exc import GitCommandError

from services.github_fetch import fetch_github_repo
from services.zip_upload import extract_zip_upload
from services.normalize import normalize_file_tree
from dataclasses import asdict
from engines.scalability import run_scalability_engine
from engines.scalability.scoring import compute_scalability_score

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
    score_result = compute_scalability_score(findings)
    return {
       "file_count": len(file_tree),
       "files": file_tree,
       "scalability": {
           "score": score_result["score"],
           "deductions": score_result["deductions"],
           "findings": [asdict(f) for f in findings],
      },
    }
from git import Repo
from git.exc import GitCommandError
from services.sandbox import create_temp_workspace

def fetch_github_repo(repo_url: str) -> str:
    """Shallow-clones repo_url into a fresh sandbox workspace, returns the local path."""
    to_path = create_temp_workspace()
    try:
        Repo.clone_from(repo_url, to_path, depth=1)
    except GitCommandError:
        # Let the exception bubble up for now; route-level HTTP error handling comes later
        raise
    return to_path




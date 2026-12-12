import ipaddress
import os
from urllib.parse import urlparse

from git import Repo
from git.exc import GitCommandError

from services.sandbox import cleanup_workspace, create_temp_workspace

MAX_CLONE_SIZE = 500 * 1024 * 1024  # 500 MB (excluding .git)
CLONE_TIMEOUT_SECONDS = 60
BLOCKED_HOSTS = {"localhost", "localhost.localdomain"}


def _validate_repo_url(repo_url: str) -> str:
    cleaned = repo_url.strip()
    if not cleaned or cleaned.startswith("-"):
        raise ValueError("Invalid repository URL.")

    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Repository URL must use http:// or https://.")
    if parsed.username or parsed.password:
        raise ValueError("Repository URL must not contain embedded credentials.")

    host = (parsed.hostname or "").lower()
    if not host or host in BLOCKED_HOSTS or host.endswith((".local", ".internal")):
        raise ValueError("Repository host is not allowed.")

    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise ValueError("Private or local repository IP addresses are not allowed.")
    except ValueError as exc:
        # ip_address raises ValueError when host is a DNS hostname rather than an IP literal.
        if "not allowed" in str(exc):
            raise

    return cleaned


def _dir_size_excluding_git(root_path: str) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            full = os.path.join(dirpath, name)
            if not os.path.islink(full):
                total += os.path.getsize(full)
    return total


def fetch_github_repo(repo_url: str) -> str:
    """Shallow-clones repo_url into a fresh sandbox workspace, returns the local path."""
    validated_url = _validate_repo_url(repo_url)
    to_path = create_temp_workspace()
    try:
        Repo.clone_from(
            validated_url,
            to_path,
            depth=1,
            env={"GIT_TERMINAL_PROMPT": "0"},
            allow_unsafe_protocols=False,
            allow_unsafe_options=False,
            kill_after_timeout=CLONE_TIMEOUT_SECONDS,
        )
        size = _dir_size_excluding_git(to_path)
        if size > MAX_CLONE_SIZE:
            raise ValueError(f"Repository exceeds maximum size limit ({size} bytes).")
    except (GitCommandError, Exception):
        cleanup_workspace(to_path)
        raise
    return to_path




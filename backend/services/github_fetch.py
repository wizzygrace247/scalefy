import ipaddress
import os
import tempfile
import zipfile
from urllib.error import URLError
from urllib.parse import quote, urlparse, urlunparse
from urllib.request import Request, urlopen

from git import Repo
from git.exc import GitCommandError

from services.sandbox import cleanup_workspace, create_temp_workspace
from services.zip_upload import extract_zip_upload

MAX_CLONE_SIZE = 500 * 1024 * 1024  # 500 MB (excluding .git)
MAX_ARCHIVE_SIZE = 100 * 1024 * 1024
CLONE_TIMEOUT_SECONDS = 60
BLOCKED_HOSTS = {"localhost", "localhost.localdomain"}


def _validate_repo_url(repo_url: str) -> str:
    cleaned = repo_url.strip()
    if cleaned.startswith("git@github.com:"):
        cleaned = "https://github.com/" + cleaned.removeprefix("git@github.com:")
    elif "://" not in cleaned and cleaned.lower().startswith("github.com/"):
        cleaned = "https://" + cleaned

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

    path = parsed.path
    if host == "github.com":
        segments = [segment for segment in path.split("/") if segment]
        if len(segments) < 2:
            raise ValueError("GitHub URL must include an owner and repository.")
        path = "/" + "/".join(segments[:2])

    return urlunparse((parsed.scheme, parsed.netloc, path.rstrip("/"), "", "", ""))


def _dir_size_excluding_git(root_path: str) -> int:
    total = 0
    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for name in filenames:
            full = os.path.join(dirpath, name)
            if not os.path.islink(full):
                total += os.path.getsize(full)
    return total


def _download_github_archive(repo_url: str) -> str:
    parsed = urlparse(repo_url)
    segments = [segment for segment in parsed.path.split("/") if segment]
    owner, repository = segments[:2]
    repository = repository.removesuffix(".git")
    archive_url = (
        f"https://api.github.com/repos/{quote(owner, safe='')}/{quote(repository, safe='')}/zipball"
    )
    request = Request(
        archive_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Scalefy",
        },
    )
    archive_path = ""
    try:
        with urlopen(request, timeout=CLONE_TIMEOUT_SECONDS) as response:
            with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as archive:
                archive_path = archive.name
                total = 0
                while True:
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_ARCHIVE_SIZE:
                        raise ValueError("GitHub repository archive exceeds the 100 MB download limit.")
                    archive.write(chunk)
        return extract_zip_upload(archive_path)
    finally:
        if archive_path and os.path.exists(archive_path):
            os.remove(archive_path)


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
    except GitCommandError as clone_error:
        cleanup_workspace(to_path)
        if (urlparse(validated_url).hostname or "").lower() != "github.com":
            raise
        try:
            return _download_github_archive(validated_url)
        except (URLError, OSError, TimeoutError, zipfile.BadZipFile, RuntimeError, ValueError) as archive_error:
            raise ValueError(
                f"Could not read this public GitHub repository. Git clone failed and the archive fallback "
                f"also failed: {archive_error}"
            ) from clone_error
    except Exception:
        cleanup_workspace(to_path)
        raise
    return to_path




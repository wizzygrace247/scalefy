import os
import shutil
import stat
import tempfile


def create_temp_workspace(prefix: str = "scauditor_") -> str:
    """Create an isolated temporary directory for scanning a repository or zip."""
    return tempfile.mkdtemp(prefix=prefix)


def _handle_remove_readonly(func, path, exc_info) -> None:
    """Clear read-only attributes on Windows (e.g. .git packfiles) before retrying."""
    os.chmod(path, stat.S_IWRITE)
    func(path)


def cleanup_workspace(path: str | None) -> None:
    """Safely remove a temporary workspace directory if it exists."""
    if not path or not os.path.exists(path):
        return
    try:
        shutil.rmtree(path, onexc=lambda func, p, exc: _handle_remove_readonly(func, p, exc))
    except TypeError:
        shutil.rmtree(path, onerror=_handle_remove_readonly)
    except OSError:
        # Best-effort cleanup; avoid masking the primary request result or error.
        pass


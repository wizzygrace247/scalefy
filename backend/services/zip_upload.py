import ntpath
import os
import stat
import zipfile

from services.sandbox import cleanup_workspace, create_temp_workspace

MAX_UNCOMPRESSED_SIZE = 500 * 1024 * 1024  # 500MB
MAX_ZIP_ENTRIES = 10_000
CHUNK_SIZE = 64 * 1024


def _sanitize_member_path(filename: str) -> str:
    if "\x00" in filename:
        raise ValueError(f"Unsafe null byte in zip entry: {filename}")
    normalized = filename.replace("\\", "/")
    drive, _ = ntpath.splitdrive(filename)
    if drive or normalized.startswith("/"):
        raise ValueError(f"Unsafe path in zip entry: {filename}")
    parts = [p for p in normalized.split("/") if p]
    if ".." in parts:
        raise ValueError(f"Unsafe path in zip entry: {filename}")
    return "/".join(parts)


def _validate_zip(zip_ref: zipfile.ZipFile) -> None:
    infos = zip_ref.infolist()
    if len(infos) > MAX_ZIP_ENTRIES:
        raise ValueError(f"Zip contains too many entries ({len(infos)} > {MAX_ZIP_ENTRIES})")

    total_size = 0
    for info in infos:
        _sanitize_member_path(info.filename)
        mode = info.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise ValueError(f"Symlinks are not allowed in zip archives: {info.filename}")
        total_size += info.file_size

    if total_size > MAX_UNCOMPRESSED_SIZE:
        raise ValueError(f"Zip too large when extracted: {total_size} bytes")


def extract_zip_upload(zip_path: str) -> str:
    """Validates and extracts the zip at zip_path into a fresh sandbox workspace."""
    to_path = create_temp_workspace()
    root_abs = os.path.abspath(to_path)
    try:
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            _validate_zip(zip_ref)
            extracted_bytes = 0
            for info in zip_ref.infolist():
                rel = _sanitize_member_path(info.filename)
                if not rel:
                    continue
                dest = os.path.abspath(os.path.join(root_abs, *rel.split("/")))
                if dest != root_abs and not dest.startswith(root_abs + os.sep):
                    raise ValueError(f"Unsafe path in zip entry: {info.filename}")

                if info.is_dir():
                    os.makedirs(dest, exist_ok=True)
                    continue

                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with zip_ref.open(info, "r") as src, open(dest, "wb") as dst:
                    while True:
                        chunk = src.read(CHUNK_SIZE)
                        if not chunk:
                            break
                        extracted_bytes += len(chunk)
                        if extracted_bytes > MAX_UNCOMPRESSED_SIZE:
                            raise ValueError("Zip exceeds maximum uncompressed size limit.")
                        dst.write(chunk)
    except Exception:
        cleanup_workspace(to_path)
        raise
    return to_path
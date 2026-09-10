import zipfile
from services.sandbox import create_temp_workspace

MAX_UNCOMPRESSED_SIZE = 500 * 1024 * 1024  # 500MB

def _validate_zip(zip_ref: zipfile.ZipFile) -> None:
    total_size = 0
    for info in zip_ref.infolist():
        if ".." in info.filename.split("/") or info.filename.startswith("/"):
            raise ValueError(f"Unsafe path in zip entry: {info.filename}")
        total_size += info.file_size

    if total_size > MAX_UNCOMPRESSED_SIZE:
        raise ValueError(f"Zip too large when extracted: {total_size} bytes")

def extract_zip_upload(zip_path: str) -> str:
    """Validates and extracts the zip at zip_path into a fresh sandbox workspace."""
    to_path = create_temp_workspace()
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        _validate_zip(zip_ref)
        zip_ref.extractall(to_path)
    return to_path
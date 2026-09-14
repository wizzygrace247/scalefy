import os

IGNORE_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "dist", "build"}

LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".php": "php",
    ".rb": "ruby",
    ".java": "java",
    ".kt": "kotlin",
    ".cs": "csharp",
}
def normalize_file_tree(root_path: str) -> list[dict]:
    """Walks root_path and returns [{path, language}, ...] for files the engines can analyze."""
    file_tree = []
    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS]

        for filename in filenames:
            ext = os.path.splitext(filename)[1]
            language = LANGUAGE_MAP.get(ext)
            if language is None:
                continue

            full_path = os.path.join(dirpath, filename)
            rel_path = os.path.relpath(full_path, root_path)
            rel_path = rel_path.replace(os.sep, "/")
            file_tree.append({"path": rel_path, "language": language})

    return file_tree
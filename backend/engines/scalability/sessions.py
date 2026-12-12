# backend/engines/scalability/sessions.py
import os
from engines.models import Finding

SESSION_USAGE_SIGNATURES = {
    "python": ["session[", "request.session", "SessionMiddleware"],
    "javascript": ["req.session", "express-session"],
    "typescript": ["req.session", "express-session"],
    "go": ["gorilla/sessions", "session.Get("],
    "rust": ["actix_session", "tower_sessions"],
    "php": ["$_SESSION[", "session_start()"],
    "ruby": ["session[", "ActionDispatch::Session"],
    "java": ["HttpSession", "session.setAttribute"],
    "kotlin": ["HttpSession", "session.setAttribute"],
    "csharp": ["HttpContext.Session", "AddSession("],
}

EXTERNAL_STORE_SIGNATURES = {
    "python": [
        "flask_session", "django.contrib.sessions.backends.cache",
        "django.contrib.sessions.backends.db", "SESSION_ENGINE",
        "SESSION_REDIS", "RedisSession", "redis_session",
    ],
    "javascript": ["connect-redis", "connect-mongo", "RedisStore", "MongoStore"],
    "typescript": ["connect-redis", "connect-mongo", "RedisStore", "MongoStore"],
    "go": ["redistore", "RedisStore", "pgstore"],
    "rust": ["RedisSessionStore", "PostgresStore", "SqliteStore", "RedisStore"],
    "php": ["session.save_handler", "REDIS_SESSION", "SESSION_DRIVER=redis", "SESSION_DRIVER=database"],
    "ruby": ["ActionDispatch::Session::CacheStore", "redis-rails", "redis-actionpack"],
    "java": ["spring-session-data-redis", "RedisHttpSessionConfiguration"],
    "kotlin": ["spring-session-data-redis", "RedisHttpSessionConfiguration"],
    "csharp": ["AddStackExchangeRedisCache", "AddDistributedRedisCache"],
}


def check_in_memory_sessions(file_tree: list[dict], root_path: str) -> list[Finding]:
    session_usage = None  # (file, line)
    external_store_found = False

    for entry in file_tree:
        language = entry["language"]
        usage_sigs = SESSION_USAGE_SIGNATURES.get(language, [])
        store_sigs = EXTERNAL_STORE_SIGNATURES.get(language, [])
        if not usage_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines, start=1):
            if session_usage is None and any(sig in line for sig in usage_sigs):
                session_usage = (entry["path"], i)
            if any(sig in line for sig in store_sigs):
                external_store_found = True

    if session_usage and not external_store_found:
        file, line = session_usage
        return [Finding(
            file=file, line=line,
            rule="in-memory-sessions", severity="high",
            message="Session usage detected with no external session store (Redis/DB-backed) configured "
                    "anywhere in the codebase. Sessions likely won't survive a restart or work across "
                    "multiple server instances.",
        )]
    return []
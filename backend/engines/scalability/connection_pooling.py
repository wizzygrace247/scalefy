# backend/engines/scalability/connection_pooling.py
from engines.models import Finding
from engines.scalability.route_context import is_in_route_handler

CONNECT_SIGNATURES = {
    "python": ["psycopg2.connect(", "sqlite3.connect(", "pymysql.connect(", "mysql.connector.connect(", "create_client("],
    "javascript": ["mysql.createConnection(", "new Client(", "pg.Client(", "create_client("],
    "typescript": ["mysql.createConnection(", "new Client(", "pg.Client(", "create_client("],
    "go": ["sql.Open("],
    "rust": ["PgConnection::establish(", "Connection::open("],
    "php": ["new PDO(", "mysqli_connect("],
    "ruby": ["PG.connect(", "Mysql2::Client.new("],
    "java": ["DriverManager.getConnection("],
    "kotlin": ["DriverManager.getConnection("],
    "csharp": ["new SqlConnection(", "new NpgsqlConnection("],
}

def check_connection_per_request(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []

    for entry in file_tree:
        language = entry["language"]
        connect_sigs = CONNECT_SIGNATURES.get(language)
        if not connect_sigs:
            continue

        full_path = f"{root_path}/{entry['path']}"
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            if not any(sig in line for sig in connect_sigs):
                continue
            if not is_in_route_handler(lines, i, language):
                continue

            findings.append(Finding(
                file=entry["path"], line=i + 1,
                rule="connection-per-request", severity="high",
                message="Raw database connection opened inside a route handler instead of a shared "
                        "pool/engine created once at startup. Each request pays full connection "
                        "overhead and risks exhausting the database's connection limit under load.",
            ))

    return findings
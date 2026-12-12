# backend/engines/scalability/route_context.py
import re

DECORATOR_LOOKBACK = 12  # lines to check above a def/brace for route decorators/annotations

INDENT_BASED_LANGUAGES = {"python"}

FUNCTION_DEF_SIGNATURES = {
    "python": ["def ", "async def "],
    "javascript": ["function ", "function(", "=>"],
    "typescript": ["function ", "function(", "=>"],
    "go": ["func "],
    "rust": ["fn "],
    "php": ["function "],
    "ruby": ["def "],
    "java": ["public ", "private ", "protected "],
    "kotlin": ["fun "],
    "csharp": ["public ", "private ", "protected "],
}

ROUTE_SIGNATURES = {
    "python": [
        "@app.get", "@app.post", "@app.put", "@app.delete", "@app.patch", "@app.api_route",
        "@router.get", "@router.post", "@router.put", "@router.delete", "@router.patch", "@router.api_route",
        ".route(",
    ],
    "javascript": [
        "app.get(", "app.post(", "app.put(", "app.delete(", "app.patch(",
        "router.get(", "router.post(", "router.put(", "router.delete(", "router.patch(",
        "fastify.get(", "fastify.post(", "fastify.put(", "fastify.delete(",
        "hono.get(", "hono.post(",
        "export async function GET", "export async function POST",
        "export async function PUT", "export async function DELETE", "export async function PATCH",
        "export function GET", "export function POST",
        "export function PUT", "export function DELETE", "export function PATCH",
    ],
    "typescript": [
        "app.get(", "app.post(", "app.put(", "app.delete(", "app.patch(",
        "router.get(", "router.post(", "router.put(", "router.delete(", "router.patch(",
        "fastify.get(", "fastify.post(", "fastify.put(", "fastify.delete(",
        "hono.get(", "hono.post(",
        "@Get(", "@Post(", "@Put(", "@Delete(", "@Patch(",
        "export async function GET", "export async function POST",
        "export async function PUT", "export async function DELETE", "export async function PATCH",
        "export function GET", "export function POST",
        "export function PUT", "export function DELETE", "export function PATCH",
    ],
    "go": [".GET(", ".POST(", ".PUT(", ".DELETE(", ".PATCH(", "HandleFunc("],
    "rust": ["#[get(", "#[post(", "#[put(", "#[delete(", "#[patch("],
    "php": ["Route::get(", "Route::post(", "Route::put(", "Route::delete(", "Route::patch("],
    "ruby": ["get '", 'get "', "post '", 'post "', "put '", 'put "', "delete '", 'delete "', "patch '", 'patch "', "resources :"],
    "java": ["@GetMapping", "@PostMapping", "@PutMapping", "@DeleteMapping", "@PatchMapping", "@RequestMapping"],
    "kotlin": ["@GetMapping", "@PostMapping", "@PutMapping", "@DeleteMapping", "@PatchMapping", "@RequestMapping"],
    "csharp": ["[HttpGet", "[HttpPost", "[HttpPut", "[HttpDelete", "[HttpPatch"],
}

_DJANGO_VIEW_RE = re.compile(r"^(?:async\s+)?def\s+\w+\(\s*request\b")
_NON_FUNCTION_CONTROL_RE = re.compile(r"\b(?:if|else|for|while|switch|catch|try|finally|with)\b")
_TS_NEST_METHOD_RE = re.compile(r"@(?:Get|Post|Put|Delete|Patch)\(")
_RUBY_SINATRA_BLOCK_RE = re.compile(r"^(?:get|post|put|delete|patch)\s+['\"/].*\bdo\b")


def is_in_route_handler(lines: list[str], line_index: int, language: str) -> bool:
    if language in INDENT_BASED_LANGUAGES:
        return _climb_indent(lines, line_index, language)
    if language == "ruby":
        return _climb_ruby(lines, line_index)
    return _climb_braces(lines, line_index, language)


def _climb_indent(lines: list[str], line_index: int, language: str) -> bool:
    def_sigs = FUNCTION_DEF_SIGNATURES[language]
    route_sigs = ROUTE_SIGNATURES[language]
    floor = len(lines[line_index]) - len(lines[line_index].lstrip())

    for i in range(line_index - 1, -1, -1):
        stripped = lines[i].lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(lines[i]) - len(stripped)
        if indent < floor:
            if any(stripped.startswith(sig) for sig in def_sigs):
                if _DJANGO_VIEW_RE.match(stripped):
                    return True
                decorator_lines = []
                for j in range(i - 1, max(-1, i - DECORATOR_LOOKBACK - 1), -1):
                    prev = lines[j].lstrip()
                    if any(prev.startswith(sig) for sig in def_sigs) or prev.startswith("class "):
                        break
                    decorator_lines.append(lines[j])
                context = "".join(reversed(decorator_lines))
                return any(sig in context for sig in route_sigs)
            floor = indent  # not a def — climb past this block (if/for/try/with)
    return False


def _climb_ruby(lines: list[str], line_index: int) -> bool:
    route_sigs = ROUTE_SIGNATURES["ruby"]
    floor = len(lines[line_index]) - len(lines[line_index].lstrip())

    for i in range(line_index - 1, -1, -1):
        stripped = lines[i].lstrip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(lines[i]) - len(stripped)
        if indent < floor:
            if _RUBY_SINATRA_BLOCK_RE.match(stripped) or any(stripped.startswith(sig) for sig in route_sigs):
                return True
            if stripped.startswith("def "):
                context = "".join(lines[max(0, i - DECORATOR_LOOKBACK):i])
                if any(sig in context for sig in route_sigs):
                    return True
                # Rails controller action heuristic: def index/show/create/update/destroy inside *Controller
                for k in range(i - 1, -1, -1):
                    cls_line = lines[k].lstrip()
                    if cls_line.startswith("class ") and "Controller" in cls_line:
                        return True
                return False
            floor = indent
    return False


def _strip_comments_and_strings(line: str) -> str:
    """Strip // line comments and simple quoted literals so braces inside them aren't counted."""
    out = []
    in_quote = None
    escaped = False
    i = 0
    while i < len(line):
        ch = line[i]
        if escaped:
            escaped = False
            i += 1
            continue
        if in_quote:
            if ch == "\\":
                escaped = True
            elif ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
            break
        if ch in ("'", '"', "`"):
            in_quote = ch
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _header_context(lines: list[str], brace_line: int) -> str:
    collected = []
    start = max(0, brace_line - DECORATOR_LOOKBACK)
    for i in range(brace_line, start - 1, -1):
        line = lines[i]
        if i < brace_line:
            stripped = line.strip()
            if stripped.endswith("}") or stripped.endswith(";"):
                break
        collected.append(line)
    return "".join(reversed(collected))


def _climb_braces(lines: list[str], line_index: int, language: str) -> bool:
    def_sigs = FUNCTION_DEF_SIGNATURES.get(language, [])
    route_sigs = ROUTE_SIGNATURES.get(language, [])
    search_from = line_index

    while search_from >= 0:
        brace_line = _find_enclosing_brace_line(lines, search_from)
        if brace_line is None:
            return False

        context = _header_context(lines, brace_line)
        brace_text = lines[brace_line].strip()
        is_control_block = bool(_NON_FUNCTION_CONTROL_RE.match(brace_text))

        is_func_boundary = (not is_control_block) and (
            any(sig in context for sig in def_sigs)
            or (language in ("javascript", "typescript") and _TS_NEST_METHOD_RE.search(context) is not None)
        )
        if is_func_boundary:
            if any(sig in context for sig in route_sigs):
                return True

        search_from = brace_line - 1  # climb past inner block or non-route function
    return False


def _find_enclosing_brace_line(lines: list[str], from_index: int) -> int | None:
    depth = 0
    for i in range(from_index, -1, -1):
        cleaned = _strip_comments_and_strings(lines[i])
        for ch in reversed(cleaned):
            if ch == "}":
                depth += 1
            elif ch == "{":
                if depth == 0:
                    return i
                depth -= 1
    return None
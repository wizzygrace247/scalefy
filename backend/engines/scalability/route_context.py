# backend/engines/scalability/route_context.py

DECORATOR_LOOKBACK = 5  # lines to check above a def/brace for route decorators/annotations

INDENT_BASED_LANGUAGES = {"python"}

FUNCTION_DEF_SIGNATURES = {
    "python": ["def ", "async def "],
    "javascript": ["function ", "function("],
    "typescript": ["function ", "function("],
    "go": ["func "],
    "rust": ["fn "],
    "php": ["function "],
    "ruby": ["def "],
    "java": ["public ", "private ", "protected "],
    "kotlin": ["fun "],
    "csharp": ["public ", "private ", "protected "],
}

ROUTE_SIGNATURES = {
    "python": ["@app.get", "@app.post", "@app.put", "@app.delete", "@app.patch",
               "@router.get", "@router.post", "@router.put", "@router.delete", ".route("],
    "javascript": ["app.get(", "app.post(", "app.put(", "app.delete(",
                   "router.get(", "router.post(", "router.put(", "router.delete("],
    "typescript": ["app.get(", "app.post(", "router.get(", "router.post(",
                    "@Get(", "@Post(", "@Put(", "@Delete("],
    "go": [".GET(", ".POST(", ".PUT(", ".DELETE(", "HandleFunc("],
    "rust": ["#[get(", "#[post(", "#[put(", "#[delete("],
    "php": ["Route::get(", "Route::post(", "Route::put(", "Route::delete("],
    "ruby": ["get '", "post '", "put '", "delete '", "resources :"],
    "java": ["@GetMapping", "@PostMapping", "@PutMapping", "@DeleteMapping", "@RequestMapping"],
    "kotlin": ["@GetMapping", "@PostMapping", "@PutMapping", "@DeleteMapping", "@RequestMapping"],
    "csharp": ["[HttpGet", "[HttpPost", "[HttpPut", "[HttpDelete"],
}

def is_in_route_handler(lines: list[str], line_index: int, language: str) -> bool:
    if language in INDENT_BASED_LANGUAGES:
        return _climb_indent(lines, line_index, language)
    return _climb_braces(lines, line_index, language)


def _climb_indent(lines, line_index, language):
    def_sigs = FUNCTION_DEF_SIGNATURES[language]
    route_sigs = ROUTE_SIGNATURES[language]
    floor = len(lines[line_index]) - len(lines[line_index].lstrip())

    for i in range(line_index - 1, -1, -1):
        stripped = lines[i].lstrip()
        if not stripped:
            continue
        indent = len(lines[i]) - len(stripped)
        if indent < floor:
            if any(stripped.startswith(sig) for sig in def_sigs):
                context = "".join(lines[max(0, i - DECORATOR_LOOKBACK):i])
                return any(sig in context for sig in route_sigs)
            floor = indent  # not a def — climb past this block (if/for/try/with)
    return False


def _climb_braces(lines, line_index, language):
    def_sigs = FUNCTION_DEF_SIGNATURES.get(language, [])
    route_sigs = ROUTE_SIGNATURES.get(language, [])
    search_from = line_index

    while True:
        brace_line = _find_enclosing_brace_line(lines, search_from)
        if brace_line is None:
            return False

        context = "".join(lines[max(0, brace_line - DECORATOR_LOOKBACK):brace_line + 1])
        if any(sig in context for sig in def_sigs):
            return any(sig in context for sig in route_sigs)

        search_from = brace_line - 1  # not a function boundary (if/for/try/class) — climb past it


def _find_enclosing_brace_line(lines, from_index):
    depth = 0
    for i in range(from_index, -1, -1):
        for ch in reversed(lines[i]):
            if ch == "}":
                depth += 1
            elif ch == "{":
                if depth == 0:
                    return i
                depth -= 1
    return None
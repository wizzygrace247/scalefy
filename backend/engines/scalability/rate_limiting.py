# backend/engines/scalability/rate_limiting.py
import os
from engines.models import Finding

RATE_LIMIT_SIGNATURES = {
    # JavaScript / TypeScript
    "javascript": ["express-rate-limit", "rateLimit(", "rate-limit", "express-slow-down", "Ratelimit"],
    "typescript": ["express-rate-limit", "rateLimit(", "rate-limit", "express-slow-down", "@nestjs/throttler", "Ratelimit"],
    
    # Python
    "python": ["slowapi", "@limiter.limit", "flask-limiter", "django-ratelimit", "Limiter(", "FastAPILimiter", "RateLimiter", "ratelimit"],
    
    # Go
    "go": ["golang.org/x/time/rate", "github.com/ulule/limiter", "limiter.New", "rate.NewLimiter", "tollbooth"],
    
    # Rust
    "rust": ["governor", "tower_governor", "actix-web-limiter", "axum-governor"],
    
    # PHP
    "php": ["RateLimiter", "ThrottleRequests", "rate_limiter", "laravel-rate-limiter"],
    
    # Ruby
    "ruby": ["rack-attack", "Rack::Attack", "rate_limit", "sidekiq-throttled"],
    
    # Java / Kotlin
    "java": ["Bucket4j", "RateLimiter", "Resilience4j", "@RateLimiter"],
    "kotlin": ["Bucket4j", "RateLimiter", "Resilience4j", "@RateLimiter"],
    
    # C#
    "csharp": ["AspNetCoreRateLimit", "RateLimit", "AddRateLimiter"],
}

APP_ENTRY_SIGNATURES = {
    # JavaScript / TypeScript
    "javascript": ["express()", "createServer(", "fastify()", "Hono(", "new Hono(", "NextResponse", "createApp("],
    "typescript": ["express()", "createServer(", "fastify()", "Hono(", "new Hono(", "NestFactory.create", "createApp("],
    
    # Python
    "python": ["FastAPI()", "Flask(__name__)", "django.", "from django", "app = FastAPI", "app = Flask", "Sanic(", "Starlette("],
    
    # Go
    "go": ["gin.Default()", "gin.New()", "echo.New()", "fiber.New()", "mux.NewRouter()", "http.ListenAndServe"],
    
    # Rust
    "rust": ["HttpServer::new", "Router::new()", "axum::Router", "actix_web::App", "rocket::build"],
    
    # PHP
    "php": ["Laravel\\", "Illuminate\\Foundation\\Application", "new Application", "Route::", "app()->"],
    
    # Ruby
    "ruby": ["Rails.application", "Sinatra::Base", "Rack::Builder", "class Application < Rails::Application"],
    
    # Java / Kotlin
    "java": ["SpringApplication.run", "@SpringBootApplication", "SpringApplication"],
    "kotlin": ["SpringApplication.run", "@SpringBootApplication", "embeddedServer"],
    
    # C#
    "csharp": ["WebApplication.CreateBuilder", "Host.CreateDefaultBuilder", "builder.Build()", "app.Run()"],
}


def check_missing_rate_limiting(file_tree: list[dict], root_path: str) -> list[Finding]:
    app_entry = None
    rate_limiter_found = False

    for entry in file_tree:
        full_path = os.path.join(root_path, entry["path"])
        language = entry["language"]

        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        entry_signature = APP_ENTRY_SIGNATURES.get(language)
        rate_limit_signatures = RATE_LIMIT_SIGNATURES.get(language, [])

        for i, line in enumerate(lines, start=1):
            if app_entry is None and entry_signature and any(sig in line for sig in entry_signature):
                app_entry = (entry["path"], i)
            if any(sig in line for sig in rate_limit_signatures):
                rate_limiter_found = True

    if app_entry and not rate_limiter_found:
        file, line = app_entry
        return [Finding(
            file=file, line=line, rule="missing-rate-limiting", severity="high",
            message="No rate-limiting middleware detected anywhere in the codebase.",
        )]
    return []
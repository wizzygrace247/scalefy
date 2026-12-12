import os
from engines.models import Finding
from engines.scalability.route_context import is_in_route_handler

CONTEXT_WINDOW = 6

BLOCKING_CALL_SIGNATURES = {
    "python": ["smtp.send", "smtplib.SMTP(", "time.sleep(", "subprocess.run(", "subprocess.call("],
    "javascript": ["nodemailer.createTransport", "fs.readFileSync(", "execSync(", "Sync("],
    "typescript": ["nodemailer.createTransport", "fs.readFileSync(", "execSync(", "Sync("],
    "go": ["time.Sleep(", "exec.Command("],
    "rust": ["thread::sleep(", "process::Command::new("],
    "php": ["mail(", "sleep(", "exec("],
    "ruby": ["Net::SMTP", "sleep(", "system("],
    "java": ["Thread.sleep(", "Runtime.getRuntime().exec("],
    "kotlin": ["Thread.sleep(", "Runtime.getRuntime().exec("],
    "csharp": ["Thread.Sleep(", "Process.Start("],
}

BACKGROUND_TASK_SIGNATURES = {
    "python": ["BackgroundTasks", "celery", "@shared_task", "@app.task", "rq.Queue", "create_task("],
    "javascript": ["bullmq", "bull", "agenda", "worker_threads", "queue.add("],
    "typescript": ["bullmq", "bull", "agenda", "worker_threads", "queue.add("],
    "go": ["go func(", "asynq", "machinery"],
    "rust": ["tokio::spawn", "task::spawn"],
    "php": ["dispatch(", "Queue::push(", "Queueable"],
    "ruby": ["sidekiq", "perform_later", "ActiveJob", "resque"],
    "java": ["@Async", "ExecutorService", "CompletableFuture"],
    "kotlin": ["@Async", "ExecutorService", "CompletableFuture"],
    "csharp": ["Task.Run(", "IHostedService", "BackgroundService", "Hangfire"],
}

def check_sync_blocking_work(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []

    for entry in file_tree:
        language = entry["language"]
        blocking_sigs = BLOCKING_CALL_SIGNATURES.get(language)
        bg_sigs = BACKGROUND_TASK_SIGNATURES.get(language)
        if not blocking_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            if not any(sig in line for sig in blocking_sigs):
                continue

            if not is_in_route_handler(lines, i, language):
                continue

            window_start = max(0, i - CONTEXT_WINDOW)
            window_end = min(len(lines), i + CONTEXT_WINDOW + 1)
            window = "".join(lines[window_start:window_end])

            if not any(sig in window for sig in bg_sigs):
                findings.append(Finding(
                    file=entry["path"], line=i + 1,
                    rule="sync-blocking-work", severity="medium",
                    message="Blocking call (email/sleep/process) detected with no background-task or "
                            "queue signature nearby. If this runs inside a request handler, it will "
                            "hold the connection open for the full duration of the call.",
                ))

    return findings
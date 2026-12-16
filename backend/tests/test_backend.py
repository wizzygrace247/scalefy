import io
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from git.exc import GitCommandError  # noqa: E402

import main  # noqa: E402
from engines.scalability.pagination import check_missing_pagination  # noqa: E402
from engines.scalability.route_context import is_in_route_handler  # noqa: E402
from engines.scalability.sessions import check_in_memory_sessions  # noqa: E402
from services.apply_fix import _extract_code, apply_fix  # noqa: E402
from services.fix_promt import _build_template, _template_cache  # noqa: E402
from services.github_fetch import _validate_repo_url, fetch_github_repo  # noqa: E402
from services.normalize import normalize_file_tree  # noqa: E402
from services.zip_upload import extract_zip_upload  # noqa: E402


def _make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return buf.getvalue()


class BackendTests(unittest.TestCase):
    def setUp(self):
        main.app.dependency_overrides[main.get_current_user_id] = lambda: "test-user-123"
        self.client = TestClient(main.app)

    def tearDown(self):
        main.app.dependency_overrides.clear()

    def test_health(self):
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_scan_zip_and_workspace_cleanup(self):
        created_dirs = []
        orig_mkdtemp = tempfile.mkdtemp

        def tracking_mkdtemp(*args, **kwargs):
            d = orig_mkdtemp(*args, **kwargs)
            created_dirs.append(d)
            return d

        zip_bytes = _make_zip_bytes(
            {
                "app.js": (
                    b'const express = require("express");\n'
                    b"const app = express();\n"
                    b'app.get("/users", async (req, res) => {\n'
                    b"  const users = await User.find({});\n"
                    b"  res.json(users);\n"
                    b"});\n"
                )
            }
        )

        with (
            patch("services.sandbox.tempfile.mkdtemp", side_effect=tracking_mkdtemp),
            patch("main.check_usage_limit"),
            patch("main.increment_usage"),
            patch("main.generate_fix_prompt", return_value="Mock fix prompt"),
        ):
            resp = self.client.post(
                "/scan",
                files={"zip_file": ("app.zip", zip_bytes, "application/zip")},
            )

        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["file_count"], 1)
        rules = [f["rule"] for f in body["scalability"]["findings"]]
        self.assertIn("missing-rate-limiting", rules)
        self.assertIn("missing-pagination", rules)
        self.assertTrue(created_dirs)
        for d in created_dirs:
            self.assertFalse(os.path.exists(d), f"Workspace {d} was leaked")

    def test_scan_returns_findings_from_both_engines(self):
        zip_bytes = _make_zip_bytes(
            {
                "server.js": (
                    b'const express = require("express");\n'
                    b"const app = express();\n"
                    b'app.get("/users", async (req, res) => {\n'
                    b"  const users = await User.find({});\n"
                    b"  res.json(users);\n"
                    b"});\n"
                ),
                "Signup.tsx": (
                    b'gtag("config", "G-123");\n'
                    b'export function Signup() { return <input type="email" />; }\n'
                ),
            }
        )

        with (
            patch("main.check_usage_limit"),
            patch("main.increment_usage"),
            patch("main.generate_fix_prompt", return_value="Mock fix prompt"),
        ):
            response = self.client.post(
                "/scan",
                files={"zip_file": ("app.zip", zip_bytes, "application/zip")},
            )

        self.assertEqual(response.status_code, 200)
        body = response.json()
        scalability_rules = {item["rule"] for item in body["scalability"]["findings"]}
        risk_findings = body["risk_flags"]["findings"]
        risk_rules = {item["rule"] for item in risk_findings}
        self.assertIn("missing-rate-limiting", scalability_rules)
        self.assertIn("no-consent-flow-detected", risk_rules)
        self.assertIn("pii-without-consent", risk_rules)
        self.assertEqual(body["risk_flags"]["summary"]["total_findings"], len(risk_findings))

    def test_scan_rejects_bad_inputs_and_corrupt_zip(self):
        with patch("main.check_usage_limit"):
            resp_empty = self.client.post("/scan", data={"github_url": "   "})
            self.assertEqual(resp_empty.status_code, 400)

            resp_corrupt = self.client.post(
                "/scan",
                files={"zip_file": ("bad.zip", b"not-a-zip", "application/zip")},
            )
            self.assertEqual(resp_corrupt.status_code, 400)

    def test_zip_blocks_windows_backslash_traversal(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("..\\..\\evil.py", b"print(1)\n")
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            tmp.write(buf.getvalue())
            tmp_path = tmp.name
        try:
            with self.assertRaises(ValueError):
                extract_zip_upload(tmp_path)
        finally:
            os.remove(tmp_path)

    def test_github_url_validation(self):
        self.assertEqual(
            _validate_repo_url("  https://github.com/user/repo  "),
            "https://github.com/user/repo",
        )
        self.assertEqual(
            _validate_repo_url("github.com/user/repo/tree/main?tab=readme"),
            "https://github.com/user/repo",
        )
        self.assertEqual(
            _validate_repo_url("git@github.com:user/repo.git"),
            "https://github.com/user/repo.git",
        )
        for bad in [
            "file:///etc/passwd",
            "--upload-pack=evil",
            "http://localhost:8080/repo",
            "http://127.0.0.1/repo",
            "http://169.254.169.254/latest",
            "https://user:pass@github.com/a/b",
        ]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    _validate_repo_url(bad)

    def test_github_clone_falls_back_to_public_archive(self):
        with (
            patch("services.github_fetch.create_temp_workspace", return_value="clone-workspace"),
            patch("services.github_fetch.cleanup_workspace") as cleanup,
            patch(
                "services.github_fetch.Repo.clone_from",
                side_effect=GitCommandError("clone", 128),
            ),
            patch("services.github_fetch._download_github_archive", return_value="archive-workspace") as archive,
        ):
            result = fetch_github_repo("github.com/user/repo/tree/main")

        self.assertEqual(result, "archive-workspace")
        cleanup.assert_called_once_with("clone-workspace")
        archive.assert_called_once_with("https://github.com/user/repo")

    def test_route_context_js_ts_python_ruby(self):
        # Express arrow function + brace inside string literal
        js_lines = [
            'app.get("/x", async (req, res) => {\n',
            '  const msg = "{ not a block";\n',
            "  const items = await Item.find({});\n",
            "});\n",
        ]
        self.assertTrue(is_in_route_handler(js_lines, 2, "javascript"))

        # Next.js App Router
        next_lines = [
            "export async function GET(req: Request) {\n",
            "  const rows = await db.users.find();\n",
            "}\n",
        ]
        self.assertTrue(is_in_route_handler(next_lines, 1, "typescript"))

        # Multi-line FastAPI decorator (>5 lines)
        py_lines = [
            "@router.get(\n",
            '    "/items",\n',
            "    status_code=200,\n",
            "    tags=['items'],\n",
            "    summary='List items',\n",
            "    description='All items',\n",
            ")\n",
            "async def list_items():\n",
            "    return Item.objects.all()\n",
        ]
        self.assertTrue(is_in_route_handler(py_lines, 8, "python"))

        # Ruby Sinatra block
        rb_lines = [
            "get '/items' do\n",
            "  Item.all\n",
            "end\n",
        ]
        self.assertTrue(is_in_route_handler(rb_lines, 1, "ruby"))

    def test_engine_false_positive_fixes(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Caching redis shouldn't hide in-memory sessions
            app_py = Path(tmp) / "app.py"
            app_py.write_text(
                "import redis\n"
                "def handler(request):\n"
                "    request.session['u'] = 1\n"
                "    homepage = 'hi'\n"
                "    return User.objects.all()\n",
                encoding="utf-8",
            )
            # Uppercase .PY and minified .min.js handling
            upper_py = Path(tmp) / "UPPER.PY"
            upper_py.write_text("x = 1\n", encoding="utf-8")
            min_js = Path(tmp) / "bundle.min.js"
            min_js.write_text("app.get('/',()=>User.find({}))", encoding="utf-8")

            tree = normalize_file_tree(tmp)
            paths = {e["path"] for e in tree}
            self.assertEqual(paths, {"app.py", "UPPER.PY"})

            sess = check_in_memory_sessions(tree, tmp)
            self.assertEqual(len(sess), 1)
            pag = check_missing_pagination(tree, tmp)
            self.assertEqual(len(pag), 1)

    def test_fix_prompt_does_not_cache_transient_failure(self):
        _template_cache.clear()
        with patch("services.fix_promt._get_client", side_effect=RuntimeError("boom")):
            fallback = _build_template("missing-rate-limiting", "python")
        self.assertIn("{file}", fallback)
        self.assertNotIn("python:missing-rate-limiting", _template_cache)

    def test_apply_fix_extract_code_and_truncation_guard(self):
        extracted = _extract_code("Here is the fix:\n```python\nx = 1\n```\nDone.")
        self.assertEqual(extracted, "x = 1\n")

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a.py"
            target.write_text("x = 1\n", encoding="utf-8")
            fake_resp = SimpleNamespace(
                choices=[SimpleNamespace(finish_reason="length", message=SimpleNamespace(content="x = 2"))]
            )
            fake_client = SimpleNamespace(
                chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: fake_resp))
            )
            with patch("services.apply_fix._client", return_value=fake_client):
                with self.assertRaises(RuntimeError):
                    apply_fix(tmp, "a.py", 1, "missing-rate-limiting", "msg")
            # Original file should remain untouched when truncated
            self.assertEqual(target.read_text(encoding="utf-8"), "x = 1\n")


if __name__ == "__main__":
    unittest.main()

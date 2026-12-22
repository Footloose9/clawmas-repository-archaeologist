"""Regression tests for the judge console fixes (Windows git resolution, run state reset, UI copy)."""
import importlib.util
import io
from pathlib import Path
import os
import types
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location("judge_console", os.path.join(ROOT, "tools", "judge_console.py"))
jc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jc)


class JudgeConsoleTests(unittest.TestCase):
    def test_child_env_unbuffers_python_and_resolves_git(self):
        env = jc._child_env()
        self.assertEqual(env.get("PYTHONUNBUFFERED"), "1")
        first = env["PATH"].split(os.pathsep)[0]
        if jc.GIT_DIR:
            self.assertEqual(first, jc.GIT_DIR)
        self.assertTrue(os.path.exists(os.path.join(first, "git.exe" if os.name == "nt" else "git")))

    def test_run_job_finish_restores_button_in_script(self):
        js = Path(ROOT, "tools", "judge_console_assets", "app.js").read_text(encoding="utf-8")
        self.assertIn('$("runBtn").textContent = "▶ Run live analysis";', js)
        self.assertIn('$("graphEmpty").textContent = "The run did not finish — see telemetry.";', js)

    def test_console_page_exposes_hero_and_corpus(self):
        html = Path(ROOT, "tools", "judge_console_assets", "index.html").read_text(encoding="utf-8")
        for token in ('class="hero"', 'class="hero-walk"', 'id="corpus"', 'id="restoreOut"', 'id="proofOut"'):
            self.assertIn(token, html)
        css = Path(ROOT, "tools", "judge_console_assets", "style.css").read_text(encoding="utf-8")
        for sel in (".hero{", ".hero-walk", ".statgrid", ".factgrid{grid-template-columns:repeat(4,minmax(0,1fr))}"):
            self.assertIn(sel, css)


class JudgeConsoleGuardTests(unittest.TestCase):
    def handler(self, headers):
        h = jc.Handler.__new__(jc.Handler)
        h.headers = headers
        h.server = types.SimpleNamespace(server_port=8765)
        h.command = "POST"
        h.close_connection = False
        h.wfile = io.BytesIO()
        h.sent = []
        h.send_response = lambda status: h.sent.append(("status", status))
        h.send_header = lambda key, value: h.sent.append((key, value))
        h.end_headers = lambda: None
        return h

    def test_origin_guard_rejects_cross_origin_and_cross_site(self):
        ok = self.handler({"Origin": "http://127.0.0.1:8765", "Sec-Fetch-Site": "same-origin"})
        self.assertTrue(ok._origin_ok())
        self.assertFalse(self.handler({"Origin": "http://localhost:9999"})._origin_ok())
        self.assertFalse(self.handler({"Origin": "null"})._origin_ok())
        self.assertFalse(self.handler({"Sec-Fetch-Site": "cross-site"})._origin_ok())
        self.assertTrue(self.handler({})._origin_ok())

    def test_body_guard_rejects_bad_lengths_and_non_json(self):
        def body(raw=b"{}", length="2"):
            h = self.handler({"Content-Length": length})
            h.rfile = io.BytesIO(raw)
            return h._body()
        self.assertEqual(body(), {})
        for length in ("-1", "abc", "1000001"):
            with self.assertRaises(ValueError):
                body(length=length)
        with self.assertRaises(ValueError):
            body(raw=b"not json", length="8")

    def test_chunked_request_body_is_rejected(self):
        h = self.handler({"Transfer-Encoding": "chunked", "Content-Length": "2"})
        h.rfile = io.BytesIO(b"{}")
        with self.assertRaises(ValueError):
            h._body()

    def test_send_sets_security_headers_and_close_on_reject(self):
        h = self.handler({})
        h.close_connection = True
        h._send(403, b"no", "text/plain")
        headers = {k: v for k, v in h.sent if isinstance(k, str)}
        self.assertIn("Content-Security-Policy", headers)
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("Connection"), "close")

    def test_port_validator_rejects_out_of_range(self):
        self.assertEqual(jc._port("0"), 0)
        self.assertEqual(jc._port("65535"), 65535)
        for bad in ("-1", "65536", "abc"):
            with self.assertRaises(jc.argparse.ArgumentTypeError):
                jc._port(bad)


if __name__ == "__main__":
    unittest.main()

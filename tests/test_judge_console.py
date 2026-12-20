"""Regression tests for the judge console fixes (Windows git resolution, run state reset, UI copy)."""
import importlib.util
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = importlib.util.spec_from_file_location("judge_console", os.path.join(ROOT, "tools", "judge_console.py"))
jc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jc)


class JudgeConsoleTests(unittest.TestCase):
    def test_child_env_unbuffers_python_and_resolves_git(self):
        env = jc._child_env()
        self.assertEqual(env.get("PYTHONUNBUFFERED"), "1")
        gitdir = jc._resolve_git_dir()
        if gitdir:
            self.assertEqual(env["PATH"].split(os.pathsep)[0], gitdir)
            self.assertTrue(os.path.exists(os.path.join(gitdir, "git.exe" if os.name == "nt" else "git")))

    def test_run_job_finish_restores_button_in_script(self):
        js = open(os.path.join(ROOT, "tools", "judge_console_assets", "app.js"), encoding="utf-8").read()
        self.assertIn('$("runBtn").textContent = "▶ Run live analysis";', js)
        self.assertIn('$("graphEmpty").textContent = "The run did not finish — see telemetry.";', js)

    def test_console_page_exposes_hero_and_corpus(self):
        html = open(os.path.join(ROOT, "tools", "judge_console_assets", "index.html"), encoding="utf-8").read()
        for token in ('class="hero"', 'class="hero-walk"', 'id="corpus"', 'id="restoreOut"', 'id="proofOut"'):
            self.assertIn(token, html)
        css = open(os.path.join(ROOT, "tools", "judge_console_assets", "style.css"), encoding="utf-8").read()
        for sel in (".hero{", ".hero-walk", ".statgrid", ".factgrid{grid-template-columns:repeat(4,minmax(0,1fr))}"):
            self.assertIn(sel, css)


if __name__ == "__main__":
    unittest.main()

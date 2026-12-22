"""Contract tests for the shipped OpenClaw skill and its operator documentation."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "repository-archaeologist"
SKILL = SKILL_DIR / "SKILL.md"
INTERPRETATION = SKILL_DIR / "INTERPRETATION.md"
INTEGRATION = ROOT / "docs" / "OPENCLAW_INTEGRATION.md"
ARCHITECT = ROOT / "tools" / "restoration_architect.py"

DISPOSITIONS = (
    "restoration_candidate",
    "candidate_for_human_choice",
    "requires_human_merge_resolution",
    "archive_content_equivalent",
    "archive_no_restoration",
)


def _frontmatter(text):
    if not text.startswith("---\n"):
        raise AssertionError("missing YAML frontmatter")
    end = text.index("\n---", 4)
    fields = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.startswith(" "):
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields, text[end + 4:]


class OpenClawSkillTests(unittest.TestCase):
    def test_skill_has_valid_frontmatter(self):
        fields, body = _frontmatter(SKILL.read_text(encoding="utf-8"))
        self.assertEqual(fields.get("name"), "repository-archaeologist")
        description = fields.get("description", "")
        self.assertTrue(description)
        self.assertLessEqual(len(description), 1024)
        # The description tells the model when to trigger the skill.
        self.assertIn("Use when", description)
        self.assertTrue(body.lstrip().startswith("# "))

    def test_skill_names_the_engine_commands_and_fallbacks(self):
        text = SKILL.read_text(encoding="utf-8")
        for needle in ("ra --version", "ra dossier", "ra verify",
                       "tools/ra_cli.py", "INTERPRETATION.md",
                       "OPERATOR_BRIEF.md", "manifest.json", "RESTORATION.md",
                       "restoration/patches/"):
            self.assertIn(needle, text, needle)

    def test_skill_states_the_read_only_guardrails(self):
        text = SKILL.read_text(encoding="utf-8").lower()
        for phrase in ("read-only on the source", "git merge", "git push",
                       "git branch -d", "recommendation only",
                       "outside the repository", "source_repository_mutated",
                       "never estimate", "do not read, print or write environment variables"):
            self.assertIn(phrase, text, phrase)

    def test_skill_requires_exact_disposition_and_refuses_guessing(self):
        text = SKILL.read_text(encoding="utf-8")
        self.assertIn("`restoration.summary`", text)
        self.assertIn("never invent rows or counts", text.lower())
        self.assertIn("do not claim any result", text.lower())

    def test_skill_contains_no_credential_like_material(self):
        text = SKILL.read_text(encoding="utf-8")
        for pattern in (r"sk-[A-Za-z0-9]{8,}", r"(?i)authorization\s*:", r"(?i)password\s*=",
                        r"(?i)api[_-]?key\s*=", r"(?i)bearer\s+[A-Za-z0-9._-]{8,}"):
            self.assertIsNone(re.search(pattern, text), pattern)

    def test_skill_interpretation_is_shipped(self):
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("skills/repository-archaeologist/INTERPRETATION.md", pyproject)
        manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
        self.assertIn("recursive-include docs", manifest)
        self.assertIn("*.jsonl", manifest)

    def test_interpretation_documents_every_engine_disposition(self):
        source = ARCHITECT.read_text(encoding="utf-8")
        doc = INTERPRETATION.read_text(encoding="utf-8")
        for name in DISPOSITIONS:
            self.assertIn('"%s"' % name, source, "engine no longer emits " + name)
            self.assertIn("`%s`" % name, doc, "undocumented disposition " + name)

    def test_interpretation_documents_manifest_fields_the_skill_reads(self):
        doc = INTERPRETATION.read_text(encoding="utf-8")
        for field in ("disposition", "verification.re_derived_from_live_repository",
                      "restoration.summary", "restoration.patches", "auto_merge",
                      "auto_delete", "invariants.source_repository_mutated", "files"):
            self.assertIn(field, doc, field)

    def test_integration_doc_covers_install_run_and_recorded_evidence(self):
        text = INTEGRATION.read_text(encoding="utf-8")
        for needle in ("openclaw skills", "install", "openclaw agent",
                       "repository-archaeologist", "OPERATOR_BRIEF.md",
                       "Where OpenClaw fits", "pip install"):
            self.assertIn(needle, text, needle)


if __name__ == "__main__":
    unittest.main()

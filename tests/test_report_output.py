import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from report_output import write_report


class ReportOutputTests(unittest.TestCase):
    def test_reject_repository_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            target = root / "new.json"
            with self.assertRaises(ValueError):
                write_report(root, target, "{}")
            self.assertFalse(target.exists())

    def test_exclusive_external_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            target = root.parent / "report.json"
            write_report(root, target, "original")
            with self.assertRaises(FileExistsError):
                write_report(root, target, "replacement")
            self.assertEqual(target.read_text(), "original")

    def test_competing_writers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            target = root.parent / "report.json"
            barrier = Barrier(8)
            def attempt(i):
                payload = str(i) * 100000
                barrier.wait()
                try:
                    write_report(root, target, payload)
                    return payload
                except FileExistsError:
                    return None
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(attempt, range(8)))
            winners = [r for r in results if r is not None]
            self.assertEqual(len(winners), 1)
            self.assertEqual(target.read_text(), winners[0])
            self.assertEqual(list(root.parent.glob(".archaeology-*")), [])

    def test_interrupted_before_publication(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            target = root.parent / "report.json"
            with patch("report_output.os.fsync", side_effect=OSError("injected failure")):
                with self.assertRaisesRegex(OSError, "injected failure"):
                    write_report(root, target, "partial")
            self.assertFalse(target.exists())
            self.assertEqual(list(root.parent.glob(".archaeology-*")), [])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux confinement test")
    def test_publication_without_opening_filesystem_root(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            destination = root.parent / "report.json"
            actual_open = os.open

            def confined_open(path, *args, **kwargs):
                if Path(path) == Path("/"):
                    raise PermissionError("filesystem root descriptor denied")
                return actual_open(path, *args, **kwargs)

            with patch("report_output.os.open", side_effect=confined_open):
                write_report(root, destination, "confined")
            self.assertEqual(destination.read_text(), "confined")

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux descriptor test")
    def test_parent_relocation(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            parent = root.parent / "output"
            parent.mkdir()
            moved = root / "moved"
            original = os.fsync
            def relocate(fd):
                original(fd)
                parent.rename(moved)
                parent.mkdir()
            with patch("report_output.os.fsync", side_effect=relocate):
                with self.assertRaisesRegex(ValueError, "parent moved"):
                    write_report(root, parent / "report.json", "payload")
            self.assertFalse((moved / "report.json").exists())
            self.assertFalse((parent / "report.json").exists())

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux symlink test")
    def test_existing_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            evidence = root / "evidence"
            evidence.write_text("preserve")
            target = root.parent / "report.json"
            target.symlink_to(evidence)
            with self.assertRaises(FileExistsError):
                write_report(root, target, "replacement")
            self.assertEqual(evidence.read_text(), "preserve")

    def test_existing_hardlink(self):
        import os
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            root.mkdir()
            evidence = root / "evidence.txt"
            evidence.write_text("preserve")
            target = root.parent / "report.json"
            os.link(evidence, target)
            with self.assertRaises(FileExistsError):
                write_report(root, target, "replacement")
            self.assertEqual(evidence.read_text(), "preserve")

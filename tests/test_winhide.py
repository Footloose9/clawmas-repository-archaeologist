import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1] / "tools"))

import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import winhide


def _alive(pid):
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = wintypes.HANDLE
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.GetExitCodeProcess.restype = wintypes.BOOL
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.OpenProcess(0x1000 | 0x00100000, False, int(pid))
    if not h:
        return False
    code = wintypes.DWORD()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259  # STILL_ACTIVE


class WinHideTests(unittest.TestCase):
    def test_windows_hidden_flags_are_configured(self):
        if os.name != "nt":
            self.skipTest("Windows-only flags")
        self.assertTrue(winhide.NO_WINDOW)
        self.assertTrue(winhide._STARTUPINFO.dwFlags & subprocess.STARTF_USESHOWWINDOW)
        self.assertEqual(winhide._STARTUPINFO.wShowWindow, 0)

    def test_job_handle_closed_after_normal_completion(self):
        if os.name != "nt" or not winhide.JOB_OBJECTS:
            self.skipTest("job objects unavailable")
        p = winhide.Popen([sys.executable, "-c", "import time; time.sleep(0.1)"])
        self.assertTrue(p._job)
        self.assertEqual(p.wait(), 0)
        self.assertIsNone(p._job)

    def test_timeout_reaps_descendant_tree(self):
        """A timed-out run must not leave grandchildren behind."""
        if os.name != "nt" or not winhide.JOB_OBJECTS:
            self.skipTest("job objects unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pidfile = tmp / "grandchild.pid"
            script = tmp / "parent.py"
            script.write_text(
                "import subprocess, sys, time\n"
                "from pathlib import Path\n"
                "child = subprocess.Popen([sys.executable, '-c', "
                "'import time; time.sleep(300)'], creationflags=0x08000000)\n"
                "Path(sys.argv[1]).write_text(str(child.pid))\n"
                "time.sleep(300)\n", encoding="utf-8")
            with self.assertRaises(subprocess.TimeoutExpired):
                winhide.run([sys.executable, str(script), str(pidfile)],
                            timeout=2, capture_output=True, text=True)
            gpid = int(pidfile.read_text())
            deadline = time.time() + 5
            while time.time() < deadline and _alive(gpid):
                time.sleep(0.05)
            self.assertFalse(_alive(gpid), f"grandchild {gpid} survived timeout")


if __name__ == "__main__":
    unittest.main()

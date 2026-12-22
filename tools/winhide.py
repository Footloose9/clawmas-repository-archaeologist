"""Run console children hidden on Windows, with a kill-on-close job per child.

Every child launched through this helper:

* gets CREATE_NO_WINDOW plus STARTF_USESHOWWINDOW/SW_HIDE, so no console window
  flashes while a tool or test runner spawns git or Python; and
* on Windows is assigned to its own Job Object with
  JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.  When the child finishes, its job handle is
  closed by poll()/wait(); when a timeout or parent exit happens, the whole
  descendant tree (for example a Python worker plus its long-lived
  ``git cat-file --batch`` helper) is terminated instead of being orphaned.

If a host policy refuses job assignment the child still runs hidden; the
caller behaves exactly as before.  No external dependencies.
"""
import ctypes
import os
import subprocess

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
_STARTUPINFO = None
JOB_OBJECTS = False

if os.name == "nt":
    from ctypes import wintypes

    _STARTUPINFO = subprocess.STARTUPINFO()
    _STARTUPINFO.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    _STARTUPINFO.wShowWindow = 0

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000

    _kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    _kernel32.SetInformationJobObject.restype = wintypes.BOOL
    _kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    _kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, ctypes.c_uint]
    _kernel32.TerminateJobObject.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL

    def _new_job(process_handle):
        try:
            job = _kernel32.CreateJobObjectW(None, None)
            if not job:
                return None
            info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            ok = _kernel32.SetInformationJobObject(
                job, _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                ctypes.byref(info), ctypes.sizeof(info))
            if ok and _kernel32.AssignProcessToJobObject(
                    job, wintypes.HANDLE(int(process_handle))):
                return job
            _kernel32.CloseHandle(job)
            return None
        except Exception:
            return None

    JOB_OBJECTS = True


def _startupinfo():
    # Popen mutates startupinfo (std handle fields) during CreateProcess, so a
    # shared instance races when several threads spawn children at once.
    if _STARTUPINFO is None:
        return None
    info = subprocess.STARTUPINFO()
    info.dwFlags = _STARTUPINFO.dwFlags
    info.wShowWindow = _STARTUPINFO.wShowWindow
    return info


def _kwargs(kwargs):
    if NO_WINDOW:
        kwargs.setdefault("creationflags", NO_WINDOW)
        kwargs.setdefault("startupinfo", _startupinfo())
    if os.name == "nt":
        # Without close_fds, concurrent children inherit each other's pipe
        # handles and communicate() can wait forever for EOF.
        kwargs.setdefault("close_fds", True)
    return kwargs


class _HiddenPopen(subprocess.Popen):
    """Popen whose Windows child is in a kill-on-close job object."""

    _job = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if os.name == "nt":
            self._job = _new_job(self._handle)

    def _close_job(self, terminate=False):
        job = getattr(self, "_job", None)
        if not job:
            return
        self._job = None
        try:
            if terminate:
                _kernel32.TerminateJobObject(job, 1)
        finally:
            _kernel32.CloseHandle(job)

    def poll(self):
        rc = super().poll()
        if rc is not None:
            self._close_job()
        return rc

    def wait(self, timeout=None):
        rc = super().wait(timeout)
        if rc is not None:
            self._close_job()
        return rc

    def kill(self):
        if getattr(self, "_job", None):
            self._close_job(terminate=True)
        return super().kill()

    def terminate(self):
        if getattr(self, "_job", None):
            self._close_job(terminate=True)
            return None
        return super().terminate()


def Popen(*args, **kwargs):
    return _HiddenPopen(*args, **_kwargs(kwargs))


def run(*popenargs, input=None, capture_output=False, timeout=None, check=False, **kwargs):
    if input is not None:
        if kwargs.get("stdin") is not None:
            raise ValueError("stdin and input arguments may not both be used.")
        kwargs["stdin"] = subprocess.PIPE
    if capture_output:
        if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
            raise ValueError("stdout and stderr arguments may not be used with capture_output.")
        kwargs["stdout"] = subprocess.PIPE
        kwargs["stderr"] = subprocess.PIPE
    with _HiddenPopen(*popenargs, **_kwargs(kwargs)) as process:
        try:
            stdout, stderr = process.communicate(input, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            if os.name == "nt":
                exc.stdout, exc.stderr = process.communicate()
            else:
                process.wait()
            raise
        except BaseException:
            process.kill()
            raise
        retcode = process.poll()
        if check and retcode:
            raise subprocess.CalledProcessError(retcode, process.args,
                                                output=stdout, stderr=stderr)
    return subprocess.CompletedProcess(process.args, retcode, stdout, stderr)


def call(*popenargs, timeout=None, **kwargs):
    with _HiddenPopen(*popenargs, **_kwargs(kwargs)) as process:
        try:
            return process.wait(timeout=timeout)
        except BaseException:
            process.kill()
            process.wait()
            raise


def check_call(*popenargs, **kwargs):
    retcode = call(*popenargs, **kwargs)
    if retcode:
        cmd = kwargs.get("args")
        if cmd is None:
            cmd = popenargs[0]
        raise subprocess.CalledProcessError(retcode, cmd)
    return 0


def check_output(*popenargs, timeout=None, **kwargs):
    if "stdout" in kwargs:
        raise ValueError("stdout argument not allowed, it will be overridden.")
    if kwargs.get("input") is not None or kwargs.get("stdin") is not None:
        raise ValueError("check_output cannot be combined with input/stdin here; use run().")
    return run(*popenargs, stdout=subprocess.PIPE, timeout=timeout,
               check=True, **kwargs).stdout

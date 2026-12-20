"""Run console children without flashing terminal windows on Windows."""
import os
import subprocess

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
_STARTUPINFO = None
if os.name == "nt":
    _STARTUPINFO = subprocess.STARTUPINFO()
    _STARTUPINFO.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    _STARTUPINFO.wShowWindow = 0


def _kwargs(kwargs):
    if NO_WINDOW:
        kwargs.setdefault("creationflags", NO_WINDOW)
        kwargs.setdefault("startupinfo", _STARTUPINFO)
    return kwargs


def run(*args, **kwargs):
    return subprocess.run(*args, **_kwargs(kwargs))


def Popen(*args, **kwargs):
    return subprocess.Popen(*args, **_kwargs(kwargs))


def call(*args, **kwargs):
    return subprocess.call(*args, **_kwargs(kwargs))


def check_output(*args, **kwargs):
    return subprocess.check_output(*args, **_kwargs(kwargs))

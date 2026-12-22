"""Exclusive, complete report publication outside the examined repository."""
import os
import secrets
import sys
from pathlib import Path


def write_report(repo, destination, output):
    root = Path(repo).resolve(strict=True)
    target = Path(destination).absolute()
    parent = target.parent.resolve(strict=True)
    resolved = parent / target.name
    if resolved.is_relative_to(root):
        raise ValueError("Report destination must be outside examined repository")
    if sys.platform.startswith("linux"):
        return _publish_posix(root, parent, target.name, output)
    return _publish_portable(parent, target.name, output)


def _publish_posix(root, parent, name, output):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    # Open the already-resolved authorized directory directly. Opening '/' first
    # is both unnecessary and forbidden in some confined runtimes.
    fd = os.open(parent, flags)
    temp = ".archaeology-" + secrets.token_hex(16)
    created = False
    try:
        actual = Path(os.readlink("/proc/self/fd/" + str(fd)))
        if actual != parent or actual.is_relative_to(root):
            raise ValueError("Report parent changed during validation")
        raw = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                      0o600, dir_fd=fd)
        created = True
        with os.fdopen(raw, "w", encoding="utf-8", newline="") as stream:
            stream.write(output)
            stream.flush()
            os.fsync(stream.fileno())
        if Path(os.readlink("/proc/self/fd/" + str(fd))) != parent:
            raise ValueError("Report parent moved during publication")
        os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        os.fsync(fd)
    finally:
        try:
            if created:
                os.unlink(temp, dir_fd=fd)
        finally:
            os.close(fd)


def _publish_portable(parent, name, output):
    # Atomic no-overwrite publication on filesystems supporting hard links.
    # Path-based parent traversal is not equivalent to Linux descriptor anchoring.
    temp = parent / (".archaeology-" + secrets.token_hex(16))
    created = False
    try:
        raw = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        created = True
        with os.fdopen(raw, "w", encoding="utf-8", newline="") as stream:
            stream.write(output)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, parent / name)
    except FileExistsError as exc:
        raise FileExistsError(
            "output already exists; refusing to overwrite: %s" % (parent / name)
        ) from exc
    finally:
        if created:
            temp.unlink()

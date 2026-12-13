"""Hearing at once when a unit's cgroup comes or goes (#8).

A blocked *system* unit is matched by its own cgroup, so after a restart it
has a new one the table doesn't know yet. Polling every quarter of a second
left that long for it to get out; the kernel's inotify tells the plugin the
moment the folder is made. Linux only, through ctypes – where it can't be
had, wait() just sleeps and the polling carries on as before.
"""
import ctypes
import ctypes.util
import os
import select
import struct

IN_CREATE = 0x00000100
IN_DELETE = 0x00000200
IN_ONLYDIR = 0x01000000
IN_NONBLOCK = 0o4000
IN_CLOEXEC = 0o2000000

_libc = None


def _lib():
    global _libc
    if _libc is None:
        name = ctypes.util.find_library("c")
        _libc = ctypes.CDLL(name, use_errno=True) if name else False
    return _libc or None


class Watcher:
    """Folders watched for sub-folders made or removed."""

    def __init__(self, folders):
        self.fd = -1
        libc = _lib()
        if libc is None or not hasattr(libc, "inotify_init1"):
            return
        fd = libc.inotify_init1(IN_NONBLOCK | IN_CLOEXEC)
        if fd < 0:
            return
        watched = 0
        for folder in folders:
            if os.path.isdir(folder) and \
                    libc.inotify_add_watch(fd, os.fsencode(folder), IN_CREATE | IN_DELETE | IN_ONLYDIR) >= 0:
                watched += 1
        if watched:
            self.fd = fd
        else:
            os.close(fd)

    @property
    def active(self) -> bool:
        return self.fd >= 0

    def wait(self, timeout: float) -> list:
        """The names of the folders made or removed, waiting at most
        `timeout` seconds ([] when nothing happened)."""
        if not self.active:
            return []
        ready, _, _ = select.select([self.fd], [], [], timeout)
        if not ready:
            return []
        try:
            data = os.read(self.fd, 64 * 1024)
        except BlockingIOError:
            return []
        names, i = [], 0
        while i + 16 <= len(data):
            _wd, _mask, _cookie, size = struct.unpack_from("iIII", data, i)
            name = data[i + 16:i + 16 + size].split(b"\0", 1)[0].decode(errors="replace")
            if name:
                names.append(name)
            i += 16 + size
        return names

    def close(self):
        if self.active:
            os.close(self.fd)
            self.fd = -1

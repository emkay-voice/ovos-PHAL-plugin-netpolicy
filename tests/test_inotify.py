"""inotify tells at once when a unit's cgroup folder comes (#8)."""
import os
import threading
import time

from ovos_phal_plugin_netpolicy.inotify import Watcher


def test_a_new_folder_is_heard_at_once(tmp_path):
    w = Watcher([str(tmp_path)])
    if not w.active:                       # not Linux: polling carries on
        return
    threading.Timer(0.05, lambda: os.mkdir(tmp_path / "ovos-core.service")).start()
    t = time.monotonic()
    names = w.wait(2)
    assert names == ["ovos-core.service"] and time.monotonic() - t < 1
    assert w.wait(0.05) == []
    w.close()
    assert not w.active


def test_no_folders_no_watcher(tmp_path):
    w = Watcher([str(tmp_path / "missing")])
    assert not w.active and w.wait(0.01) == []

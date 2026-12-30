"""Tests use temporary directories and an in-memory flag backend, never chattr."""
import contextlib
import concurrent.futures
from unittest import mock
import hashlib
import io
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

import cas_manager as cm


class FakeFlags:
    def __init__(self):
        self.map = {}
        self.reject = set()

    def key(self, fd):
        st = os.fstat(fd)
        return st.st_dev, st.st_ino

    def get(self, fd):
        return self.map.get(self.key(fd), 0)

    def immutable(self, fd):
        key = self.key(fd)
        if key in self.reject:
            raise PermissionError("test: cannot make immutable")
        self.map[key] = self.get(fd) | cm.IMMUTABLE
        return self.map[key]


class ScannerTests(unittest.TestCase):
    def setUp(self):
        # Keep test files in the caller's workspace, not external locations.
        self.tmp = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name).resolve()
        self.a = self.base / "a"
        self.b = self.base / "b"
        self.a.mkdir()
        self.b.mkdir()
        drives = tuple(cm.Drive(n, str(p), str(p)) for n, p in (("a", self.a), ("b", self.b)))
        self.volumes = []
        for d in drives:
            st = os.stat(d.root)
            self.volumes.append(cm.Volume(d, st.st_dev, st.st_ino, f"test:{st.st_ino}"))
        self.cfg = cm.Config(str(self.base / "db.sqlite"), "sha256", 1, 60, 1, 100, drives)
        cm.initialize(self.cfg, self.volumes)
        self.flags = FakeFlags()
        self.calls = 0

    def hasher(self):
        self.calls += 1
        return hashlib.sha256()

    def worker(self, i, stop=None, hasher=None):
        v = self.volumes[i]
        return cm.Worker(self.cfg, v, stop or threading.Event(), self.flags,
                         hasher or self.hasher, verify_volume=lambda _: v)

    def db(self):
        return contextlib.closing(cm.connect(self.cfg.database, readonly=True))

    def test_hash_hardlinks_cross_drive_and_analysis(self):
        (self.a / "aa").mkdir()
        (self.a / "bb").mkdir()
        (self.b / "cc").mkdir()
        f = self.a / "aa" / "data"
        f.write_bytes(b"identical")
        os.link(f, self.a / "bb" / "hardlink")
        (self.a / "bb" / "duplicate").write_bytes(b"identical")
        (self.b / "cc" / "copy").write_bytes(b"identical")
        os.symlink("/does/not/exist", self.b / "cc" / "dangling")
        os.link(f, self.base / "external-link")
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.worker(1).run(), "complete")
        self.assertEqual(self.calls, 3)  # 4 names, 3 physical inodes
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM contents").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT count(*) FROM entries WHERE kind='file'").fetchone()[0], 4)
            self.assertEqual(c.execute("SELECT count(*) FROM entries WHERE kind='symlink'").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT count(*) FROM inodes WHERE (flags&16)=16").fetchone()[0], 3)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cm.analyze(self.cfg, 0)
        self.assertIn("cross-drive groups: 1", out.getvalue())
        self.assertIn("within drives: 9.0 B", out.getvalue())
        self.assertIn("across drives (after within-drive dedup): 9.0 B", out.getvalue())
        self.assertIn("Largest component sizes (top-level objects): 3", out.getvalue())
        self.assertIn("additional links outside scanned paths: 1", out.getvalue())
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.worker(1).run(), "complete")
        self.assertEqual(self.calls, 3)  # no content rereads

    def test_stop_and_resume(self):
        for i in range(5):
            (self.a / str(i)).write_bytes(bytes([i]) * 100)
        stop = threading.Event()
        def stop_after_first():
            h = self.hasher()
            if self.calls == 2:
                stop.set()
            return h
        self.assertEqual(self.worker(0, stop, stop_after_first).run(), "incomplete")
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inodes").fetchone()[0], 1)
        self.calls = 0
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.calls, 4)
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inodes").fetchone()[0], 5)

    def test_hard_crash_resumes_from_commit(self):
        import subprocess
        import sys
        # Child uses test flags only. The first file's committed row must survive
        # os._exit (no Python cleanup, no SQLite connection close).
        for i in range(3):
            (self.a / str(i)).write_bytes(bytes([i]))
        child = """import hashlib, os, sys, threading
import cas_manager as cm
from test_cas_manager import FakeFlags
root, db = sys.argv[1:]
st = os.stat(root)
d = cm.Drive('a',root,root)
v = cm.Volume(d,st.st_dev,st.st_ino,f'test:{st.st_ino}')
cfg = cm.Config(db,'sha256',1,60,1,100,(d,))
n = 0
def factory():
    global n
    n += 1
    if n == 2: os._exit(99)
    return hashlib.sha256()
cm.Worker(cfg,v,threading.Event(),FakeFlags(),factory,lambda _:v).run()
"""
        r = subprocess.run([sys.executable, "-c", child, str(self.a), self.cfg.database],
                           capture_output=True)
        self.assertEqual(r.returncode, 99, r.stderr.decode())
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inodes").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT status FROM drives WHERE name='a'").fetchone()[0],
                             "scanning")
        # Simulate the persistent immutable flag across processes.
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.calls, 2)

    def test_resume_reconciles_deleted_renamed_modified(self):
        a = self.a / "original"
        a.write_bytes(b"old")
        (self.a / "deleted").write_bytes(b"removed")
        self.assertEqual(self.worker(0).run(), "complete")
        a.rename(self.a / "new")
        (self.a / "new").write_bytes(b"new")
        (self.a / "deleted").unlink()
        self.assertEqual(self.worker(0).run(), "complete")
        with self.db() as c:
            self.assertEqual([r[0] for r in c.execute("SELECT path FROM entries")], [b"new"])
            self.assertEqual(c.execute("SELECT digest FROM inodes").fetchone()[0],
                             hashlib.sha256(b"new").digest())

    def test_immutable_failure_not_hashed_and_analysis_refuses(self):
        f = self.a / "protected"
        f.write_bytes(b"test")
        st = f.stat()
        self.flags.reject.add((st.st_dev, st.st_ino))
        self.assertEqual(self.worker(0).run(), "incomplete")
        self.assertEqual(self.calls, 0)
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inodes").fetchone()[0], 0)
            self.assertEqual(c.execute("SELECT count(*) FROM errors").fetchone()[0], 1)
        self.assertEqual(self.worker(1).run(), "complete")
        with self.assertRaises(cm.ScanError):
            cm.analyze(self.cfg, 0)
        self.flags.reject.clear()
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.calls, 1)

    def test_symlinks_non_utf8_names_special_files(self):
        name = os.fsencode(self.a) + b"/bad-\xff"
        with open(name, "wb") as f:
            f.write(b"x")
        os.symlink(os.fsencode(self.b), os.fsencode(self.a / "link"))
        os.mkfifo(self.a / "fifo")
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.calls, 1)
        with self.db() as c:
            self.assertEqual(dict(c.execute("SELECT path,kind FROM entries")),
                             {b"bad-\xff": "file", b"link": "symlink", b"fifo": "special"})

    def test_time_checkpoint(self):
        (self.a / "one").write_bytes(b"file")
        self.cfg = cm.dataclasses.replace(self.cfg, commit_files=9999, commit_seconds=.001)
        w = self.worker(0)
        with contextlib.closing(cm.connect(self.cfg.database)) as c:
            w.c = c
            w.begin()
            w.last -= 1
            fd = os.open(self.a, cm.DIR_FLAGS)
            try:
                w.file(fd, b"one", b"one", os.stat(self.a / "one"))
            finally:
                os.close(fd)
            # If time threshold was reached before this file was buffered, force
            # elapsed time on the next checkpoint to test the time trigger.
            w.last -= 1
            w.checkpoint()
            with self.db() as r:
                self.assertEqual(r.execute("SELECT count(*) FROM inodes").fetchone()[0], 1)

    def test_identity_change_and_missing_mount(self):
        with self.assertRaises(cm.ScanError):
            cm.inspect_volume(self.volumes[0].drive)
        bad = cm.dataclasses.replace(self.volumes[0], identity="new filesystem")
        with self.assertRaises(cm.ScanError):
            cm.initialize(self.cfg, [bad, self.volumes[1]])

    def test_concurrent_workers(self):
        for root in (self.a, self.b):
            for i in range(25):
                (root / str(i)).write_bytes(bytes([i]) * 100)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(self.worker(i).run) for i in range(2)]
            self.assertEqual([j.result() for j in jobs], ["complete", "complete"])
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inodes").fetchone()[0], 50)
            self.assertEqual(c.execute("SELECT count(*) FROM contents").fetchone()[0], 25)

    def test_dry_run_never_creates_database(self):
        cfg = cm.dataclasses.replace(self.cfg, database=str(self.base / "not-created.sqlite"))
        with mock.patch.object(cm, "preflight", return_value=self.volumes):
            self.assertEqual(cm.run_scan(cfg, False), 0)
        self.assertFalse(Path(cfg.database).exists())

    def test_lock(self):
        with cm.scan_lock(self.cfg.database):
            with self.assertRaises(cm.ScanError):
                with cm.scan_lock(self.cfg.database):
                    pass


if __name__ == "__main__":
    unittest.main(verbosity=2)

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


def reference_btrh(data):
    """Reference algorithm supplied by user, using full leaf list + zero padding."""
    import math
    leaves = [hashlib.sha256(data[i:i+16384]).digest()
              for i in range(0, len(data), 16384)]
    if not leaves:
        return None  # BEP 52 has no pieces root for empty files.
    leaves += [bytes(32)] * (2**math.ceil(math.log2(len(leaves))) - len(leaves))
    while len(leaves) != 1:
        leaves = [hashlib.sha256(leaves[i] + leaves[i+1]).digest()
                  for i in range(0, len(leaves), 2)]
    return leaves[0]


class BitTorrentRootTests(unittest.TestCase):
    def test_reference_leaf_boundary_cases(self):
        import random
        rng = random.Random(1837)
        block = cm.BitTorrentRoot.block_size
        sizes = [0, 1, 31, 32, 64, block-1, block, block+1]
        sizes += [n * block + d for n in (2,3,4,5,7,8,9,15,16,17,31,32,33,65)
                  for d in (-1, 0, 1)]
        for size in sizes:
            with self.subTest(size=size):
                data = rng.randbytes(size)
                h = cm.BitTorrentRoot()
                h.update(data)
                self.assertEqual(h.digest(), reference_btrh(data))
                self.assertEqual(h.digest(), reference_btrh(data))
                self.assertLessEqual(len(h._frontier), (size//block).bit_length())
                self.assertLess(len(h._tail), block)

    def test_random_fragmented_updates_and_snapshot(self):
        import random
        rng = random.Random(4829)
        data = rng.randbytes(77*16384+133)
        h = cm.BitTorrentRoot()
        pos = 0
        while pos < len(data):
            size = rng.randint(1, 35000)
            h.update(memoryview(data)[pos:pos+size])
            pos += size
            if rng.randrange(8) == 0:
                self.assertEqual(h.digest(), reference_btrh(data[:pos]))
        self.assertEqual(h.digest(), reference_btrh(data))
        h.update(b"extra")
        self.assertEqual(h.hexdigest(), reference_btrh(data+b"extra").hex())

    def test_single_leaf_root_is_plain_sha256(self):
        h = cm.BitTorrentRoot()
        self.assertIsNone(h.digest())
        h.update(b"abc")
        self.assertEqual(h.hexdigest(), hashlib.sha256(b"abc").hexdigest())

    def test_padding_uses_raw_zero_leaf(self):
        chunks = [b"a"*16384, b"b"*16384, b"c"]
        leaves = [hashlib.sha256(x).digest() for x in chunks]
        expected = hashlib.sha256(
            hashlib.sha256(leaves[0]+leaves[1]).digest()
            + hashlib.sha256(leaves[2]+bytes(32)).digest()).digest()
        h = cm.BitTorrentRoot()
        for x in chunks:
            h.update(x)
        self.assertEqual(h.digest(), expected)

    def test_large_padding_is_logarithmic(self):
        # 513 leaves require 511 zero leaves in the reference implementation.
        h = cm.BitTorrentRoot()
        block = b"z"*16384
        for _ in range(513):
            h.update(block)
        self.assertLessEqual(len(h._frontier), 10)
        self.assertEqual(h.digest(), reference_btrh(block*513))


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


class FakeProgress:
    def __init__(self):
        self.n = 0
        self.updates = []
        self.messages = []
        self.status = None

    def advance(self, count):
        self.n += count
        self.updates.append(count)

    def report(self, worker, status=None):
        if status is not None:
            self.status = status

    def write(self, message):
        self.messages.append(message)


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
        self.cfg = cm.Config(str(self.base / "db.sqlite"), ("sha256", "sha1", "md5"),
                             1, 60, 1, 100, drives)
        self.factory = cm.get_hash_factory(self.cfg.algorithms)
        cm.initialize(self.cfg, self.volumes)
        self.flags = FakeFlags()
        self.calls = 0

    def hasher(self):
        self.calls += 1
        return self.factory()

    def worker(self, i, stop=None, hasher=None, progress=None):
        v = self.volumes[i]
        return cm.Worker(self.cfg, v, stop or threading.Event(), self.flags,
                         hasher or self.hasher, verify_volume=lambda _: v, progress=progress)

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
            self.assertEqual(c.execute("SELECT count(*) FROM hashes").fetchone()[0], 9)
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
cfg = cm.Config(db,('sha256','sha1','md5'),1,60,1,100,(d,))
base_factory = cm.get_hash_factory(cfg.algorithms)
n = 0
def factory():
    global n
    n += 1
    if n == 2: os._exit(99)
    return base_factory()
cm.Worker(cfg,v,threading.Event(),FakeFlags(),factory,lambda _:v).run()
"""
        r = subprocess.run([sys.executable, "-c", child, str(self.a), self.cfg.database],
                           capture_output=True)
        self.assertEqual(r.returncode, 99, r.stderr.decode())
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM inodes").fetchone()[0], 1)
            self.assertEqual(c.execute("SELECT count(*) FROM hashes").fetchone()[0], 3)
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
            self.assertEqual(c.execute("SELECT digest FROM hashes WHERE algorithm='sha256'").fetchone()[0],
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

    def test_parallel_hashes_one_read_per_chunk(self):
        data = (b"example content\0" * 200000) + b"tail"
        f = self.a / "big"
        f.write_bytes(data)
        os.link(f, self.a / "alias")
        worker = self.worker(0)
        self.assertEqual(worker.run(), "complete")
        self.assertIsNotNone(worker.hash_pool)  # parallel branch exercised
        self.assertEqual(worker.read_bytes, len(data))
        self.assertEqual(self.calls, 1)
        with self.db() as c:
            digests = dict(c.execute("SELECT algorithm,digest FROM hashes"))
            for a in self.cfg.algorithms:
                self.assertEqual(digests[a], hashlib.new(a, data).digest())
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.calls, 1)

    def test_lookup_and_conflicting_weaker_hash(self):
        for root in (self.a, self.b):
            (root / "file").write_bytes(b"same")
        os.link(self.a / "file", self.a / "alias")
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.worker(1).run(), "complete")
        h = hashlib.sha256(b"same").hexdigest()
        md5 = hashlib.md5(b"same").hexdigest()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cm.lookup(self.cfg, [f"md5:{md5}", f"sha-256:{h}"])
        self.assertEqual(len(out.getvalue().splitlines()), 3)
        self.assertIn("alias", out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cm.lookup(self.cfg, [f"sha256:{h}", "md5:" + "00"*16])
        self.assertEqual(out.getvalue(), "")
        with self.assertRaises(cm.ScanError):
            cm.parse_hash(h)
        with self.assertRaises(cm.ScanError):
            cm.parse_hash("sha1:1234")
        # Simulate a contradictory secondary digest; analysis must not silently
        # report the inodes as identical just because the strongest matches.
        with contextlib.closing(cm.connect(self.cfg.database)) as c:
            c.execute("UPDATE hashes SET digest=? WHERE algorithm='md5' AND drive='a'",
                      (bytes(16),))
        with self.assertRaisesRegex(cm.ScanError, "Conflicting"):
            cm.analyze(self.cfg, 0)

    def test_comparison_policy(self):
        a = {a: hashlib.new(a,b"abc").digest() for a in self.cfg.algorithms}
        b = a.copy()
        self.assertEqual(cm.compare_hashes(a,b), ("match","sha256"))
        b["sha256"] = bytes(32)
        self.assertEqual(cm.compare_hashes(a,b), ("mismatch","sha256"))
        b["sha256"] = a["sha256"]
        b["md5"] = bytes(16)
        self.assertEqual(cm.compare_hashes(a,b), ("conflict","sha256"))
        self.assertEqual(cm.compare_hashes(a,{"md5":a["md5"]}), ("candidate","md5"))
        self.assertEqual(cm.compare_hashes(a,{"blake3-256":bytes(32)}), ("unknown",None))

    def test_missing_hash_set_rehashes_and_orphan_hashes_pruned(self):
        f = self.a / "file"
        f.write_bytes(b"data")
        self.assertEqual(self.worker(0).run(), "complete")
        with contextlib.closing(cm.connect(self.cfg.database)) as c:
            c.execute("DELETE FROM hashes WHERE algorithm='md5'")
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.calls, 2)
        f.unlink()
        self.assertEqual(self.worker(0).run(), "complete")
        with self.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM hashes").fetchone()[0], 0)

    def test_algorithms_and_schema_validation(self):
        self.assertEqual(cm.normalize_algorithms(["MD5","SHA-256","BLAKE3","SHA-1"]),
                         ("sha256","blake3-256","sha1","md5"))
        with self.assertRaises(cm.ScanError):
            cm.normalize_algorithms(["sha256","SHA-256"])
        with self.assertRaises(cm.ScanError):
            cm.initialize(cm.dataclasses.replace(self.cfg, algorithms=("sha512",)), self.volumes)
        # Old schema is simply rejected; no migration is attempted.
        old = cm.dataclasses.replace(self.cfg, database=str(self.base / "old.sqlite"))
        with contextlib.closing(cm.connect(old.database)) as c:
            c.execute("CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT)")
            c.execute("INSERT INTO meta VALUES('schema_version','1')")
        with self.assertRaises(cm.ScanError):
            cm.initialize(old,self.volumes)

    def test_optional_stdlib_algorithms(self):
        factories = cm.get_hash_factory(tuple(a for a in cm.HASH_PRIORITY if a!="blake3-256"))
        for a,h in factories().items():
            h.update(b"abc")
            self.assertEqual(len(h.digest()),cm.HASH_LENGTHS[a])

    def test_real_blake3_if_installed(self):
        try:
            import blake3
        except ImportError:
            self.skipTest("optional blake3 package unavailable")
        h = cm.get_hash_factory(("blake3-256",))()["blake3-256"]
        h.update(b"abc")
        self.assertEqual(h.hexdigest(),
                         "6437b3ac38465133ffb63b75273a8db548c558465d79db03fd359c6cd5bd9d85")

    def use_btrh_config(self, algorithms):
        self.cfg = cm.dataclasses.replace(self.cfg, algorithms=algorithms,
                 database=str(self.base / "btrh.sqlite"))
        cm.initialize(self.cfg, self.volumes)
        self.factory = cm.get_hash_factory(algorithms)

    def test_btrh_in_complete_hash_set_and_resume(self):
        self.use_btrh_config(("sha256","btrh","md5"))
        data = bytes(range(251))*5000 + b"tail"
        f = self.a / "file"
        f.write_bytes(data)
        os.link(f,self.a / "alias")
        (self.a / "empty").touch()
        (self.b / "copy").write_bytes(data)
        (self.b / "empty").touch()
        w = self.worker(0)
        self.assertEqual(w.run(), "complete")
        self.assertEqual(w.read_bytes, len(data))
        self.assertIsNotNone(w.hash_pool)
        self.assertEqual(self.worker(1).run(), "complete")
        with self.db() as c:
            rows = c.execute("""SELECT i.size,h.algorithm,h.digest
                FROM hashes h JOIN inodes i ON i.drive=h.drive AND i.inode=h.inode
                WHERE h.algorithm='btrh' ORDER BY i.size""").fetchall()
            self.assertEqual([(r[0],r[2]) for r in rows],
                             [(0,None),(0,None),(len(data),reference_btrh(data)),
                              (len(data),reference_btrh(data))])
            self.assertEqual(c.execute("SELECT count(*) FROM hashes").fetchone()[0],12)
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.worker(1).run(), "complete")
        self.assertEqual(self.calls, 4)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cm.lookup(self.cfg, ["btrh:"+reference_btrh(data).hex()], size=len(data))
        self.assertEqual(len(out.getvalue().splitlines()),3)
        with contextlib.redirect_stdout(io.StringIO()):
            cm.analyze(self.cfg,0)

    def test_btrh_primary_empty_and_cross_size_collision(self):
        self.use_btrh_config(("btrh",))
        # A two-leaf root can equal the root of a distinct 64-byte file whose
        # bytes are the two leaf digests. The metadata size disambiguates it.
        data = b"x"*16384+b"y"
        short = hashlib.sha256(data[:16384]).digest()+hashlib.sha256(data[16384:]).digest()
        self.assertEqual(reference_btrh(data),reference_btrh(short))
        (self.a / "long").write_bytes(data)
        (self.a / "empty").touch()
        (self.b / "short").write_bytes(short)
        (self.b / "empty").touch()
        self.assertEqual(self.worker(0).run(), "complete")
        self.assertEqual(self.worker(1).run(), "complete")
        with self.db() as c:
            # Empty files form one zero-byte content group; different-size
            # equal roots form separate groups.
            self.assertEqual(c.execute("SELECT count(*) FROM contents").fetchone()[0],3)
        with contextlib.redirect_stdout(io.StringIO()):
            cm.analyze(self.cfg,0)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cm.lookup(self.cfg, ["btrh:"+reference_btrh(data).hex()],size=len(data))
        self.assertIn("long",out.getvalue())
        self.assertNotIn("short",out.getvalue())
        self.assertEqual(len(out.getvalue().splitlines()),1)

    def test_btrh_aliases_and_nullable_comparator(self):
        self.assertEqual(cm.canonical_algorithm("bittorrent-v2-root"),"btrh")
        self.assertEqual(cm.canonical_algorithm("bt2"),"btrh")
        empty_sha = hashlib.sha256(b"").digest()
        self.assertEqual(cm.compare_hashes({"sha256":empty_sha,"btrh":None},
                                           {"sha256":empty_sha,"btrh":None}),
                         ("match","sha256"))
        self.assertEqual(cm.compare_hashes({"btrh":None},{"btrh":None}),("unknown",None))
        with self.assertRaises(cm.ScanError):
            cm.compare_hashes({"btrh":None},{"btrh":bytes(32)})

    def test_progress_unique_inode_bytes_across_commits_and_resume(self):
        # Both between-commit (SQLite) and within-batch (bounded set) aliases.
        data = b"abc" * 800000
        (self.a/"a").write_bytes(data)
        os.link(self.a/"a",self.a/"alias1")
        os.link(self.a/"a",self.a/"alias2")
        (self.a/"small").write_bytes(b"small")
        (self.a/"empty").touch()
        expected = len(data)+5
        for batch in (1, 9999):
            with self.subTest(batch=batch):
                self.cfg = cm.dataclasses.replace(self.cfg, commit_files=batch)
                p = FakeProgress()
                w = self.worker(0, progress=p)
                self.assertEqual(w.run(), "complete")
                self.assertEqual(p.n, expected)
                self.assertEqual(p.status, "complete")
                self.assertLessEqual(max(p.updates), len(data))
                # Resume: all regular file hashes are now cached.
                p2 = FakeProgress()
                w2 = self.worker(0,progress=p2)
                self.assertEqual(w2.run(), "complete")
                self.assertEqual(p2.n,expected)
                self.assertEqual(w2.read_bytes,0)
                self.assertEqual(w2.cached_bytes,expected)
        self.assertEqual(self.calls,3)  # two nonempty and one empty inode

    def test_progress_errors_dont_hide_logs_or_completion(self):
        f = self.a/"bad"
        f.write_bytes(b"test")
        st = f.stat()
        self.flags.reject.add((st.st_dev,st.st_ino))
        p = FakeProgress()
        self.assertEqual(self.worker(0,progress=p).run(),"incomplete")
        self.assertEqual(p.n,0)
        self.assertEqual(p.status,"incomplete")
        self.assertTrue(any("cannot make immutable" in m for m in p.messages))

    def test_approx_total_statvfs_used(self):
        from types import SimpleNamespace
        sv = SimpleNamespace(f_blocks=1000,f_bfree=400,f_bavail=380,f_frsize=4096)
        self.assertEqual(cm.filesystem_used_bytes(sv),600*4096)

    def test_tqdm_multi_drive_scan_and_no_commit_lines(self):
        try:
            from tqdm import tqdm
        except ImportError:
            self.skipTest("tqdm package unavailable")
        class Terminal(io.StringIO):
            def isatty(self):
                return True
        terminal = Terminal()
        (self.a/"one").write_bytes(b"a"*100)
        (self.b/"two").write_bytes(b"b"*200)
        real_worker = cm.Worker
        constructed = []
        def create_worker(cfg,v,stop,flags,hasher,progress=None):
            w = real_worker(cfg,v,stop,flags,hasher,verify_volume=lambda _:v,
                            progress=progress)
            constructed.append(w)
            return w
        old_umask = os.umask(0o077)
        try:
            with mock.patch.object(cm, "preflight", return_value=self.volumes), \
                 mock.patch.object(cm.os, "geteuid", return_value=0), \
                 mock.patch.object(cm, "LinuxFlags", return_value=self.flags), \
                 mock.patch.object(cm, "Worker", side_effect=create_worker), \
                 mock.patch.object(cm.sys, "stderr", terminal):
                self.assertEqual(cm.run_scan(self.cfg, True), 0)
        finally:
            os.umask(old_umask)
        self.assertEqual(len(constructed),2)
        self.assertEqual([w.progress.bar.n for w in constructed],[100,200])
        self.assertEqual([w.progress.bar.total for w in constructed],
                         [cm.filesystem_used_bytes(os.statvfs(v.drive.root)) for v in self.volumes])
        self.assertTrue(all(w.progress.bar.disable for w in constructed)) # closed
        rendered = terminal.getvalue()
        self.assertIn("COMPLETE",rendered)
        self.assertIn("approximate scan total",rendered)
        self.assertNotIn("committed:",rendered)
        with self.db() as c:
            self.assertEqual(c.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()[0],"3")

    def test_lock(self):
        with cm.scan_lock(self.cfg.database):
            with self.assertRaises(cm.ScanError):
                with cm.scan_lock(self.cfg.database):
                    pass


if __name__ == "__main__":
    unittest.main(verbosity=2)

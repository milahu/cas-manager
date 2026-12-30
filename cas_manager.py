#!/usr/bin/env python3
"""Phase 1: a persistent, inode-aware Linux CAS inventory. No move/delete/dedup."""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import dataclasses
import fcntl
import hashlib
import itertools
import os
from pathlib import Path
import platform
import re
import signal
import sqlite3
import stat
import struct
import subprocess
import sys
import threading
import time
import tomllib
import uuid

SCHEMA_VERSION = "3"
IMMUTABLE = 0x10
# Linux asm-generic _IOR/_IOW('f', nr, long). Kernel reads/writes an int.
LONG_SIZE = struct.calcsize("@l")
FS_IOC_GETFLAGS = (2 << 30) | (LONG_SIZE << 16) | (ord("f") << 8) | 1
FS_IOC_SETFLAGS = (1 << 30) | (LONG_SIZE << 16) | (ord("f") << 8) | 2
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
FILE_FLAGS = (os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
              | os.O_NOATIME)
PRINT_LOCK = threading.Lock()


# Fixed precedence, strongest first; ties are a deterministic policy rather
# than a claim that one equally strong algorithm is intrinsically superior.
HASH_LENGTHS = {
    "sha3-512": 64, "sha512": 64, "blake2b-512": 64,
    "sha384": 48, "sha3-256": 32, "sha256": 32,
    "blake3-256": 32, "blake2b-256": 32, "btrh": 32, "sha1": 20, "md5": 16,
}
HASH_PRIORITY = tuple(HASH_LENGTHS)
WEAK_HASHES = {"sha1", "md5"}
DEFAULT_ALGORITHMS = ("sha256", "sha1", "md5", "blake3-256", "btrh")
PARALLEL_MIN_BYTES = 256 * 1024


class ScanError(Exception):
    pass


class Stopped(Exception):
    pass


def log(msg):
    with PRINT_LOCK:
        print(msg, file=sys.stderr, flush=True)


def human(n):
    v = float(n)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB", "PiB"):
        if v < 1024 or unit == "PiB":
            return f"{v:,.1f} {unit}"
        v /= 1024


def display(p):
    return repr(os.fsdecode(p))


@dataclasses.dataclass(frozen=True)
class Drive:
    name: str
    root: str
    mount: str
    uuid: str | None = None


@dataclasses.dataclass(frozen=True)
class Config:
    database: str
    algorithms: tuple[str, ...]
    commit_files: int
    commit_seconds: float
    chunk_mib: int
    max_errors: int
    drives: tuple[Drive, ...]
    hash_workers: int = 2

    @property
    def primary_algorithm(self):
        return next(a for a in HASH_PRIORITY if a in self.algorithms)

    @property
    def algorithm_key(self):
        return ",".join(a for a in HASH_PRIORITY if a in self.algorithms)


@dataclasses.dataclass(frozen=True)
class Volume:
    drive: Drive
    device: int
    root_inode: int
    identity: str


def abs_path(s):
    if not isinstance(s, str) or not os.path.isabs(s):
        raise ScanError(f"Expected an absolute path, got {s!r}")
    return os.path.realpath(s)


def inside(path, parent):
    return os.path.commonpath([path, parent]) == parent


def load_config(path):
    with open(path, "rb") as f:
        data = tomllib.load(f)
    s = data["scanner"]
    drives = tuple(Drive(d["name"], abs_path(d["root"]), abs_path(d["mount"]),
                         d.get("uuid")) for d in data["drives"])
    if "algorithm" in s:
        raise ScanError('Use algorithms = ["sha256", "sha1", "md5", "blake3-256", "btrh"], not algorithm')
    algorithms = normalize_algorithms(s.get("algorithms", list(DEFAULT_ALGORITHMS)))
    cfg = Config(abs_path(s["database"]), algorithms,
                 s.get("commit_files", 1000), s.get("commit_seconds", 60),
                 s.get("chunk_mib", 8), s.get("max_errors", 100), drives,
                 s.get("hash_workers", 2))
    for n in ("commit_files", "chunk_mib", "max_errors", "hash_workers"):
        if type(getattr(cfg, n)) is not int or getattr(cfg, n) <= 0:
            raise ScanError(f"{n} must be a positive integer")
    if (type(cfg.commit_seconds) not in (int, float)
            or not 0 < cfg.commit_seconds < float("inf")):
        raise ScanError("commit_seconds must be finite and positive")
    if not drives or len({d.name for d in drives}) != len(drives):
        raise ScanError("Configure at least one drive with distinct names")
    for d in drives:
        if not isinstance(d.name, str) or not d.name or not inside(d.root, d.mount):
            raise ScanError(f"Invalid drive {d}")
        if inside(cfg.database, d.root):
            raise ScanError("Database must be outside every scanned root")
        if any(other != d and inside(d.root, other.root) for other in drives):
            raise ScanError("Scanned roots must not overlap")
    return cfg


def mountpoints():
    """Mountinfo encodes whitespace and backslashes as octal byte escapes."""
    with open("/proc/self/mountinfo", "rb") as f:
        return {os.fsdecode(re.sub(rb"\\([0-7]{3})",
                                    lambda m: bytes([int(m[1], 8)]),
                                    line.split()[4])) for line in f}


def inspect_volume(d):
    mounts = mountpoints()
    if d.mount not in mounts:
        raise ScanError(f"{d.name}: {d.mount} is not a mounted filesystem")
    actual_mount = max((p for p in mounts if inside(d.root, p)), key=len)
    if actual_mount != d.mount:
        raise ScanError(f"{d.name}: root is on {actual_mount}, not configured mount {d.mount}")
    if any(p != d.root and inside(p, d.root) for p in mounts):
        raise ScanError(f"{d.name}: nested mount below {d.root}; refusing to scan")
    st = os.stat(d.root, follow_symlinks=False)
    if not stat.S_ISDIR(st.st_mode) or st.st_dev != os.stat(d.mount).st_dev:
        raise ScanError(f"{d.name}: root is not a directory on the expected mount")
    # Verify optional configured UUID via util-linux. f_fsid + root inode are also
    # stored as a conservative cache guard; a change requires explicit new DB.
    if d.uuid:
        got = subprocess.run(["findmnt", "-rn", "-o", "UUID", "--mountpoint", d.mount],
                             check=True, capture_output=True, text=True, timeout=15).stdout.strip()
        if got.lower() != d.uuid.lower():
            raise ScanError(f"{d.name}: expected UUID {d.uuid!r}, got {got!r}")
    fsid = os.statvfs(d.root).f_fsid
    ident = f"{fsid}:{st.st_ino}:{(d.uuid or '').lower()}"
    return Volume(d, st.st_dev, st.st_ino, ident)


def preflight(cfg):
    vols = [inspect_volume(d) for d in cfg.drives]
    if len({v.device for v in vols}) != len(vols):
        raise ScanError("Roots share a filesystem device; configure one root per filesystem")
    return vols


def canonical_algorithm(name):
    if not isinstance(name, str):
        raise ScanError("Hash algorithm names must be strings")
    key = re.sub(r"[-_]", "", name.lower())
    aliases = {re.sub(r"[-_]", "", a): a for a in HASH_PRIORITY}
    aliases["blake3"] = "blake3-256"
    for alias in ("btrh256", "bt2", "bt2root", "bt2roothash", "btv2root",
                  "bittorrentv2root", "bittorrentroothash", "bittorrentv2roothash",
                  "bittorrentv2merkleroot", "piecesroot"):
        aliases[alias] = "btrh"
    try:
        return aliases[key]
    except KeyError:
        raise ScanError(f"Unknown hash algorithm {name!r}; supported: {', '.join(HASH_PRIORITY)}")


def normalize_algorithms(names):
    if not isinstance(names, list) or not names:
        raise ScanError("algorithms must be a nonempty TOML array of algorithm names")
    normalized = [canonical_algorithm(name) for name in names]
    if len(set(normalized)) != len(normalized):
        raise ScanError("Duplicate hash algorithm in configuration")
    return tuple(a for a in HASH_PRIORITY if a in normalized)


class BitTorrentRoot:
    """Incremental BEP 52 file Merkle root (not the torrent info hash).

    The frontier contains at most one complete subtree per height. A binary
    carry combines adjacent subtrees in left-to-right order as leaves arrive.
    Zero-leaf padding uses perfect zero subtrees, without materializing leaves.
    Space is O(log(number of leaves)) plus a partial 16 KiB block.
    Empty files have no pieces root: digest() returns None for zero bytes.
    """
    block_size = 16 * 1024
    digest_size = 32
    name = "btrh"

    def __init__(self):
        self._frontier = []
        self._leaves = 0
        self._tail = bytearray()

    @staticmethod
    def _push(frontier, node, height=0):
        while height < len(frontier) and frontier[height] is not None:
            node = hashlib.sha256(frontier[height] + node).digest()
            frontier[height] = None
            height += 1
        if height >= len(frontier):
            frontier.extend([None] * (height + 1 - len(frontier)))
        frontier[height] = node

    def _leaf(self, chunk):
        self._push(self._frontier, hashlib.sha256(chunk).digest())
        self._leaves += 1

    def update(self, data):
        # The scanner shares each read buffer with all algorithms. Views avoid
        # copying full 16 KiB leaves; only a trailing partial leaf is copied.
        chunk = memoryview(data).cast("B")
        if not len(chunk):
            return
        if self._tail:
            needed = self.block_size - len(self._tail)
            if len(chunk) < needed:
                self._tail.extend(chunk)
                return
            self._tail.extend(chunk[:needed])
            self._leaf(self._tail)
            self._tail.clear()
            chunk = chunk[needed:]
        end = len(chunk) - (len(chunk) % self.block_size)
        for offset in range(0, end, self.block_size):
            self._leaf(chunk[offset:offset + self.block_size])
        self._tail.extend(chunk[end:])

    def digest(self):
        # Like hashlib, digest() is a non-destructive snapshot. Finalize a
        # copied frontier so updates can continue after querying the digest.
        frontier = self._frontier.copy()
        n = self._leaves
        if self._tail:
            self._push(frontier, hashlib.sha256(self._tail).digest())
            n += 1
        if n == 0:
            return None
        target = 1 << (n - 1).bit_length()
        # Padded leaves are raw 32-byte zero values, NOT SHA256(zero data).
        # Subtree k is a perfect tree of 2**k such leaves.
        zero = [bytes(32)]
        while n < target:
            # Append a perfectly aligned right-hand zero subtree. This merges
            # the same way as adding each missing zero leaf individually.
            height = (n & -n).bit_length() - 1
            while len(zero) <= height:
                zero.append(hashlib.sha256(zero[-1] + zero[-1]).digest())
            self._push(frontier, zero[height], height)
            n += 1 << height
        return frontier[target.bit_length() - 1]

    def hexdigest(self):
        digest = self.digest()
        return digest.hex() if digest is not None else None


def valid_digest(algorithm, digest, size):
    # NULL has a single precise meaning: there is no BEP 52 pieces root for
    # an empty file. Never confuse that with a missing or incomplete hash set.
    if algorithm == "btrh" and size == 0:
        return digest is None
    return isinstance(digest, bytes) and len(digest) == HASH_LENGTHS[algorithm]


def valid_hash_set(algorithms, digests, size):
    return (set(digests) == set(algorithms)
            and all(valid_digest(a, digests[a], size) for a in algorithms))


def get_hasher(algorithm):
    if algorithm == "btrh":
        return BitTorrentRoot
    if algorithm == "blake3-256":
        try:
            from blake3 import blake3
        except ImportError as e:
            raise ScanError("Install blake3 in the Python environment running this command "
                            "(pip install -r requirements.txt), or omit blake3-256 before creating the DB") from e
        # Outer hashing workers parallelize across algorithms; don't separately
        # enable a multithreaded BLAKE3 hasher and oversubscribe the CPU.
        return lambda: blake3(max_threads=1)
    if algorithm.startswith("blake2b-"):
        return lambda: hashlib.blake2b(digest_size=HASH_LENGTHS[algorithm])
    name = algorithm.replace("-", "_")
    if algorithm in WEAK_HASHES:
        return lambda: hashlib.new(name, usedforsecurity=False)
    return lambda: hashlib.new(name)


def get_hash_factory(algorithms):
    factories = {a: get_hasher(a) for a in algorithms}

    def make():
        return {a: f() for a, f in factories.items()}

    # Validate dependencies, constructors and lengths BEFORE any flags change.
    try:
        for a, h in make().items():
            if not valid_digest(a, h.digest(), 0):
                raise ScanError(f"Unexpected empty-file digest for {a}")
            h.update(b"abc")
            if not valid_digest(a, h.digest(), 3):
                raise ScanError(f"Unexpected digest length for {a}")
    except (ValueError, TypeError) as e:
        raise ScanError(f"Hash algorithm unavailable: {e}") from e
    return make


def compare_hashes(left, right):
    """Compare maps of canonical algorithm -> raw digest (size checked separately).

    Returns (outcome, strongest shared algorithm or None). Weak-only equality
    is just a candidate. Never fall back after any stronger mismatch; a
    secondary disagreement after strongest equality is a conflict.
    """
    shared = []
    for a in HASH_PRIORITY:
        if a not in left or a not in right:
            continue
        if a == "btrh" and left[a] is None and right[a] is None:
            # Empty files have no root to compare. Their equal size is handled
            # by the caller, and any other shared hashes can still be compared.
            continue
        if not valid_digest(a, left[a], 1) or not valid_digest(a, right[a], 1):
            raise ScanError(f"Invalid or inconsistent digest for {a}")
        shared.append(a)
    if not shared:
        return "unknown", None
    strongest = shared[0]
    if left[strongest] != right[strongest]:
        return "mismatch", strongest
    if any(left[a] != right[a] for a in shared[1:]):
        return "conflict", strongest
    return ("candidate" if strongest in WEAK_HASHES else "match"), strongest


def parse_hash(spec):
    algo, sep, value = spec.partition(":")
    if not sep:
        raise ScanError("Use ALGORITHM:HEX (different algorithms may have the same digest length)")
    algo = canonical_algorithm(algo)
    if len(value) != 2 * HASH_LENGTHS[algo] or not re.fullmatch(r"[0-9a-fA-F]+", value):
        raise ScanError(f"{algo} requires exactly {2 * HASH_LENGTHS[algo]} hexadecimal digits")
    return algo, bytes.fromhex(value)


class LinuxFlags:
    def __init__(self):
        if platform.system() != "Linux" or platform.machine() not in (
                "x86_64", "amd64", "aarch64", "arm64", "i686", "i386", "riscv64"):
            raise ScanError("The ioctl implementation supports Linux asm-generic x86/ARM64/RISC-V")

    def get(self, fd):
        buf = bytearray(LONG_SIZE)
        fcntl.ioctl(fd, FS_IOC_GETFLAGS, buf, True)
        return struct.unpack_from("=I", buf)[0]

    def immutable(self, fd):
        old = self.get(fd)
        if not old & IMMUTABLE:
            buf = bytearray(LONG_SIZE)
            struct.pack_into("=I", buf, 0, old | IMMUTABLE)
            fcntl.ioctl(fd, FS_IOC_SETFLAGS, buf, True)
        flags = self.get(fd)
        if not flags & IMMUTABLE:
            raise ScanError("Immutable flag did not persist")
        return flags


SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS drives(
    name TEXT PRIMARY KEY, root TEXT NOT NULL, mount TEXT NOT NULL,
    identity TEXT NOT NULL, device TEXT NOT NULL,
    attempt TEXT, status TEXT NOT NULL DEFAULT 'new',
    started REAL, updated REAL, finished REAL,
    visited INTEGER NOT NULL DEFAULT 0, hashed INTEGER NOT NULL DEFAULT 0,
    reused INTEGER NOT NULL DEFAULT 0, read_bytes INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    capacity_bytes INTEGER, free_bytes INTEGER, available_bytes INTEGER
);
CREATE TABLE IF NOT EXISTS inodes(
    drive TEXT NOT NULL, inode TEXT NOT NULL, size INTEGER NOT NULL,
    blocks INTEGER NOT NULL, nlink INTEGER NOT NULL, mode INTEGER NOT NULL,
    uid INTEGER NOT NULL, gid INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL, ctime_ns INTEGER NOT NULL,
    flags INTEGER NOT NULL,
    PRIMARY KEY(drive,inode), FOREIGN KEY(drive) REFERENCES drives(name)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS hashes(
    drive TEXT NOT NULL, inode TEXT NOT NULL, algorithm TEXT NOT NULL,
    digest BLOB CHECK(
        (digest IS NULL AND algorithm='btrh') OR
        (typeof(digest)='blob' AND length(digest)>0)
    ),
    PRIMARY KEY(drive,inode,algorithm),
    FOREIGN KEY(drive,inode) REFERENCES inodes(drive,inode) ON DELETE CASCADE
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS hash_lookup ON hashes(algorithm,digest);
CREATE TABLE IF NOT EXISTS entries(
    drive TEXT NOT NULL, path BLOB NOT NULL, top BLOB NOT NULL,
    kind TEXT NOT NULL, inode TEXT, target BLOB,
    mode INTEGER NOT NULL, uid INTEGER NOT NULL, gid INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL, ctime_ns INTEGER NOT NULL, seen TEXT NOT NULL,
    PRIMARY KEY(drive,path), FOREIGN KEY(drive) REFERENCES drives(name)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS entry_inode ON entries(drive,inode);
CREATE INDEX IF NOT EXISTS entry_seen ON entries(drive,seen);
CREATE TABLE IF NOT EXISTS errors(
    drive TEXT NOT NULL, attempt TEXT NOT NULL, path BLOB NOT NULL,
    stage TEXT NOT NULL, message TEXT NOT NULL, time REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS error_attempt ON errors(drive,attempt);
CREATE VIEW IF NOT EXISTS primary_content AS
    SELECT i.drive,i.inode,i.size,h.digest
    FROM hashes h JOIN inodes i ON i.drive=h.drive AND i.inode=h.inode
    WHERE h.algorithm=(SELECT value FROM meta WHERE key='primary_algorithm');
CREATE VIEW IF NOT EXISTS contents AS
    SELECT size,digest FROM primary_content GROUP BY size,digest;
"""


def connect(path, readonly=False):
    if readonly:
        c = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True,
                            timeout=120, isolation_level=None)
    else:
        c = sqlite3.connect(path, timeout=120, isolation_level=None)
        c.execute("PRAGMA synchronous=FULL")
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA busy_timeout=120000")
    c.execute("PRAGMA foreign_keys=ON")
    return c


@contextlib.contextmanager
def tx(c):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        if c.in_transaction:
            c.execute("ROLLBACK")
        raise


def initialize(cfg, vols):
    with contextlib.closing(connect(cfg.database)) as c:
        objects = {r[0] for r in c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if objects:
            if "meta" not in objects:
                raise ScanError("Existing SQLite database is not a CAS index")
            meta = dict(c.execute("SELECT key,value FROM meta"))
            if meta.get("schema_version") != SCHEMA_VERSION or meta.get("algorithms") != cfg.algorithm_key or meta.get("primary_algorithm") != cfg.primary_algorithm:
                raise ScanError("Existing database schema or algorithm differs; use a fresh database")
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("BEGIN IMMEDIATE;\n" + SCHEMA)
        # Keep schema and metadata creation in the same transaction. Closing the
        # connection rolls it back if initialization raises.
        if c.in_transaction:
            for k, v in (("schema_version", SCHEMA_VERSION), ("algorithms", cfg.algorithm_key),
                         ("primary_algorithm", cfg.primary_algorithm)):
                old = c.execute("SELECT value FROM meta WHERE key=?", (k,)).fetchone()
                if old and old[0] != v:
                    raise ScanError(f"DB {k} is {old[0]!r}, expected {v!r}; use a fresh database")
                c.execute("INSERT OR IGNORE INTO meta VALUES (?,?)", (k, v))
            known = {r["name"] for r in c.execute("SELECT name FROM drives")}
            if known - {v.drive.name for v in vols}:
                raise ScanError("Configured drive was removed/renamed; use a new database")
            # Validate every existing identity before proceeding.
            for v in vols:
                d = v.drive
                old = c.execute("SELECT root,mount,identity FROM drives WHERE name=?",
                                (d.name,)).fetchone()
                if old and tuple(old) != (d.root, d.mount, v.identity):
                    raise ScanError(f"{d.name}: filesystem identity or configured path changed; "
                                    "refusing to reuse database (use a new DB after inspection)")
                c.execute("""INSERT INTO drives(name,root,mount,identity,device)
                    VALUES(?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET device=excluded.device""",
                    (d.name, d.root, d.mount, v.identity, str(v.device)))
            c.execute("COMMIT")


def inode_signature(st):
    # ctime changes when immutable flag, links or metadata change.
    return (st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink,
            st.st_mode, st.st_uid, st.st_gid, st.st_blocks)


def same_file(a, b):
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino) and inode_signature(a) == inode_signature(b)


def row_signature(r):
    # inodes row layout; schema is intentionally stable for phase 2
    return (r[2], r[8], r[9], r[4], r[5], r[6], r[7], r[3])


INODE_UPSERT = """INSERT INTO inodes VALUES (?,?,?,?,?,?,?,?,?,?,?)
 ON CONFLICT(drive,inode) DO UPDATE SET size=excluded.size,blocks=excluded.blocks,
 nlink=excluded.nlink,mode=excluded.mode,uid=excluded.uid,gid=excluded.gid,
 mtime_ns=excluded.mtime_ns,ctime_ns=excluded.ctime_ns,flags=excluded.flags"""
ENTRY_UPSERT = """INSERT INTO entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
 ON CONFLICT(drive,path) DO UPDATE SET top=excluded.top,kind=excluded.kind,
 inode=excluded.inode,target=excluded.target,mode=excluded.mode,uid=excluded.uid,
 gid=excluded.gid,mtime_ns=excluded.mtime_ns,ctime_ns=excluded.ctime_ns,seen=excluded.seen"""


def filesystem_used_bytes(sv):
    """O(1) approximate total; includes all other files on this filesystem."""
    return max(0, sv.f_blocks - sv.f_bfree) * sv.f_frsize


def load_tqdm():
    try:
        from tqdm import tqdm
    except ImportError as e:
        raise ScanError("Install tqdm in this Python environment "
                        "(pip install tqdm), or use scan --no-progress") from e
    return tqdm


class DriveProgress:
    """One tqdm bar per HDD. Only its corresponding worker updates it."""

    def __init__(self, tqdm, name, total, position, stream=None):
        self.tqdm = tqdm
        self.stream = sys.stderr if stream is None else stream
        self.bar = tqdm(total=total, desc=name, position=position,
                        unit="B", unit_scale=True, unit_divisor=1024,
                        dynamic_ncols=True, leave=True, mininterval=0.5,
                        maxinterval=5, miniters=1, file=self.stream)
        self.last_report = 0.0

    def advance(self, count):
        self.bar.update(count)

    def report(self, worker, status=None):
        # Even if files are empty or cached aliases, keep the counters and
        # elapsed time visible. Throttle formatting to avoid per-file overhead.
        now = time.monotonic()
        if status is None and now - self.last_report < 1:
            return
        self.last_report = now
        prefix = f"{status.upper()} | " if status else ""
        self.bar.set_postfix_str(
            f"{prefix}{worker.visited:,} ent, {worker.hashed:,} hash, "
            f"{worker.reused:,} hit, {worker.error_count} err",
            refresh=True)

    def write(self, message):
        # tqdm coordinates cursor movement and locking across simultaneous bars.
        self.tqdm.write(message, file=self.stream)

    def close(self):
        self.bar.close()


class Worker:
    def __init__(self, cfg, volume, stop, flags, hasher, verify_volume=inspect_volume,
                 progress=None):
        self.cfg, self.v, self.stop = cfg, volume, stop
        self.name = volume.drive.name
        self.flags, self.hasher = flags, hasher
        self.verify_volume = verify_volume
        self.progress = progress
        # Only the uncommitted batch needs an in-memory inode set. Committed
        # paths already have the current attempt ID in SQLite.
        self.progress_pending = set()
        self.cached_bytes = 0
        self.attempt = uuid.uuid4().hex
        self.entries = []
        self.pending_inodes = {}
        self.pending_hashes = {}
        self.hash_pool = None
        self.errors = []
        self.visited = self.hashed = self.reused = self.read_bytes = self.error_count = 0
        self.last = time.monotonic()
        self.c = None

    def begin(self):
        with tx(self.c):
            self.c.execute("""UPDATE drives SET attempt=?,status='scanning',started=?,updated=?,
                finished=NULL,visited=0,hashed=0,reused=0,read_bytes=0,error_count=0 WHERE name=?""",
                (self.attempt, time.time(), time.time(), self.name))

    def flush(self, force=False):
        if not force and len(self.entries) + len(self.errors) < self.cfg.commit_files and (
                time.monotonic() - self.last < self.cfg.commit_seconds):
            return
        with tx(self.c):
            self.c.executemany(INODE_UPSERT, self.pending_inodes.values())
            # Replace an inode's whole hash set atomically with its metadata.
            # No partial hash set or stale digest can be committed.
            self.c.executemany("DELETE FROM hashes WHERE drive=? AND inode=?",
                               ((self.name, k) for k in self.pending_hashes))
            self.c.executemany("INSERT INTO hashes VALUES (?,?,?,?)",
                ((self.name, k, a, d) for k, hs in self.pending_hashes.items()
                 for a, d in hs.items()))
            self.c.executemany(ENTRY_UPSERT, self.entries)
            self.c.executemany("INSERT INTO errors VALUES (?,?,?,?,?,?)", self.errors)
            self.c.execute("""UPDATE drives SET updated=?,visited=?,hashed=?,reused=?,
                read_bytes=?,error_count=? WHERE name=?""",
                (time.time(), self.visited, self.hashed, self.reused,
                 self.read_bytes, self.error_count, self.name))
        self.entries.clear()
        self.pending_inodes.clear()
        self.pending_hashes.clear()
        self.progress_pending.clear()
        self.errors.clear()
        self.last = time.monotonic()
        if self.progress is None:
            log(f"[{self.name}] committed: {self.visited:,} entries, {self.hashed:,} hash sets, "
                f"{self.reused:,} cache hits, {human(self.read_bytes)} read, {self.error_count} errors")
        else:
            self.progress.report(self)

    def checkpoint(self):
        # Also invoked between read chunks, so previous completed files can be
        # committed even during a very large file's hash.
        self.flush()
        if self.progress is not None:
            self.progress.report(self)
        if self.stop.is_set():
            raise Stopped("stop requested")

    def message(self, msg):
        if self.progress is not None:
            self.progress.write(msg)
        else:
            log(msg)

    def error(self, path, stage, exc):
        msg = f"{type(exc).__name__}: {exc}"
        # SQLite TEXT cannot represent surrogate-escaped bytes in an OSError.
        msg = msg.encode("utf-8", "backslashreplace").decode()
        self.errors.append((self.name, self.attempt, path, stage, msg, time.time()))
        self.error_count += 1
        self.message(f"[{self.name}] {display(path)} {stage}: {msg}")
        self.flush()
        if self.error_count >= self.cfg.max_errors:
            raise Stopped("error limit reached; check logs/filesystem")

    def record(self, path, st, kind, inode=None, target=None):
        self.entries.append((self.name, path, path.split(b"/", 1)[0], kind, inode,
                             target, st.st_mode, st.st_uid, st.st_gid,
                             st.st_mtime_ns, st.st_ctime_ns, self.attempt))
        self.visited += 1
        self.checkpoint()

    def update_hashes(self, hashers, block):
        # Large hashlib updates release the GIL. Each thread owns a distinct
        # hash object for this chunk; wait for all before reading the next chunk.
        workers = min(self.cfg.hash_workers, len(hashers))
        if workers <= 1 or len(block) < PARALLEL_MIN_BYTES:
            for h in hashers.values():
                h.update(block)
            return
        if self.hash_pool is None:
            self.hash_pool = concurrent.futures.ThreadPoolExecutor(
                max_workers=workers, thread_name_prefix=f"hash-{self.name}")
        jobs = [self.hash_pool.submit(h.update, block) for h in hashers.values()]
        for job in jobs:
            job.result()

    def credit_cached_file(self, key, size):
        if self.progress is None or size == 0:
            return
        if key in self.progress_pending:
            return
        already_seen = self.c.execute("""SELECT 1 FROM entries
            WHERE drive=? AND inode=? AND seen=? LIMIT 1""",
            (self.name, key, self.attempt)).fetchone()
        if already_seen is None:
            self.cached_bytes += size
            self.progress.advance(size)

    def file(self, parent, name, path, initial):
        fd = os.open(name, FILE_FLAGS, dir_fd=parent)
        try:
            st = os.fstat(fd)
            if (not stat.S_ISREG(st.st_mode) or st.st_dev != self.v.device
                    or (st.st_dev, st.st_ino) != (initial.st_dev, initial.st_ino)):
                raise ScanError("File changed identity during open")
            flags = self.flags.immutable(fd)
            if not flags & IMMUTABLE:
                raise ScanError("File is not immutable; refusing to hash")
            before = os.fstat(fd)  # ctime AFTER setting +i
            if (before.st_dev, before.st_ino) != (st.st_dev, st.st_ino):
                raise ScanError("File identity changed")
            key = str(before.st_ino)
            cached = self.pending_inodes.get(key)
            digests = self.pending_hashes.get(key)
            if cached is None:
                cached = self.c.execute("SELECT * FROM inodes WHERE drive=? AND inode=?",
                                        (self.name, key)).fetchone()
            hit = (cached is not None and row_signature(cached) == inode_signature(before)
                   and cached[10] == flags and cached[10] & IMMUTABLE)
            if hit:
                if digests is None:
                    digests = dict(self.c.execute(
                        "SELECT algorithm,digest FROM hashes WHERE drive=? AND inode=?",
                        (self.name, key)))
                hit = valid_hash_set(self.cfg.algorithms, digests, before.st_size)
            if not hit:
                hashers = self.hasher()
                read = 0
                while True:
                    self.checkpoint()
                    block = os.read(fd, self.cfg.chunk_mib * 1024 * 1024)
                    if not block:
                        break
                    read += len(block)
                    self.read_bytes += len(block)
                    self.update_hashes(hashers, block)
                    if self.progress is not None:
                        self.progress.advance(len(block))
                if read != before.st_size:
                    raise ScanError("File size changed during hashing")
                digests = {a: h.digest() for a, h in hashers.items()}
                if not valid_hash_set(self.cfg.algorithms, digests, before.st_size):
                    raise ScanError("Incomplete or invalid hash set")
            after = os.fstat(fd)
            current = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if (not same_file(before, after) or not same_file(after, current)
                    or self.flags.get(fd) != flags or not flags & IMMUTABLE):
                raise ScanError("File or immutable flag changed during scan; stop other writers")
            if hit:
                self.reused += 1
                self.credit_cached_file(key, after.st_size)
            else:
                self.hashed += 1
                self.pending_inodes[key] = (self.name, key, after.st_size, after.st_blocks,
                    after.st_nlink, after.st_mode, after.st_uid, after.st_gid,
                    after.st_mtime_ns, after.st_ctime_ns, flags)
                self.pending_hashes[key] = digests
            if self.progress is not None:
                self.progress_pending.add(key)
            self.record(path, after, "file", key)
        finally:
            os.close(fd)

    def walk(self, fd, prefix=b""):
        # fd-relative, non-symlink traversal; does not descend into symlinks.
        try:
            with os.scandir(fd) as it:
                for e in it:
                    self.checkpoint()
                    name = os.fsencode(e.name)
                    path = prefix + b"/" + name if prefix else name
                    try:
                        st = os.stat(name, dir_fd=fd, follow_symlinks=False)
                        if st.st_dev != self.v.device:
                            raise ScanError("Nested filesystem; not scanned")
                        if stat.S_ISDIR(st.st_mode):
                            sub = os.open(name, DIR_FLAGS, dir_fd=fd)
                            try:
                                opened = os.fstat(sub)
                                if (opened.st_dev, opened.st_ino) != (st.st_dev, st.st_ino):
                                    raise ScanError("Directory changed during open")
                                self.record(path, opened, "dir")
                                self.walk(sub, path)
                                end = os.fstat(sub)
                                named = os.stat(name, dir_fd=fd, follow_symlinks=False)
                                if not same_file(opened, end) or not same_file(end, named):
                                    raise ScanError("Directory changed while scanning")
                            finally:
                                os.close(sub)
                        elif stat.S_ISREG(st.st_mode):
                            self.file(fd, name, path, st)
                        elif stat.S_ISLNK(st.st_mode):
                            target = os.readlink(name, dir_fd=fd)
                            if not same_file(st, os.stat(name, dir_fd=fd, follow_symlinks=False)):
                                raise ScanError("Symlink changed while scanning")
                            self.record(path, st, "symlink", target=target)
                        else:
                            self.record(path, st, "special")
                    except (OSError, ScanError) as exc:
                        self.error(path, "entry", exc)
        except OSError as exc:
            self.error(prefix, "directory listing", exc)

    def finish(self, status):
        self.flush(force=True)
        with tx(self.c):
            if status == "complete":
                # Prune DB rows only, not filesystem objects. A fresh attempt ID
                # on every restart prevents stale rows from passing as current.
                self.c.execute("DELETE FROM entries WHERE drive=? AND seen<>?",
                               (self.name, self.attempt))
                self.c.execute("""DELETE FROM inodes WHERE drive=? AND NOT EXISTS
                    (SELECT 1 FROM entries e WHERE e.drive=inodes.drive AND e.inode=inodes.inode)""",
                    (self.name,))
            sv = os.statvfs(self.v.drive.root) if status == "complete" else None
            self.c.execute("""UPDATE drives SET status=?,updated=?,finished=?,
                capacity_bytes=?,free_bytes=?,available_bytes=? WHERE name=?""",
                (status, time.time(), time.time(), sv.f_blocks*sv.f_frsize if sv else None,
                 sv.f_bfree*sv.f_frsize if sv else None, sv.f_bavail*sv.f_frsize if sv else None,
                 self.name))
        if self.progress is not None:
            self.progress.report(self, status)
        else:
            log(f"[{self.name}] {status.upper()}")

    def run(self):
        with contextlib.closing(connect(self.cfg.database)) as c:
            self.c = c
            self.begin()
            status = "incomplete"
            try:
                fd = os.open(self.v.drive.root, DIR_FLAGS)
                try:
                    root = os.fstat(fd)
                    if (root.st_dev, root.st_ino) != (self.v.device, self.v.root_inode):
                        raise ScanError("Root identity changed since preflight")
                    self.walk(fd)
                    if not same_file(root, os.fstat(fd)):
                        raise ScanError("Root directory changed while scanning")
                    self.checkpoint()
                    if self.verify_volume(self.v.drive) != self.v:
                        raise ScanError("Drive identity changed during scan")
                finally:
                    os.close(fd)
                if not self.error_count:
                    status = "complete"
            except Stopped as exc:
                self.message(f"[{self.name}] stopped: {exc}")
            except (OSError, ScanError) as exc:
                try:
                    self.error(b"", "drive", exc)
                except Stopped:
                    pass
            finally:
                try:
                    self.finish(status)
                finally:
                    if self.hash_pool is not None:
                        self.hash_pool.shutdown(wait=True)
            return status


@contextlib.contextmanager
def scan_lock(path):
    # Kept for the life of the command; released by OS even after SIGKILL.
    # Do NOT unlink the lock file: another process might already hold its inode.
    fd = os.open(path + ".lock", os.O_CREAT | os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as e:
            raise ScanError("Another scanner holds this database's lock") from e
        yield
    finally:
        os.close(fd)


def run_scan(cfg, apply, no_progress=False):
    vols = preflight(cfg)
    totals = {}
    for v in vols:
        sv = os.statvfs(v.drive.root)
        totals[v.drive.name] = filesystem_used_bytes(sv)
        log(f"{v.drive.name}: {v.drive.root} (mounted at {v.drive.mount}; "
            f"{human(sv.f_bavail*sv.f_frsize)} available; "
            f"{human(totals[v.drive.name])} used, approximate scan total)")
    log(f"Hashes: {cfg.algorithm_key}; primary: {cfg.primary_algorithm}; "
        f"up to {min(cfg.hash_workers, len(cfg.algorithms))} hashing threads per drive")
    if not apply:
        log("Preflight only: no hashes, database writes or immutable flag changes. "
            "Use scan --apply to start/resume.")
        return 0
    if os.geteuid() != 0:
        raise ScanError("Run scan --apply as root with CAP_LINUX_IMMUTABLE")
    hasher = get_hash_factory(cfg.algorithms)
    flags = LinuxFlags()
    # Auto-enable on interactive stderr only. Non-TTY logging / opt-out
    # remains compatible with existing scripts and log collectors.
    tqdm = load_tqdm() if not no_progress and sys.stderr.isatty() else None
    if tqdm is not None:
        log("Progress totals approximate whole-filesystem used space; bars count "
            "data read + validated cached inode bytes (once per inode).")
    os.umask(0o077)
    Path(cfg.database).parent.mkdir(parents=True, exist_ok=True)
    stop = threading.Event()
    with scan_lock(cfg.database):
        initialize(cfg, vols)
        # Mark ALL participating drives before any worker starts, atomically.
        # Otherwise a concurrent analysis could mistake prior completed rows for
        # a fully current snapshot during worker startup.
        with contextlib.closing(connect(cfg.database)) as c, tx(c):
            c.execute("UPDATE drives SET status='pending'")
        old_signals = {sig: signal.signal(sig, lambda *_: stop.set())
                       for sig in (signal.SIGINT, signal.SIGTERM)}
        try:
            # Create in configured order and close only after every worker
            # finishes, so a completed drive does not shift other live rows.
            with contextlib.ExitStack() as stack:
                workers = []
                for i, v in enumerate(vols):
                    progress = None
                    if tqdm is not None:
                        progress = DriveProgress(tqdm, v.drive.name, totals[v.drive.name], i)
                        stack.callback(progress.close)
                    workers.append(Worker(cfg, v, stop, flags, hasher, progress=progress))
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(vols)) as pool:
                    futures = {pool.submit(w.run): w for w in workers}
                    results = []
                    for f in concurrent.futures.as_completed(futures):
                        worker = futures[f]
                        try:
                            results.append(f.result())
                        except Exception as exc:
                            stop.set()
                            worker.message(f"Fatal worker failure [{worker.name}]: {exc!r}")
                            if worker.progress is not None:
                                worker.progress.report(worker, "failed")
                            results.append("failed")
                return 130 if stop.is_set() else (0 if all(r == "complete" for r in results) else 1)
        finally:
            for sig, old in old_signals.items():
                signal.signal(sig, old)


def checked_db(cfg):
    c = connect(cfg.database, readonly=True)
    try:
        meta = dict(c.execute("SELECT key,value FROM meta"))
        if meta.get("schema_version") != SCHEMA_VERSION or meta.get("algorithms") != cfg.algorithm_key or meta.get("primary_algorithm") != cfg.primary_algorithm:
            raise ScanError("Database schema or hash algorithm does not match config")
        return c
    except BaseException:
        c.close()
        raise


def status(cfg):
    with contextlib.closing(checked_db(cfg)) as c:
        c.execute("BEGIN")
        for r in c.execute("SELECT * FROM drives ORDER BY name"):
            print(f"{r['name']}: {r['status']}; {r['visited']:,} entries, {r['hashed']:,} "
                  f"new hash sets, {r['reused']:,} cache hits, {human(r['read_bytes'])} read, "
                  f"{r['error_count']} errors")
            if r["updated"]:
                print("  Last database checkpoint:", time.strftime("%Y-%m-%d %H:%M:%S %z",
                                                                   time.localtime(r["updated"])))
            for e in c.execute("""SELECT path,stage,message FROM errors WHERE drive=? AND attempt=?
                                ORDER BY time DESC LIMIT 5""", (r["name"], r["attempt"])):
                print(f"  {display(e['path'])}: {e['stage']}: {e['message']}")
        print("Cached physical inodes (including stale rows until a successful scan):",
              c.execute("SELECT count(*) FROM inodes").fetchone()[0])
        print("Stored digests:", c.execute("SELECT count(digest) FROM hashes").fetchone()[0])
        if "btrh" in cfg.algorithms:
            print("Empty-file BTRH markers (no pieces root):", c.execute(
                "SELECT count(*) FROM hashes WHERE algorithm='btrh' AND digest IS NULL"
            ).fetchone()[0])
        print("Algorithms:", cfg.algorithm_key, "; primary:", cfg.primary_algorithm)


class UnionFind:
    def __init__(self, keys):
        self.parent = {k: k for k in keys}
        self.count = {k: 1 for k in self.parent}

    def find(self, key):
        p = self.parent
        while p[key] != key:
            p[key] = p[p[key]]
            key = p[key]
        return key

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:
            if self.count[a] < self.count[b]:
                a, b = b, a
            self.parent[b] = a
            self.count[a] += self.count[b]


def analyze(cfg, min_shared_size):
    with contextlib.closing(checked_db(cfg)) as c:
        c.execute("BEGIN")  # consistent snapshot, even with concurrent readers/writers
        drives = list(c.execute("SELECT * FROM drives ORDER BY name"))
        configured = {d.name: (d.root, d.mount) for d in cfg.drives}
        if ({r["name"]: (r["root"], r["mount"]) for r in drives} != configured
                or any(r["status"] != "complete" for r in drives)):
            raise ScanError("Analysis requires a complete error-free scan of all configured drives; "
                            "run status and resume scan --apply")
        if cfg.primary_algorithm in WEAK_HASHES:
            raise ScanError("Duplicate analysis requires a strong hash (not just SHA-1 or MD5)")
        # A complete scan must contain one hash row per inode and configured
        # algorithm. Empty-file BTRH rows have NULL instead of a fabricated root.
        # Reject malformed rows and contradictory secondary digests.
        inode_count = c.execute("SELECT count(*) FROM inodes").fetchone()[0]
        for a in cfg.algorithms:
            if c.execute("SELECT count(*) FROM hashes WHERE algorithm=?", (a,)).fetchone()[0] != inode_count:
                raise ScanError(f"Incomplete {a} index; rescan")
            if a == "btrh":
                bad = c.execute("""SELECT 1 FROM hashes h JOIN inodes i
                    ON i.drive=h.drive AND i.inode=h.inode
                    WHERE h.algorithm='btrh' AND (
                        (i.size=0 AND h.digest IS NOT NULL) OR
                        (i.size>0 AND (h.digest IS NULL OR length(h.digest)<>32))) LIMIT 1
                    """).fetchone()
            else:
                bad = c.execute("""SELECT 1 FROM hashes WHERE algorithm=?
                    AND (digest IS NULL OR length(digest)<>?) LIMIT 1""",
                    (a, HASH_LENGTHS[a])).fetchone()
            if bad:
                raise ScanError(f"Invalid {a} digest in index; rescan")
        if len(cfg.algorithms) > 1:
            conflict = c.execute("""
                WITH repeated AS (
                    SELECT size,digest FROM primary_content
                    GROUP BY size,digest HAVING count(*)>1
                )
                SELECT h.algorithm FROM repeated r JOIN primary_content p
                    ON p.size=r.size AND p.digest IS r.digest
                JOIN hashes h ON h.drive=p.drive AND h.inode=p.inode
                GROUP BY r.size,r.digest,h.algorithm
                HAVING count(DISTINCT h.digest)>1 LIMIT 1
            """).fetchone()
            if conflict:
                raise ScanError(f"Conflicting {conflict[0]} digests in a {cfg.primary_algorithm} "
                                "content group; investigate before deduplication")
        print(f"Primary content algorithm: {cfg.primary_algorithm}. "
              f"Indexed algorithms: {cfg.algorithm_key}. Values are from the last completed scan.")
        total = 0
        for r in drives:
            n, logical, allocated = c.execute("""SELECT count(*),coalesce(sum(size),0),
                coalesce(sum(blocks*512),0) FROM inodes WHERE drive=?""", (r["name"],)).fetchone()
            total += logical
            # One entry per physical directory/name, not per symlink target.
            counts = dict(c.execute("SELECT kind,count(*) FROM entries WHERE drive=? GROUP BY kind",
                                    (r["name"],)))
            ext = c.execute("""SELECT count(*) FROM inodes i WHERE drive=? AND nlink >
                (SELECT count(*) FROM entries e WHERE e.drive=i.drive AND e.inode=i.inode)""",
                (r["name"],)).fetchone()[0]
            print(f"\n{r['name']}: {n:,} physical regular-file inodes; "
                  f"{counts.get('file',0):,} regular-file paths, {counts.get('dir',0):,} directories, "
                  f"{counts.get('symlink',0):,} symlinks (not followed), "
                  f"{counts.get('special',0):,} special entries")
            print(f"  Logical inode bytes: {human(logical)}; allocated blocks: {human(allocated)}")
            if r["capacity_bytes"]:
                used = r["capacity_bytes"] - r["free_bytes"]
                print(f"  Filesystem utilization: {used/r['capacity_bytes']:.2%}; "
                      f"available {human(r['available_bytes'])}")
            print(f"  Inodes with additional links outside scanned paths: {ext:,}")
        unique_n, unique_bytes, within, cross, groups, cross_groups = c.execute("""
            WITH g AS (SELECT size,digest,count(*) n,count(DISTINCT drive) d
                       FROM primary_content GROUP BY size,digest)
            SELECT count(*),coalesce(sum(size),0),coalesce(sum(size*(n-d)),0),
                   coalesce(sum(size*(d-1)),0),
                   coalesce(sum(n>1),0),coalesce(sum(d>1),0) FROM g
        """).fetchone()
        print(f"\nUnique content groups: {unique_n:,}; repeated groups: {groups:,}; "
              f"cross-drive groups: {cross_groups:,}")
        print(f"Logical bytes across distinct inodes: {human(total)}")
        print(f"Theoretical globally unique content: {human(unique_bytes)}")
        print(f"Theoretical duplicate bytes within drives: {human(within)}")
        print(f"Additional duplicate bytes across drives (after within-drive dedup): {human(cross)}")
        print("These are logical-byte estimates; actual savings depend on sparse files, "
              "reflinks, compression, external links and metadata compatibility.")
        conflicts = c.execute("""SELECT count(*) FROM
            (SELECT top FROM entries WHERE path=top GROUP BY top HAVING count(*)>1)""").fetchone()[0]
        print(f"Top-level names present on multiple drives: {conflicts:,}")
        units = [(r[0], r[1]) for r in c.execute("SELECT drive,path FROM entries WHERE path=top")]
        uf = UnionFind(units)
        rows = c.execute("""SELECT i.size,i.digest,e.drive,e.top FROM primary_content i
            JOIN entries e ON e.drive=i.drive AND e.inode=i.inode
            WHERE i.size>=? GROUP BY i.size,i.digest,e.drive,e.top
            ORDER BY i.size,i.digest,e.drive,e.top""", (min_shared_size,))
        for _, group in itertools.groupby(rows, key=lambda r: (r[0], r[1])):
            first = next(group)
            anchor = (first[2], first[3])
            for r in group:
                uf.union(anchor, (r[2], r[3]))
        components = {}
        for u in units:
            root = uf.find(u)
            components[root] = components.get(root, 0) + 1
        sizes = sorted(components.values(), reverse=True)
        print(f"\nCo-location graph (minimum shared file size {human(min_shared_size)}):")
        print(f"  Top-level objects: {len(units):,}; connected components: {len(sizes):,}")
        print("  Largest component sizes (top-level objects):",
              ", ".join(f"{n:,}" for n in sizes[:10]) or "none")
        # Small content below the co-location threshold may be present in several
        # components; count it once per component (not once globally).
        weights = dict.fromkeys(components, 0)
        rows = c.execute("""SELECT i.size,i.digest,e.drive,e.top FROM primary_content i
            JOIN entries e ON e.drive=i.drive AND e.inode=i.inode
            GROUP BY i.size,i.digest,e.drive,e.top
            ORDER BY i.size,i.digest,e.drive,e.top""")
        for (size, _), group in itertools.groupby(rows, key=lambda r: (r[0], r[1])):
            represented = {uf.find((r[2], r[3])) for r in group}
            for root in represented:
                weights[root] += size
        print("  Largest components by unique logical content (one copy per component):")
        for root, size in sorted(weights.items(), key=lambda item: (-item[1], item[0]))[:10]:
            print(f"    {human(size)} in {components[root]:,} top-level objects")
        print("No files were moved, linked, unlinked or deduplicated.")


def lookup(cfg, specs, limit=None, size=None):
    if limit is not None and not 0 < limit < 2**63 - 1:
        raise ScanError("--limit must be a positive SQLite-sized integer")
    if size is not None and not 0 <= size <= 2**63 - 1:
        raise ScanError("--size must be a nonnegative SQLite-sized integer (bytes)")
    requested = {}
    for spec in specs:
        a, d = parse_hash(spec)
        if a not in cfg.algorithms:
            raise ScanError(f"{a} is not indexed in this database")
        if a in requested:
            raise ScanError(f"Supply at most one digest per algorithm ({a})")
        requested[a] = d
    chosen = [a for a in HASH_PRIORITY if a in requested]
    primary = chosen[0]
    with contextlib.closing(checked_db(cfg)) as c:
        c.execute("BEGIN")
        if c.execute("SELECT count(*) FROM drives WHERE status<>'complete'").fetchone()[0]:
            log("WARNING: scan incomplete; only committed paths observed in the latest attempt are searched")
        if primary in WEAK_HASHES:
            log("WARNING: weak-hash-only matches are candidates, not proof of identical content")
        if primary == "btrh" and size is None:
            log("NOTE: Different file sizes may share a Merkle root; give --size from the torrent file tree")
        log(f"Lookup using {primary}" + ("; requiring agreement with " + ", ".join(chosen[1:])
                                          if len(chosen)>1 else ""))
        sql = """SELECT d.root,e.path,i.size,h.drive FROM hashes h
            JOIN inodes i ON i.drive=h.drive AND i.inode=h.inode
            JOIN entries e ON e.drive=h.drive AND e.inode=h.inode
            JOIN drives d ON d.name=h.drive
            WHERE h.algorithm=? AND h.digest=? AND e.kind='file'
            AND e.seen=d.attempt AND d.status IN ('scanning','complete','incomplete')"""
        params = [primary, requested[primary]]
        if size is not None:
            sql += " AND i.size=?"
            params.append(size)
        for a in chosen[1:]:
            sql += """ AND EXISTS(SELECT 1 FROM hashes x
                        WHERE x.drive=h.drive AND x.inode=h.inode
                        AND x.algorithm=? AND x.digest=?)"""
            params.extend((a, requested[a]))
        sql += " ORDER BY h.drive,e.path"
        # Stream results; include aliases for each inode rather than one arbitrary path.
        if limit is not None:
            sql += " LIMIT ?"
            params.append(limit + 1)
        n = 0
        for r in c.execute(sql, params):
            if limit is not None and n >= limit:
                log(f"Showing first {limit} paths; omit --limit for all results")
                break
            full = os.path.join(os.fsencode(r["root"]), r["path"])
            print(f"{r['drive']}\t{r['size']}\t{display(full)}")
            n += 1
        log(f"{n:,} indexed matching path(s); results are a database snapshot, not live verification")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", required=True, help="TOML configuration path")
    sub = p.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan", help="Preflight or scan/resume")
    g = scan.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true", help="Set immutable flags and index content")
    g.add_argument("--dry-run", action="store_true", help="Preflight only (the default)")
    scan.add_argument("--no-progress", action="store_true",
                      help="Disable interactive tqdm bars and use checkpoint log lines")
    sub.add_parser("status", help="Read committed progress, safe during a scan")
    lk = sub.add_parser("lookup", help="Find indexed file paths by one or more algorithm:hex digests")
    lk.add_argument("hashes", nargs="+", metavar="ALGORITHM:HEX")
    lk.add_argument("--limit", type=int, help="Limit returned physical file paths")
    lk.add_argument("--size", type=int, help="Require exact file size in bytes (recommended for BTRH)")
    an = sub.add_parser("analyze", help="Analyze a complete snapshot")
    an.add_argument("--min-shared-size", type=int, default=0,
                    help="Minimum bytes per content edge for connected components only")
    args = p.parse_args(argv)
    try:
        cfg = load_config(args.config)
        if args.command == "scan":
            return run_scan(cfg, args.apply, args.no_progress)
        if args.command == "status":
            status(cfg)
        elif args.command == "lookup":
            lookup(cfg, args.hashes, args.limit, args.size)
        else:
            if args.min_shared_size < 0:
                raise ScanError("--min-shared-size must be nonnegative")
            analyze(cfg, args.min_shared_size)
        return 0
    except (ScanError, OSError, sqlite3.Error, ValueError, KeyError, TypeError,
            subprocess.SubprocessError) as exc:
        log(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

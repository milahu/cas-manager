# CAS manager — phase 1: scan and content index

Linux scanner for a content-addressed storage tree spread across multiple **physical**
filesystems. The output is a persistent SQLite database useful for future
deduplication and drive balancing. There is deliberately **no move, unlink, hardlink,
symlink creation, directory replacement, deduplication or migration command**.

## What changes on disk?

* With `scan --apply`, the scanner **sets the immutable flag (+i) on every regular
  file before opening it for content hashing**, or verifies that it is already set.
  (It opens a read-only descriptor first to safely manipulate and inspect that
  inode.) It leaves the flag set, including on files hashed before an interruption.
* It never changes ownership, modes, ACLs or other flags intentionally; it preserves
  the existing flags when setting +i. Setting +i naturally changes inode ctime.
* Because immutable is an inode property, all existing hardlink aliases, including
  aliases **outside the scanned root**, become immutable too. This can prevent
  writers from modifying, renaming, unlinking or adding links to those files.
* Only the index, SQLite WAL/SHM, lock file and any redirected output are written
  outside the HDD roots. The index removes stale **database records** only after
  an error-free full traversal of a drive; no actual files are removed.
* Stop torrent clients, importers, dedup tools, movers and **all other writers**
  before the first scan, and keep them stopped until the scan finishes. This is
  not a filesystem snapshot or a defense against a concurrent privileged process.
  Immutable does not make arbitrary concurrent changes to the namespace safe.

This is a new scanner. Test on a small disposable copy first, particularly on the
filesystems/kernel you use. True +i setting was not exercised in the development
sandbox (no CAP_LINUX_IMMUTABLE). GETFLAGS was tested against the actual Linux
filesystem; SETFLAGS and verification flow are covered by a fake backend. No
production mode bypasses the immutable check.

## Installation

Requires Linux (x86/x86-64, ARM64 or RISC-V 64-bit, asm-generic ioctl), Python 3.11+
and a filesystem which supports FS_IOC_GETFLAGS/SETFLAGS and FS_IMMUTABLE_FL
(e.g. a typical native ext4 or XFS deployment; verify your own setup). Use real
mounts rather than a FUSE or merged namespace. Root needs CAP_LINUX_IMMUTABLE and
the usual filesystem read/search capabilities. Docker/LXC, NFS, network filesystems
and some non-native filesystems may not support or allow setting this flag.

From the extracted directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

BLAKE3 (32-byte digest) is the default. If you prefer a dependency-free option,
change the configuration to `algorithm = "sha256"` before creating the database
and run with `python3` directly. Do not mix algorithms in the same index. The test
suite uses SHA-256, because the BLAKE3 package was not installed in the development
environment. The production BLAKE3 implementation uses the external package's
incremental hash interface.

## Configure

Edit `cas-manager.toml`. Use the real root of each HDD's CAS directory, not the
combined logical `/cas/btih` symlink tree. The paths in the example are placeholders.
The root of a drive can be its mount point or a child directory within that mount.

```toml
[scanner]
database = "/var/lib/cas-manager/index.sqlite3"
algorithm = "blake3"
commit_files = 1000
commit_seconds = 60
chunk_mib = 8
max_errors = 100

[[drives]]
name = "hdd-a"
mount = "/mnt/hdd-a"
root = "/mnt/hdd-a/btih"
# uuid = "actual-filesystem-uuid"

[[drives]]
name = "hdd-b"
mount = "/mnt/hdd-b"
root = "/mnt/hdd-b/btih"
# uuid = "actual-filesystem-uuid"
```

- Store the DB on a fast SSD with sufficient free space, outside all scanned
  roots. `/var/lib/cas-manager/` is only an example: choose an actual SSD path.
  Keep the database and its sidecars on a local filesystem with correct SQLite
  locking/durability behavior.
- One worker per configured filesystem; it streams content in 8 MiB blocks by
  default. For rotational disks, one worker per independent HDD avoids unnecessary
  competition from several simultaneous file reads. Do not configure multiple roots
  on the same filesystem; the scanner refuses them.
- Use `findmnt -o TARGET,SOURCE,FSTYPE,UUID` to identify the actual mount points.
  Optional `uuid` values provide an extra check via util-linux `findmnt`. Configure
  them before the first run if possible. Independently, the index pins the
  configured root, mount, filesystem ID and root inode. An identity change is
  refused; do not casually edit identity records to force a scan. A mount missing
  at startup, overlapping roots, a different actual mount, or nested mounts under
  a root are errors. No automatic remapping of changed mount paths.
- Each worker commits after 1000 buffered entries/errors **or** 60 seconds,
  whichever limit comes first. Directory entries and file aliases count as
  entries. The time limit is checked between read chunks/entries, so a blocked
  individual syscall or database transaction may delay it. Setting
  `commit_files = 100` or `commit_seconds = 15` reduces the uncommitted window
  at the cost of more SQLite syncs.
- `max_errors` is per drive; failed entries are recorded, not silently trusted.
  A drive finishes as incomplete if any errors occurred. The scan exits nonzero
  if any drive is incomplete.

## Run

First do a preflight (no writes, no hashing):

```bash
sudo .venv/bin/python cas_manager.py --config cas-manager.toml scan --dry-run
```

This checks configured mounts/filesystem identities and available space; it does
not traverse the entire tree or test whether every file supports +i. Verify the
printed paths carefully. Dry-run is also the default when you omit `--apply`.

For the real scan:

```bash
sudo .venv/bin/python cas_manager.py --config cas-manager.toml scan --apply
```

Use a persistent terminal session (e.g. `tmux`) on your storage server for a
multi-day scan. You can tee output to a logfile, but use shell `set -o pipefail`
if you need the exact exit status:

```bash
set -o pipefail
sudo .venv/bin/python cas_manager.py --config cas-manager.toml scan --apply 2>&1 | tee -a scan.log
```

Monitor from another terminal at any point:

```bash
sudo .venv/bin/python cas_manager.py --config cas-manager.toml status
```

Exit status: 0 = success/preflight, 1 = incomplete/error, 130 = signal-triggered
stop (unless a fatal error prevents orderly handling). Ctrl+C/SIGTERM ask workers
to stop between chunks and flush completed results. A hard kill or power loss
cannot flush pending results, but committed WAL transactions are recoverable
under normal SQLite/storage durability guarantees.

## Resume after interruption

Run **the same command again**, using the same config and DB. There is no separate
resume command. Previously committed hashes are reused as long as:

- the same configured filesystem/root identity is present;
- the inode number, size, nanosecond mtime and ctime, link count, mode, owner/group,
  allocation blocks and verified filesystem flags match;
- the immutable flag is still present (if it had to be reapplied and ctime has
  changed, content is hashed again).

The scanner re-enumerates directory entries after each start, including already
completed drives. This is deliberate: it refreshes the current path inventory
and prevents deleted or renamed files from remaining in a completed scan.
Re-enumeration still costs metadata I/O, but validated hashes avoid reading
file contents again. It also recognizes hardlinks on a filesystem and hashes
each matching physical inode just once, even if it has many names. Each
successful scan also works as an incremental scan when new files are added.

A partly hashed file is **not** saved as a valid digest. It may have to be hashed
again from byte zero, and it remains immutable if +i was set. Very large single
files are therefore the unit of rework; no serialization of partial hash state.
If the process crashes, at most the uncommitted completed entries and the active
file(s) need their content hashes recalculated (assuming valid unchanged cache
metadata and functioning storage). One file can exceed the commit interval;
prior completed entries are still committed between its chunks.

WAL mode, `synchronous=FULL`, atomic transactions and a process-level advisory
lock protect the DB from simultaneous scanning and ordinary interruption. Cache
validity assumes a quiescent storage tree and functioning filesystems; no metadata
cache can prove against deliberate privileged tampering or storage corruption.
Do not reset timestamps manually or replace filesystems behind the scanner.
A new scan obtains a new generation ID per drive; only paths observed in an
error-free full traversal are kept as the current inventory.

## Analyze after all drives have completed

```bash
sudo .venv/bin/python cas_manager.py --config cas-manager.toml analyze
sudo .venv/bin/python cas_manager.py --config cas-manager.toml analyze --min-shared-size 1048576
```

The first command includes *all* shared content including empty files in the
co-location graph, potentially connecting many unrelated directories. The second
ignores files smaller than 1 MiB **only when forming graph edges**; the duplicate
and byte statistics still include those files. Share these reports for the next
phase, rather than sending the whole potentially large private database:

```bash
sudo .venv/bin/python cas_manager.py --config cas-manager.toml analyze > analysis-all.txt
sudo .venv/bin/python cas_manager.py --config cas-manager.toml analyze --min-shared-size 1048576 > analysis-1mib.txt
```

The report shows physical inode counts, regular-file name counts, directory and
symlink counts, apparent and allocated bytes, filesystem usage, potential
external hardlinks, top-level name collisions, same-drive/cross-drive duplicate
space, and connected-component sizes and unique logical bytes. Every top-level
directory is an indivisible object; loose top-level files and symlinks are also
treated as distinct objects. An identical content group can connect objects on
different drives, and connected components represent strict co-location groups.
The threshold analysis helps determine whether we need weighted partitioning
instead of strict connected components.

**Limits:** Reports are from the last successful scan (not live mount
measurements), and analysis refuses incomplete scans. Byte savings are potential
logical content savings, not claims about actual disk blocks recoverable. Sparse
files, reflinks, compressed filesystems, external hardlinks, conflicting inode
metadata, and incompatible hardlink semantics will need additional consideration
before moving/deduplicating. Filesystem utilization uses (total free-subtracted
blocks)/total, and separately reports unprivileged available blocks. Future
deduplication must byte-verify content and inspect shared metadata such as ACLs
and xattrs before replacing any entries. No ACL/xattr contents are stored by this
phase. Existing symlinks, including dangling or cross-drive symlinks, are indexed
as symlinks with their target bytes but never followed; their target data is hashed
only if a regular-file name is directly under a configured root. Other unusual
objects are indexed as special entries and never opened for content. Deep trees
requiring more descriptors than the OS allows will error rather than skip silently.

## Index structure (schema version 1)

- `meta`: schema version and hash algorithm.
- `drives`: named filesystem, mount/root, stable identity guard, last attempt,
  status, counters, capacity/free/available bytes at completion.
- `inodes`: one record per (drive, inode). Size, allocated 512-byte block count,
  link count, mode, UID/GID, timestamps (ns), flags and full 32-byte digest.
  Device and filesystem identity are stored at the drive level; inode numbers
  are decimal strings so even unsigned 64-bit inode numbers fit.
- `entries`: one record per physical relative path; drive, top-level object,
  entry kind, regular-file inode reference (if applicable), symlink target
  (when applicable), mode, owner/group, timestamps and last-seen generation.
  Paths and targets are **SQLite BLOBs**, preserving arbitrary Linux filenames;
  use `os.fsdecode()` when consuming them from Python. They are relative to the
  configured physical root, not `/cas/btih`.
- `contents`: view of distinct (size, digest) pairs across inodes.
- `errors`: error history with drive, generation, relative path, stage and time.

A committed cache record can outlive a failed scan and be reused. Until all
scans complete, the DB contains a **partial inventory plus prior cached records**.
Use `status` for progress, not the global `contents` view for definitive counts
during an incomplete scan.

Example SQL against a complete DB to inspect cross-drive content:

```sql
SELECT size, hex(digest) AS content_hash, count(*) AS inode_count,
       count(DISTINCT drive) AS drive_count
FROM inodes
GROUP BY size, digest
HAVING count(DISTINCT drive) > 1
ORDER BY size DESC
LIMIT 20;
```

To back up the index while the scanner runs, use SQLite's online backup API or
`sqlite3 /path/to/index.sqlite3 ".backup '/path/to/backup.sqlite3'"` (as a user
with permissions for both paths). Do not copy just the main database file while
WAL writes may be pending. Keep the index available for the migration planner.

## Tests

```bash
python3 -m unittest -v
```

Tests operate only within newly created temporary directories. The tests use an
in-memory fake immutable flag backend; they never set or clear real flags. The
suite covers same- and cross-drive duplication, external links, restart/cache
reuse, abrupt process exit, time-based commits, concurrent SQLite writers,
immutable failures, stale-row reconciliation, non-UTF-8 names, symlinks, FIFO
handling, filesystem identity checks, scan locking, and non-mutating dry-run.

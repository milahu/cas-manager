# CAS manager v0.4 — phase 1: multi-hash scan and content index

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

The default computes SHA-256, SHA-1, MD5, BLAKE3-256, and the BitTorrent v2
Merkle root (BTRH) in one pass. BLAKE3's Python package is required only when
that algorithm is enabled. The interactive display uses `tqdm`; you can omit
it if you use `scan --no-progress` or run non-interactively. All other supported
algorithms are available through the standard library on a typical Python/OpenSSL
build. All configured constructors are checked before any immutable flags change.

**Upgrade from v0.3:** Stop the old scanner gracefully (Ctrl+C and wait for its
last checkpoint), install `tqdm` in the same Python environment, and replace
only the Python script with v0.4. Keep your existing TOML and SQLite database
(including any SQLite sidecars). Run the same command again. The database schema
is unchanged (version 3); there is no migration or need to rehash cached data.
v0.1 and v0.2 databases are still not supported. The set of algorithms is pinned
for the lifetime of a database; you can change their order, but adding or
removing algorithms requires a fresh database and a new scan.

The current tests were run with real tqdm and BLAKE3 packages installed in the
test environment. Optional dependency-specific tests skip when unavailable.

## Configure

Edit `cas-manager.toml`. Use the real root of each HDD's CAS directory, not the
combined logical `/cas/btih` symlink tree. The paths in the example are placeholders.
The root of a drive can be its mount point or a child directory within that mount.

```toml
[scanner]
database = "/var/lib/cas-manager/index-btrh.sqlite3"
algorithms = ["sha256", "sha1", "md5", "blake3-256", "btrh"]
hash_workers = 2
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
- One reader per configured filesystem; it streams content in 8 MiB blocks by
  default. **A file is read once**, and the same bytes feed every configured
  algorithm. Every complete hash set and corresponding inode/path data commit
  atomically. No duplicated I/O from separate passes for separate algorithms.
- `hash_workers` controls the maximum parallel CPU hashing threads per HDD.
  With the default of 2 and two independent HDDs, up to 4 hashing threads may
  work concurrently, in addition to the reader threads. With `hash_workers = 1`,
  the reader updates all algorithms sequentially. For chunks smaller than 256 KiB,
  the scanner automatically uses sequential updates to avoid thread overhead.
  Hash objects are independent and every algorithm finishes its previous chunk
  before the next chunk is read. BLAKE3 uses a single internal thread to avoid
  oversubscription. Try 1, 2, and 4 workers on a small sample of representative
  files and compare throughput; actual benefits depend on CPU, hash algorithms,
  disk speed and file sizes. Use one configured root per distinct filesystem
  (ideally one filesystem per HDD).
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

## Hash algorithms and matching policy

Supported canonical names (hyphenated SHA aliases, e.g. `sha-256`, are accepted;
`blake3` is an alias for `blake3-256`; `bt2`, `bittorrent-v2-root` and
`pieces-root` are aliases for `btrh`):

| Algorithm | Digest bytes | Default | Role |
|---|---:|:---:|---|
| sha256 | 32 | yes | Strong, default primary |
| sha1 | 20 | yes | Legacy lookup only |
| md5 | 16 | yes | Legacy lookup only |
| blake3-256 | 32 | yes | Strong |
| btrh | 32 (non-empty files) | yes | BitTorrent v2 file root; compare with size |
| sha512 | 64 | optional | Strong |
| sha384 | 48 | optional | Strong |
| sha3-256 | 32 | optional | Strong |
| sha3-512 | 64 | optional | Strong |
| blake2b-256 | 32 | optional | Strong |
| blake2b-512 | 64 | optional | Strong |

All identify entire regular-file contents, not BitTorrent info hashes.
`btrh` specifically is the BitTorrent v2 Merkle root of the file, the
`pieces root` value in the file tree. Digests are stored in binary rather
than hexadecimal text. The default five require 132 raw digest bytes per
non-empty distinct physical inode (100 bytes for empty files), plus SQLite
record and index overhead, not per hardlink alias.

The selected primary algorithm is determined by this fixed strongest-first
precedence (independent of config list order):

```text
sha3-512 > sha512 > blake2b-512 > sha384 > sha3-256 > sha256
         > blake3-256 > blake2b-256 > btrh > sha1 > md5
```

This is a deterministic policy within strength classes, not a claim that
SHA-256 is intrinsically more secure than BLAKE3-256. For the default list,
SHA-256 is primary. BTRH is ranked after ordinary strong digests because it
has a tree structure without domain separation between leaf and internal-node
hashing. Size is essential when comparing BTRH; the same digest can correspond
to different-size files without a cryptographic SHA-256 collision. A file comparison first checks size, then the strongest
shared algorithm; it must not fall back to weaker matching hashes when a
stronger hash disagrees. If the strongest matches but a secondary shared hash
disagrees, the result is a conflict, not a confirmed match. A match involving
only MD5/SHA-1 is a candidate, not enough to deduplicate. The reusable
`compare_hashes` helper implements this policy for canonical-name/raw-digest
maps. It does not check file sizes itself (the caller must check size first).
An empty-file BTRH marker (`None`) supplies no digest for the comparator;
ordinary hashes can still be compared for empty files.
The global analysis groups by (size, primary digest) and refuses weak-only
configurations or inconsistent secondary digests within primary groups.
Actual file replacement in a future phase must still byte-verify content.
MD5/SHA-1 are included for legacy identifiers, not security.

## BitTorrent v2 Merkle root

The `btrh` implementation follows [BEP 52](https://www.bittorrent.org/beps/bep_0052.html)
and the supplied [btrhsum.py](https://github.com/milahu/bittorrent-v2-merkle-root-hash-py/blob/main/btrhsum.py)
reference implementation for non-empty files:

1. Split a file into 16 KiB leaves (the last leaf may be shorter).
2. Hash each actual leaf using SHA-256.
3. Pad the leaf count to the next power of two using raw 32-byte zero values
   (not the SHA-256 of zero data).
4. Hash each ordered pair of child hashes using SHA-256, until one root remains.

The scanner feeds the BTRH implementation the same file chunks that it feeds
the ordinary hashing algorithms. It handles arbitrary chunk boundaries, and
does not read the file again. A binary-carry frontier retains at most one
complete subtree per tree height. Padding is performed using precomputed
perfect zero subtrees, without generating a potentially huge padding list.

This reduces auxiliary memory from O(file size / 16 KiB) leaf hashes to
O(log(file size / 16 KiB)) frontier nodes plus a partial 16 KiB leaf. For a
1 TiB file, a full list contains 67,108,864 leaf hashes (2 GiB of digest bytes
alone, before Python object/list overhead). The streaming frontier has at
most 27 levels, plus the small partial-leaf buffer; the scanner's normal shared
read buffer is separate. CPU work still includes the actual leaf and
internal-node hashing, so throughput depends on hardware and algorithms.
No additional dependency is required.

**Empty files:** BEP 52 defines no pieces root for a zero-length file.
A BTRH-enabled scan records a SQL NULL in that file's BTRH row, rather than
inventing a zero root or failing the scan. Normal hashes such as SHA-256 are
still computed. NULL is a completed not-applicable hash marker, not a missing
hash set; cache reuse and analysis handle it explicitly. If BTRH is the only
configured hash, empty files still form a distinct zero-byte group by size,
but have no searchable BTRH digest.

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
multi-day scan. Interactive stderr now displays one live tqdm progress bar per
HDD, rather than printing a new line on each database commit.

### Live progress

The total for each bar is the used space of its whole filesystem, calculated
in O(1) from `statvfs`:

```python
total = (f_blocks - f_bfree) * f_frsize
```

This is deliberately an approximation, not an extra traversal or a `du`
pre-scan. Other directories, filesystem overhead, sparse files, compression
and other allocation differences mean the bar may finish below 100% (or
occasionally exceed the estimate). A complete scan displays `COMPLETE` rather
than artificially filling the bar to 100%.

The bar advances for each content chunk hashed. For a resumed scan, the scanner
also credits each unchanged, validated cached inode once when it is encountered,
so previous work is reflected in the bar without rereading content. Hardlink
aliases do not contribute additional cached bytes; the in-memory set is bounded
by the commit batch, and committed entries are checked using the current attempt
ID and the existing SQLite inode index. Counters show entries, new hash sets,
cache hits and errors. The byte rate and ETA are estimates of scan coverage
(including cache hits), not exact physical disk transfer rate. `status` still
reports actual bytes read in the current attempt.

Errors are written with tqdm's cursor-safe logging, while successful database
commits do not add new log lines in interactive mode. Each completed drive
keeps its own bar until the other drives finish. Database durability and commit
intervals are unchanged.

If stderr is not a terminal, the progress display automatically falls back to
the original checkpoint log lines. You can explicitly request that behavior
with `scan --apply --no-progress`. You can tee output to a logfile, but use shell
`set -o pipefail` if you need the exact exit status:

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

A partly hashed file is **not** saved as a valid digest. All configured digests
for a file must be complete before they are stored together. It may have to be hashed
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

## Find files by hash

The `lookup` command queries an indexed digest without rereading the file.
Supply the algorithm explicitly; SHA-256, BLAKE3-256 and BTRH share the same
digest length, so guessing the algorithm from the number of characters is
ambiguous.

```bash
# Example: find the SHA-256 of the three bytes "abc"
sudo .venv/bin/python cas_manager.py --config cas-manager.toml lookup \
  sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad

# Legacy MD5 search: candidates, not proof of content identity
sudo .venv/bin/python cas_manager.py --config cas-manager.toml lookup \
  md5:900150983cd24fb0d6963f7d28e17f72

# Multiple known hashes: strongest drives the lookup, all must agree
sudo .venv/bin/python cas_manager.py --config cas-manager.toml lookup \
  md5:900150983cd24fb0d6963f7d28e17f72 \
  sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad
```

Search for a BitTorrent v2 file root (here the three-byte file "abc", which
has one leaf and therefore the same root as its plain SHA-256):

```bash
sudo .venv/bin/python cas_manager.py --config cas-manager.toml lookup \
  btrh:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad \
  --size 3
```

The optional `--size` filter checks exact file length in bytes against the
index. It is particularly important for BTRH: for example, a 64-byte file
containing the two leaf digests of a larger two-leaf file has the same root
as that larger file. Use the `length` value from the BitTorrent v2 file tree.
A root alone can return candidates of several sizes.

Every regular-file alias matching the supplied hash(es) is returned, with its
physical drive, size in bytes and escaped absolute physical path. Use
`--limit N` to cap the result count. Lookup is also available during scanning
but only includes committed paths observed in the latest attempt; it warns if
any drive is incomplete. It is an index lookup, not live verification that a
path still exists or that the file has not changed since scanning.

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

## Index structure (schema version 3)

- `meta`: schema version, configured algorithm set and primary content algorithm.
- `drives`: named filesystem, mount/root, stable identity guard, last attempt,
  status, counters, capacity/free/available bytes at completion.
- `inodes`: one record per (drive, inode). Size, allocated 512-byte block count,
  link count, mode, UID/GID, timestamps (ns) and flags.
  Device and filesystem identity are stored at the drive level; inode numbers
  are decimal strings so even unsigned 64-bit inode numbers fit.
- `hashes`: one full binary digest per (drive, inode, algorithm), with an
  index on (algorithm, digest) for fast lookup and a cascading foreign key to
  the inode. All digests in an inode's configured hash set commit atomically.
  For zero-byte files the `btrh` row has a SQL NULL digest (BEP 52 has no
  pieces root). All other digest values are binary BLOBs.
- `primary_content`: view of (drive, inode, size, digest) using the
  strongest configured algorithm for duplicate analysis. When BTRH is primary,
  the empty-file digest is NULL and all content groups include exact file size.
- `entries`: one record per physical relative path; drive, top-level object,
  entry kind, regular-file inode reference (if applicable), symlink target
  (when applicable), mode, owner/group, timestamps and last-seen generation.
  Paths and targets are **SQLite BLOBs**, preserving arbitrary Linux filenames;
  use `os.fsdecode()` when consuming them from Python. They are relative to the
  configured physical root, not `/cas/btih`.
- `contents`: view of distinct (size, primary digest) pairs across inodes.
- `errors`: error history with drive, generation, relative path, stage and time.

A committed cache record can outlive a failed scan and be reused. Until all
scans complete, the DB contains a **partial inventory plus prior cached records**.
Use `status` for progress, not the global `contents` view for definitive counts
during an incomplete scan.

Example SQL against a complete DB to inspect cross-drive content:

```sql
SELECT size, hex(digest) AS content_hash, count(*) AS inode_count,
       count(DISTINCT drive) AS drive_count
FROM primary_content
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
handling, filesystem identity checks, scan locking, and non-mutating dry-run. New tests include parallel multi-algorithm hashing
with one content read, atomic hash sets after a hard crash, digest lookup and
strong-hash conflict handling, missing-hash recovery, cascading stale digest
cleanup and rejection (not migration) of an older database. BTRH tests compare
against the supplied reference tree implementation over many boundary sizes,
fragmented incremental updates, partial leaves and zero padding. They also
cover empty-file NULL markers, parallel hash-set commits and resume, and a
constructed cross-size root match disambiguated by `lookup --size`.
The progress tests also cover real tqdm multi-drive rendering without checkpoint
log spam, unique-byte credit for hardlinks across batch boundaries, resume
credit, error reporting, the approximate filesystem-used total, and unchanged
database schema version.

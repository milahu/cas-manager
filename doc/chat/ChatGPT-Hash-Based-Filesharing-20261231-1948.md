# Hash Based Filesharing!

**User:** Anonymous  
**Created:** 2026/12/31 0:23:32  
**Updated:** 2026/12/31 0:30:44  
**Exported:** 2026/12/31 19:48:42  
**Link:** [<https://chatgpt.com/c/6b359273-9754-83ed-b2ce-e2fa116b25f2>](https://chatgpt.com/c/6b359273-9754-83ed-b2ce-e2fa116b25f2)

## Prompt:

12/31/2026, 12:26:18 AM

what filesharing software is based on file hashes?

example: bittorrent v2 defines the "bittorrent root hash" ("btrh") which is a file hash, which can be used to identify (and share) files across torrents (in contrast, the "btih" hash of bittorrent v1 is a "directory hash")

what about eDonkey?

what about Kademlia/Kazaa?

what about the "TTH" hash?

example: some shadow libraries prefer to identify files by their MD5 hash (examples: library genesis, annas archive)

example: IPFS

do you know some more filesharing/filehosting apps?

## Response:

12/31/2026, 12:26:21 AM

> **⁨Searched⁩ ⁨⁨10⁩ websites⁩**
>
> Worked for a few seconds

There are quite a few file-sharing systems based on **content-addressed file identification**, rather than filenames, paths, URLs or torrent-level identifiers.

The particularly interesting ones are those where knowing only the file hash is sufficient to search for and potentially download the file, independently of its original filename, uploader or collection.

It is useful to distinguish four mechanisms:

- **Whole-file hash:** A hash of the raw file contents, such as MD5, SHA-1 or SHA-256.
- **File-level tree hash:** A hash derived from chunks of a file, such as TTH, ED2K or BitTorrent v2's file root.
- **Content-addressed object or DAG:** A hash identifying a structured object, potentially representing a file or directory, as in IPFS.
- **Collection or metadata hash:** A hash identifying a collection or its metadata, as in BitTorrent v1's BTIH.

## 1. Traditional P2P file-sharing networks

| Network / protocol | File identifier | Hash size | Clients |
|----|----|---:|----|
| eDonkey2000 | ED2K (MD4-based) | 128 bits | eMule, aMule, MLDonkey |
| Overnet | ED2K | 128 bits | Overnet, MLDonkey |
| Kad | ED2K | 128 bits | eMule, aMule |
| FastTrack | UUHash | 160 bits | Kazaa, Grokster, giFT |
| Gnutella | SHA-1 | 160 bits | LimeWire, gtk-gnutella |
| Gnutella2 | SHA-1, TTH, bitprint | 160/192 bits | Shareaza |
| Direct Connect (DC++) | TTH | 192 bits | DC++, AirDC++, EiskaltDC++ |
| Advanced Direct Connect (ADC) | TTH | 192 bits | AirDC++, DC++ |
| Ares Galaxy | SHA-1 | 160 bits | Ares Galaxy |
| BitTorrent v2 | BTRH / SHA-256 Merkle root | 256 bits | libtorrent-based clients |
| GNUnet | CHK | Composite | GNUnet |
| RetroShare | SHA-1 | 160 bits | RetroShare |
| Winny | MD5-based identifier | 128 bits | Winny |
| Perfect Dark | SHA-256-based identifier | 256 bits | Perfect Dark |

Some of these networks are historical or effectively abandoned. The table describes their protocol designs, not verified present-day availability.

### eDonkey2000 / eMule / aMule

**ED2K is exactly the kind of hash you are looking for.** Files can be identified independently of their names and directories.

The ED2K algorithm works as follows:

1.  Split the file into chunks of 9,728,000 bytes (9,500 KiB).
2.  Calculate the MD4 hash of each chunk.
3.  Concatenate the binary chunk hashes.
4.  Calculate the MD4 hash of that concatenation.

Files smaller than one chunk use their ordinary MD4 hash. There is also a historical edge case involving files whose size is an exact multiple of the chunk size.

The link format is:

Or as a magnet link:

eMule additionally supports **AICH (Advanced Intelligent Corruption Handling)**, a SHA-1-based hash tree using smaller blocks, primarily for integrity verification and corruption recovery.

aMule and eMule share the same file-identification scheme and Kad implementation. <Cite ref="turn571025search12"/>

### Kademlia / Kad / Overnet

Kademlia itself is not a file-sharing protocol. It is a distributed hash table (DHT) algorithm.

Different applications use Kademlia to locate different kinds of objects.

| Kademlia implementation | What it locates                       |
|-------------------------|---------------------------------------|
| eMule Kad               | Sources for ED2K file hashes          |
| Overnet                 | Sources for ED2K file hashes          |
| BitTorrent Mainline DHT | Peers for torrent infohashes          |
| IPFS DHT                | Providers of content-addressed blocks |
| Ethereum discovery      | Network nodes                         |

eMule Kad is particularly interesting because it supports both keyword-based discovery and file-hash-based source discovery without requiring central eDonkey servers.

### Kazaa / FastTrack

Kazaa uses **UUHash**, also known as FastTrack Hash.

It is a 20-byte identifier consisting of:

- A 16-byte MD5 hash of the first 300 KiB of the file, or the entire file if smaller.
- A 4-byte rolling checksum derived from sampled portions of the file and its size.

Its magnet namespace is:

The major disadvantage is that it does not cryptographically cover every byte of a large file. Different files can deliberately be constructed with identical UUHashes much more easily than with proper full-content hashes.

This contributed to FastTrack's problems with fake and corrupted files. <Cite ref="turn571025search2"/>

Kazaa's FastTrack network and eMule's Kad network are unrelated protocols.

### TTH - Tiger Tree Hash

TTH is probably one of the best historical examples of file-level content addressing.

It is used extensively by the Direct Connect ecosystem, including DC++, AirDC++ and ADC clients.

<card gap={2}>
  <svg viewBox="0 0 340 220" width="100%">
    {#each [[170,42,85,91],[170,42,255,91],[85,111,43,161],[85,111,127,161],[255,111,213,161],[255,111,297,161]] as l}
      <line x1={l[0]} y1={l[1]} x2={l[2]} y2={l[3]} stroke="currentColor" opacity=".45"/>
    {/each}
    {#each [{x:170,y:26,t:"TTH root"},{x:85,y:101,t:"Tiger hash"},{x:255,y:101,t:"Tiger hash"},{x:43,y:172,t:"Leaf 1"},{x:127,y:172,t:"Leaf 2"},{x:213,y:172,t:"Leaf 3"},{x:297,y:172,t:"Leaf 4"}] as n}
      <rect x={n.x-37} y={n.y-15} width="74" height="30" rx="5" fill="#64748b" fillOpacity=".12" stroke="#64748b"/>
      <text x={n.x} y={n.y+4} fontSize="11" textAnchor="middle" fill="currentColor">{n.t}</text>
    {/each}
    {#each [43,127,213,297] as x}
      <text x={x} y="207" fontSize="10" textAnchor="middle" fill="currentColor">1024 bytes</text>
    {/each}
  </svg>
  <caption>Illustration of a Tiger Tree Hash for a four-block file.</caption>
</card>

TTH uses:

- 1,024-byte leaf blocks.
- The Tiger cryptographic hash function.
- A binary Merkle tree.
- A 192-bit root hash.
- Usually a 39-character Base32 representation.

Magnet format:

ADC even allows file requests using a virtual `TTH/HASH` path instead of the original filename.

TTH has many of the same desirable properties as BitTorrent v2's file root hash, but predates it by many years.

### Gnutella / Gnutella2

Gnutella identifies files using ordinary whole-file SHA-1 hashes.

Gnutella2 and some Gnutella clients additionally support **bitprint**, which combines two hashes:

This gives you both a conventional whole-file digest and a tree hash that can support partial verification.

**Shareaza** is particularly interesting because it supports multiple networks and hash types simultaneously: SHA-1, TTH, ED2K, MD5 and BitTorrent infohashes. It is a historical example of interoperability between different content-identification schemes. \<Cite refs={\["turn571025search5","turn571025search12"\]}/\>

### BitTorrent v2

There is one important distinction concerning BTRH.

| Identifier | Identifies                              |
|------------|-----------------------------------------|
| `btih`     | SHA-1 hash of v1 torrent metadata       |
| `btmh`     | Multihash-formatted v2 torrent infohash |
| `btrh`     | Individual file's Merkle root           |

BEP 52 guarantees that identical nonempty files have identical file root hashes, using SHA-256 and 16 KiB leaf blocks. <Cite ref="turn571025search4"/>

However, **cross-torrent file identification is not the same as cross-torrent peer discovery**. Standard BitTorrent DHT discovery still operates on torrent infohashes. A BTRH alone does not generally allow a standard client to locate all torrents containing that file.

This makes ED2K and TTH arguably more complete file-level sharing mechanisms in terms of native file discovery.

Specifications: [BEP 52](https://www.bittorrent.org/beps/bep_0052.html) and [BEP 9](https://www.bittorrent.org/beps/bep_0009.html).

## 2. Modern content-addressed storage and sharing

There are also newer systems that generalize the idea beyond conventional P2P file sharing.

| System | Identifier | What is addressed |
|----|----|----|
| <Entity value="IPFS" category="software"/> | CID / multihash | Blocks, files, directories |
| <Entity value="Filecoin" category="software"/> | PieceCID, payload CID | Data and storage pieces |
| <Entity value="GNUnet" category="software"/> | CHK | Files and directories |
| <Entity value="Freenet / Hyphanet" category="software"/> | CHK | Encrypted content |
| <Entity value="Tahoe-LAFS" category="software"/> | Cryptographic capabilities | Encrypted files |
| <Entity value="Bitzi" category="software"/> | Bitprint | File metadata records |
| <Entity value="Camlistore / Perkeep" category="software"/> | SHA-224, legacy SHA-1 | Blobs |
| <Entity value="casync" category="software"/> | SHA-512/256 or SHA-256 | Chunks and indexes |
| <Entity value="Git" category="software"/> | SHA-1 / SHA-256 | Blobs, trees, commits |
| <Entity value="Git LFS" category="software"/> | SHA-256 | Raw file contents |
| <Entity value="Nix" category="software"/> | Content hashes | Store objects, archives |
| <Entity value="Syncthing" category="software"/> | SHA-256 block hashes | File blocks |

Not all of these offer public hash-based discovery. Some are storage, synchronization or distribution systems rather than public file-sharing networks.

### IPFS

[IPFS](https://ipfs.tech/) is the most prominent general-purpose implementation of content addressing.

It uses CIDs (Content Identifiers), which incorporate information about the hash algorithm and data encoding.

However, an IPFS file CID is generally **not simply the SHA-256 hash of the raw file**.

The resulting CID can depend on:

- Chunk size and chunking algorithm.
- DAG structure.
- Codec.
- Raw-leaf configuration.
- Included metadata.

Consequently, two identical files can have different IPFS CIDs if imported using different settings. This differs from ED2K, TTH and BTRH, which define standardized file hashing procedures.

### GNUnet

[GNUnet](https://www.gnunet.org/) supports anonymous content-addressed file sharing using CHKs (Content Hash Keys).

Files are represented as trees of encrypted blocks. The identifier contains the information necessary to retrieve and decrypt the content. <Cite ref="turn571025search10"/>

### Hyphanet (formerly Freenet)

[Hyphanet](https://www.hyphanet.org/) also supports Content Hash Keys.

Content is stored and retrieved through a distributed network. CHKs incorporate cryptographic addressing and decryption information rather than being ordinary raw-file hashes.

### Git LFS

[Git LFS](https://git-lfs.com/) is an interesting centralized or federated counterpart to P2P file sharing.

Its pointer files contain:

Unlike ordinary Git blob hashes, Git LFS uses the SHA-256 hash of the raw file contents.

The limitation is that you need a suitable LFS server or repository context to retrieve the object.

## 3. File hosting, archives and software repositories

There are numerous centralized systems that use file hashes as database keys, retrieval identifiers or deduplication identifiers.

| Service / ecosystem | Hash | Purpose |
|----|----|----|
| Library Genesis | MD5 | Book file identification |
| Anna's Archive | MD5 | Cross-collection file identification |
| VirusTotal | MD5, SHA-1, SHA-256 | File and analysis lookup |
| MalwareBazaar | SHA-256 | Sample identification |
| Software Heritage | SHA-1, Git SHA-1, SHA-256, BLAKE2s | Archived source code |
| Wikimedia Commons | SHA-1 | File identification and duplicate lookup |
| Hugging Face Hub / LFS | SHA-256 | Large file objects |
| Docker / OCI registries | SHA-256 | Blobs, manifests and layers |
| Bazel remote cache | SHA-256, among others | Content-addressable build artifacts |
| Catbox.moe | Internal SHA-256 deduplication | Duplicate detection, not public hash addressing |
| Internet Archive | MD5, SHA-1, CRC32 | File metadata and integrity |

A particularly interesting project is [Software Heritage](https://www.softwareheritage.org/), which defines persistent identifiers called **SWHIDs**.

For example:

It can identify archived source code content independently of its original repository or filename, although the content identifier uses Git-style hashing rather than raw-file SHA-1.

## 4. Magnet links as a universal file identifier

The magnet URI scheme was originally designed to be more general than BitTorrent.

It can represent several independent hashes for the same file.

| URN namespace     | Algorithm               | Hex length |
|-------------------|-------------------------|-----------:|
| `urn:md4:`        | MD4                     |         32 |
| `urn:md5:`        | MD5                     |         32 |
| `urn:sha1:`       | SHA-1                   |         40 |
| `urn:sha256:`     | SHA-256                 |         64 |
| `urn:ed2k:`       | ED2K                    |         32 |
| `urn:aich:`       | AICH                    |         40 |
| `urn:tree:tiger:` | TTH                     |         48 |
| `urn:bitprint:`   | SHA-1 + TTH             |  Composite |
| `urn:uuHash:`     | FastTrack UUHash        |         40 |
| `urn:btih:`       | BitTorrent v1 infohash  |         40 |
| `urn:btmh:`       | BitTorrent v2 multihash |   Variable |
| `urn:btrh:`       | BitTorrent v2 file root |         64 |

The table shows digest lengths in hexadecimal, not necessarily the actual encoding used in magnet links. Some namespaces are conventional or proposed rather than universally standardized or implemented.

A hypothetical multi-network magnet link could look like this:

Such a link could theoretically allow a multi-protocol downloader to locate the same file across several independent networks. Actual support depends on the client.

## 5. Which hashes are worth calculating for a universal file database?

If your goal is to create a universal file index that connects different file-sharing networks, archives and hosting services, I would store the following hashes for every file.

<card gap={2}>
  {#each [{name:"MD5",bits:128,desc:"Digital libraries and legacy databases"},{name:"SHA-1",bits:160,desc:"Gnutella, RetroShare and archives"},{name:"SHA-256",bits:256,desc:"Modern storage and raw-file identification"},{name:"ED2K",bits:128,desc:"eDonkey, eMule, Kad and Overnet"},{name:"TTH",bits:192,desc:"Direct Connect, ADC and Gnutella2"},{name:"BTRH",bits:256,desc:"BitTorrent v2 cross-torrent matching"},{name:"AICH",bits:160,desc:"eMule integrity verification"},{name:"BLAKE3",bits:256,desc:"Fast modern content hashing"}] as h}
    <row align="center">
      <box width="70px"><text weight="medium">{h.name}</text></box>
      <box flex={1} gap=1>
        <box height={8} radius="sm" background="surface-tertiary">
          <box height={8} radius="sm" background="#648ab5" width={`${h.bits/256*100}%`}/>
        </box>
        <caption>{h.desc}</caption>
      </box>
      <caption>{h.bits} bit</caption>
    </row>
  {/each}
</card>

Also store file size, known filenames, IPFS CIDs and the torrent infohashes of all known torrents containing the file.

MD5, SHA-1 and MD4-based hashes remain useful for legacy interoperability, but should not be trusted alone for adversarial integrity verification.

### Useful hashing software

- [RHash](https://github.com/rhash/RHash) - particularly useful because it supports ED2K, AICH, TTH, MD5, SHA-1, SHA-256, BTIH and many other algorithms.
- [hashdeep](https://github.com/jessek/hashdeep) - recursive file hashing and auditing.
- [BLAKE3 / b3sum](https://github.com/BLAKE3-team/BLAKE3) - high-performance modern hashing.
- [libtorrent](https://www.libtorrent.org/) - BitTorrent v2 file trees and Merkle hashing.
- [Kubo](https://github.com/ipfs/kubo) - IPFS CID calculation and content distribution.

## 6. My shortlist of the most interesting protocols

For your specific interest in filename-independent, file-level content addressing, these are the systems I would investigate first:

| Protocol      | Main advantage                                           |
|---------------|----------------------------------------------------------|
| ED2K + Kad    | Decentralized discovery directly by file hash            |
| TTH + ADC     | Standardized file-level Merkle addressing                |
| Gnutella2     | Multiple interoperable hash identifiers                  |
| IPFS          | General-purpose distributed content addressing           |
| GNUnet        | Anonymous content-addressed sharing                      |
| Hyphanet      | Distributed encrypted content storage                    |
| BitTorrent v2 | File-level hashing within a large distribution ecosystem |
| Git LFS       | Standard raw SHA-256 addressing over HTTP                |

**The biggest missing feature in the modern file-sharing ecosystem is a universal hash-to-source resolution service.** Something that accepts MD5, SHA-256, ED2K, TTH or BTRH and returns all known equivalent hashes, torrents, IPFS CIDs, P2P sources and HTTP mirrors for the same file.

Magnet links provide much of the vocabulary needed for such a system, and Shareaza and Bitzi are interesting historical precedents for parts of this idea.

## Response:

12/31/2026, 12:26:22 AM

------------------------------------------------------------------------

Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)

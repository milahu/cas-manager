# Hash Based Filesharing!

**User:** Anonymous  
**Created:** 2026/12/31 0:23:32  
**Updated:** 2027/1/1 12:40:13  
**Exported:** 2027/1/1 12:44:02  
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

## Prompt:

1/1/2027, 11:30:11 AM

# Response annotations:

<response-annotations>
[{"id":"95e4230f-74f4-4dfd-909f-4f714f609158","text":"Magnet links as a universal file identifier","source":{"contentOffsets":{"startOffset":9506,"endOffset":9549},"bodyOffsets":{"startOffset":9396,"endOffset":9439},"messageId":"69608ca5-0a60-4428-beb9-631c54c680d7","startOffset":9506,"endOffset":9549}}]
</response-annotations>

## My request:

> Magnet links as a universal file identifier

side question:

do you know p2p filesharing tools that support fetching files by their MD5 hash from multiple sources/mirrors? these sources can be simple HTTP servers with a CAS filesystem ([<https://github.com/milahu/cas-filesystem-spec>](https://github.com/milahu/cas-filesystem-spec)) which serve the file from an URL like `http://example.com/cas/md5/{md5_hash}`), or these sources can be peer-to-peer networks (DHT, Kad, Edonkey, ...) (but they have to support fetching files by their MD5 hash)

## Response:

1/1/2027, 11:30:15 AM

> **⁨Searched⁩ ⁨⁨5⁩ websites⁩**
>
> **⁨Searched⁩ ⁨⁨9⁩ websites⁩**
>
> Worked for 10s

The combination you are looking for is quite specific:

- **Raw-file MD5 as the primary content identifier**, not ED2K, TTH, SHA-1 or a torrent infohash.
- Multiple interchangeable sources for the same file.
- Support for ordinary HTTP servers exposing a content-addressed filesystem.
- Ideally, decentralized discovery of additional sources through a DHT or another P2P network.
- No requirement for the original filename, directory structure or torrent metadata.

There are existing tools that implement parts of this design. However, MD5-based decentralized source discovery is much less common than SHA-1, ED2K or TTH-based discovery.

## 1. aria2 - probably the simplest existing solution for HTTP mirrors

[aria2](https://github.com/aria2/aria2) already supports segmented downloads from multiple HTTP servers, with MD5 verification.

This gives you:

- Parallel downloads from multiple mirrors.
- HTTP Range requests.
- Automatic retries and mirror failover.
- Resumable downloads.
- MD5 verification.
- JSON-RPC API for integration into other applications.
- HTTP, HTTPS, FTP, SFTP and BitTorrent support.

aria2 can even combine HTTP and BitTorrent sources when the corresponding torrent metadata is available. \<Cite refs={\["turn943821search0","turn943821search1","turn943821search2"\]}/\>

**Missing features:** native MD5-based peer discovery, uploading files to other MD5-based peers, and automatic expansion of CAS server URL templates.

A relatively small wrapper around aria2 could implement the HTTP part of your proposal.

## 2. Metalink - an existing standard for exactly this kind of download

Metalink is an IETF-standardized format for describing files, checksums and multiple interchangeable download sources.

See [RFC 5854 - The Metalink Download Description Format](https://www.rfc-editor.org/rfc/rfc5854).

For example, `file.meta4`:

Download it using:

Metalink also supports piece hashes, mirror priorities and geographical preferences.

There is also [RFC 6249 - Metalink/HTTP](https://www.rfc-editor.org/rfc/rfc6249), which communicates mirror information through HTTP headers instead of separate XML files.

Metalink is particularly relevant to your CAS filesystem because the servers themselves do not need to implement Metalink. They can simply be static HTTP servers.

## 3. Shareaza - the most promising existing P2P client

[Shareaza](https://shareaza.sourceforge.net/) is probably the closest historical implementation of your idea.

It supports:

- Multiple hashes identifying the same file.
- MD5 hashing.
- HTTP download sources.
- Multi-source segmented downloads.
- Gnutella, Gnutella2, eDonkey and BitTorrent.
- Magnet links with explicit HTTP sources (`xs` and `as` parameters).
- Alternate source discovery.

Its magnet documentation explicitly describes combining P2P sources with HTTP and FTP mirrors. <Cite ref="turn696969search1"/>

For example:

However, I could not confirm that an unmodified Shareaza client will accept this particular MD5-only magnet and perform decentralized MD5-based source discovery.

**Shareaza's ability to calculate and store MD5 hashes does not necessarily mean that its underlying networks can search by MD5.** Its source code would be worth investigating.

## 4. Which P2P networks actually support raw MD5?

| Network | Native identifier | MD5-only retrieval |
|----|----|----|
| eDonkey | ED2K | No |
| eMule Kad | ED2K | No |
| Overnet | ED2K | No |
| Gnutella | SHA-1 | No |
| Gnutella2 | Multiple URN types | Potentially; implementation-dependent |
| FastTrack | UUHash | No |
| Direct Connect | TTH | No |
| BitTorrent | BTIH / BTMH | No |
| IPFS | CID | No, not in standard implementations |
| Napster / OpenNap | Partial MD5 | No, not raw-file MD5 |
| Winny | MD5-based identifiers | Unverified |
| Shareaza | Multiple hashes | Unverified for MD5-only discovery |

Napster is an interesting historical example. It used MD5, but only hashed approximately the first 300 KB of MP3 files, excluding certain metadata. Consequently, its MD5 identifiers are incompatible with ordinary `md5sum` output. <Cite ref="turn696969search6"/>

I haven't found a verified, maintained, general-purpose P2P network that natively supports all your requirements.

## 5. An existing standard you should know: URI resolution (N2R)

This might be even more relevant to your [CAS filesystem specification](https://github.com/milahu/cas-filesystem-spec) than Metalink.

There is an old experimental Internet standard:

**[RFC 2483 - URI Resolution Services Necessary for URN Resolution](https://www.rfc-editor.org/rfc/rfc2483)**

It defines several operations for resolving resource identifiers.

| Operation | Meaning                       |
|-----------|-------------------------------|
| N2R       | Name to resource              |
| N2L       | Name to location              |
| N2Ls      | Name to multiple locations    |
| N2C       | Name to resource description  |
| N2Cs      | Name to multiple descriptions |

Gnutella and Shareaza historically used HTTP endpoints like:

Your proposal is effectively a filesystem-friendly version of N2R:

An MD5-based implementation could use either:

or:

The advantage of your approach is that **a completely static HTTP server can implement the protocol without any application-specific server software**.

## 6. Building MD5-based peer discovery using an existing DHT

There are several libraries that could implement the missing source-discovery layer without implementing a complete new P2P transport protocol.

| Library | Language | DHT |
|----|----|----|
| [libp2p](https://libp2p.io/) | Rust, Go, JS, others | Kademlia |
| [OpenDHT](https://github.com/savoirfairelinux/opendht) | C++ | Kademlia-based |
| [bittorrent-dht](https://github.com/webtorrent/bittorrent-dht) | JavaScript | Mainline DHT |
| [jech/dht](https://github.com/jech/dht) | C | Mainline DHT |
| [bmuller/kademlia](https://github.com/bmuller/kademlia) | Python | Kademlia |

For example, you could define a 160-bit DHT lookup key:

The SHA-1 operation here is just a mapping into the DHT keyspace, not a hash of the file itself.

A dedicated DHT could then associate that key with providers of the file.

The important limitation is that the standard BitTorrent DHT returns peer IP addresses and ports, not arbitrary HTTP URLs. You would need to define an additional convention or use a DHT supporting provider records or arbitrary values. I would also prefer a separate DHT network rather than repurposing the public BitTorrent DHT.

## 7. A minimal architecture: CAS + DHT + aria2

I think this would be a particularly elegant implementation of your proposal.

<card gap={3}>
  <svg viewBox="0 0 340 350" width="100%">
    <rect x="76" y="5" width="188" height="42" rx="7" fill="#64748b" fillOpacity=".12" stroke="#64748b"/>
    <text x="170" y="22" fontSize="11" textAnchor="middle" fill="currentColor">Content identifier</text>
    <text x="170" y="36" fontSize="11" fontWeight="bold" textAnchor="middle" fill="currentColor">urn:md5:HASH</text>
    <path d="M170 47 V62 H83 V77 M170 62 H257 V77" fill="none" stroke="currentColor" opacity=".5"/>
    <rect x="8" y="77" width="150" height="48" rx="7" fill="#64748b" fillOpacity=".1" stroke="#64748b"/>
    <text x="83" y="96" fontSize="11" fontWeight="bold" textAnchor="middle" fill="currentColor">Static mirror list</text>
    <text x="83" y="111" fontSize="10" textAnchor="middle" fill="currentColor">Configured CAS servers</text>
    <rect x="182" y="77" width="150" height="48" rx="7" fill="#64748b" fillOpacity=".1" stroke="#64748b"/>
    <text x="257" y="96" fontSize="11" fontWeight="bold" textAnchor="middle" fill="currentColor">Kademlia DHT</text>
    <text x="257" y="111" fontSize="10" textAnchor="middle" fill="currentColor">Dynamic peer discovery</text>
    <path d="M83 125 V141 H170 M257 125 V141 H170 V155" fill="none" stroke="currentColor" opacity=".5"/>
    <rect x="50" y="155" width="240" height="43" rx="7" fill="#64748b" fillOpacity=".1" stroke="#64748b"/>
    <text x="170" y="172" fontSize="11" fontWeight="bold" textAnchor="middle" fill="currentColor">Source resolver</text>
    <text x="170" y="187" fontSize="10" textAnchor="middle" fill="currentColor">Generate HTTP CAS URLs</text>
    <path d="M170 198 V213 H56 V226 M170 213 V226 M170 213 H284 V226" fill="none" stroke="currentColor" opacity=".5"/>
    {#each [56,170,284] as x,i}
      <rect x={x-49} y="226" width="98" height="42" rx="6" fill="#64748b" fillOpacity=".1" stroke="#64748b"/>
      <text x={x} y="243" fontSize="10" textAnchor="middle" fill="currentColor">{["HTTP mirror 1","HTTP mirror 2","P2P HTTP peer"][i]}</text>
      <text x={x} y="257" fontSize="9" textAnchor="middle" fill="currentColor">/cas/md5/...</text>
      <path d={`M${x} 268 V281 H170 V294`} fill="none" stroke="currentColor" opacity=".5"/>
    {/each}
    <rect x="76" y="294" width="188" height="48" rx="7" fill="#16a34a" fillOpacity=".08" stroke="#16a34a"/>
    <text x="170" y="312" fontSize="11" fontWeight="bold" textAnchor="middle" fill="currentColor">aria2 / download engine</text>
    <text x="170" y="328" fontSize="10" textAnchor="middle" fill="currentColor">Parallel ranges + hash verification</text>
  </svg>
</card>

Every peer would be both an HTTP server and a downloader. The DHT would only be responsible for discovery.

There would be no need for a specialized file-transfer protocol.

### Example hypothetical CLI

With explicit mirrors:

### Example configuration

This is a proposed architecture, not an existing application.

## 8. Extending magnet links with CAS servers

I noticed that your CAS filesystem repository already references the `cas` magnet parameter proposal in [libtorrent issue \#7960](https://github.com/arvidn/libtorrent/issues/7960). <Cite ref="turn943821view0"/>

That seems like a natural extension for this use case.

Instead of repeating complete file URLs:

You could specify CAS roots:

Or use generic URI templates, as defined in [RFC 6570](https://www.rfc-editor.org/rfc/rfc6570):

The benefit of URI templates is that they can also support servers with nonstandard directory layouts, including existing file archives.

For example:

This would allow interoperability without requiring existing servers to reorganize their storage.

## 9. Related standards and projects

These are not necessarily MD5-compatible, but are architecturally relevant.

| Project | Relevant feature |
|----|----|
| [RFC 6920 - Naming Things with Hashes](https://www.rfc-editor.org/rfc/rfc6920) | Standardized hash-based URIs and HTTP resolution |
| [Metalink](https://www.rfc-editor.org/rfc/rfc5854) | Multiple mirrors and file hashes |
| [Metalink/HTTP](https://www.rfc-editor.org/rfc/rfc6249) | Mirror discovery through HTTP headers |
| [Shareaza](https://shareaza.sourceforge.net/) | Multi-network and HTTP downloads |
| [apt-p2p](https://github.com/etotheipi/apt-p2p) | Historical DHT-based package distribution |
| [apt-transport-ipfs](https://github.com/JaJuMa/apt-transport-ipfs) | Content-addressed package distribution |
| [Perkeep](https://github.com/perkeep/perkeep) | HTTP-accessible content-addressed blobs |
| [Rucio](https://github.com/ogarcia/rucio) | BLAKE3 file addressing and Kademlia discovery |
| [zsync](http://zsync.moria.org.uk/) | Partial downloads using static HTTP servers |
| [casync](https://github.com/systemd/casync) | Content-addressed chunk distribution |
| [git-annex](https://git-annex.branchable.com/) | Hash-addressed files across multiple storage remotes |

### git-annex deserves particular attention

It supports MD5-based storage backends, including `MD5` and `MD5E`, and manages copies of files across different storage locations.

It supports local disks, HTTP servers, SSH servers, object storage and custom special remotes.

Its architecture is quite close to a distributed CAS filesystem. However, it generally requires repository metadata and does not provide global MD5-based DHT discovery or simultaneous multi-mirror segmented downloads.

## 10. Comparison

<card gap={2}>
  <caption>Support for your specific requirements</caption>
  <table>
    <table-row>
      <table-cell>Software</table-cell>
      <table-cell>Raw MD5</table-cell>
      <table-cell>HTTP mirrors</table-cell>
      <table-cell>P2P discovery</table-cell>
    </table-row>
    {#each [["aria2",2,2,0],["Metalink",2,2,0],["Shareaza",1,2,1],["git-annex",2,1,0],["eMule",0,1,2],["IPFS",0,1,2],["Rucio",0,0,2],["Proposed CAS client",2,2,2]] as r}
      <table-row>
        <table-cell>{r[0]}</table-cell>
        {#each r.slice(1) as v}
          <table-cell>
            {#if v===2}<icon name="check-circle-filled" color="success" size="lg"/>{:else if v===1}<icon name="minus-circle" color="warning" size="lg"/>{:else}<icon name="x-circle" color="secondary" size="lg"/>{/if}
          </table-cell>
        {/each}
      </table-row>
    {/each}
  </table>
  <row wrap="wrap" gap={3}>
    <caption><icon name="check-circle-filled" color="success"/> Supported</caption>
    <caption><icon name="minus-circle" color="warning"/> Partial or unverified</caption>
    <caption><icon name="x-circle" color="secondary"/> Not supported</caption>
  </row>
  <caption>P2P discovery refers to each application's native hash type, not necessarily MD5.</caption>
</card>

## 11. One problem with using only MD5

Apart from MD5's known collision vulnerabilities, there is another practical problem: whole-file hashes cannot verify individual downloaded chunks.

Suppose you download a 10 GB file from five mirrors. One malicious or malfunctioning mirror sends corrupted bytes.

You discover the problem only after completing the download, and you cannot determine which chunk was corrupted from the MD5 alone.

An optional piece-hash manifest could solve this while preserving MD5 as the lookup identifier.

Such a manifest must itself be authenticated or treated as untrusted until the file is independently verified.

Alternatively, BTRH could serve as the optional tree hash.

MD5 would remain useful as a legacy lookup key, while SHA-256 or another strong hash could provide integrity verification when obtained from a trusted source.

------------------------------------------------------------------------

**My preferred approach would be to combine aria2, a generic CAS URL resolver and a small Kademlia-based provider discovery service.**

This avoids reinventing HTTP transfers, segmented downloads, bandwidth management and resumable downloads. The only genuinely new component would be decentralized discovery of servers holding a particular content hash.

It would also make participation extremely easy: anyone with a collection of files could expose their CAS directory using nginx, Apache, Caddy or even Python's HTTP server. They would not necessarily need to run specialized P2P software themselves.

## Prompt:

1/1/2027, 12:16:50 PM

# Response annotations:

<response-annotations>
[{"id":"b3fa0c0e-fb2b-429a-99c3-099a33ec54d2","text":"The SHA-1 operation here is just a mapping into the DHT keyspace, not a hash of the file itself.","source":{"contentOffsets":{"startOffset":6102,"endOffset":6198},"bodyOffsets":{"startOffset":6035,"endOffset":6131},"messageId":"a90736f9-0a52-49eb-b003-922af824391c","startOffset":6105,"endOffset":6201}}]
</response-annotations>

## My request:

> The SHA-1 operation here is just a mapping into the DHT keyspace, not a hash of the file itself.

try harder to find existing solutions:

- map MD5 hashes to SHA1 hashes (to be used in SHA1-based DHT networks)
- MD5-based DHT networks

i am looking for "existing solutions", or at least "working prototypes" or "proof of concept" software

## Response:

1/1/2027, 12:16:51 PM

I’ll look for actual implementations, including older P2P systems and experimental projects, and distinguish MD5-derived routing keys from software that retrieves files using their raw MD5 digest.

I found two substantially better leads: OpenFT explicitly supports MD5 source searches, and KadNode can use arbitrary hexadecimal identifiers on the BitTorrent DHT. I’m checking how complete those implementations are, and whether their hashes match `md5sum`.

## Prompt:

1/1/2027, 12:18:27 PM

also try to find software which helps with the migration from old MD5 hashes to newer hashes (including tree hashes for large files)

## Response:

1/1/2027, 12:18:27 PM

> **⁨Searched⁩ ⁨⁨23⁩ websites⁩**
>
> **Searched the web**
>
> **Searched the web**
>
> Switched to 6.2 Sol High for a more complex task

I found several much closer matches this time, including a tool that can already use MD5 identifiers with the public BitTorrent DHT, and software specifically designed for migrating content-addressed storage to newer hashes.

# 1. KadNode - MD5-based discovery using the existing BitTorrent DHT

**[mwarning/KadNode](https://github.com/mwarning/KadNode)**

This is arguably the most immediately useful discovery.

KadNode implements decentralized name resolution on top of the existing BitTorrent Mainline DHT. It is not a torrent client.

Crucially, it supports announcing and looking up arbitrary hexadecimal identifiers. Its manual documents that identifiers shorter than the DHT's 160-bit key size are padded with zeros, while longer identifiers are truncated. \<Cite refs={\["turn939149904search3","turn939149904search4"\]}/\>

This means that a 128-bit MD5 hash can be used without creating a separate DHT network.

### Example application to your CAS filesystem

On a machine hosting the file, using KadNode's console:

On a machine looking for the file:

KadNode can return the addresses of announcing peers. A downloader could then construct URLs such as:

This uses:

- An existing DHT implementation and network.
- Existing command-line software.
- Standard MD5 file hashes.
- Ordinary HTTP servers.
- No torrent metadata.

The CAS-specific URL construction and file verification still require a wrapper. I have not run this particular combination, but the underlying announcement and lookup functionality is implemented and documented.

# 2. OpenFT / giFT - native MD5-based file discovery

- [giFT-OpenFT source code](https://sourceforge.net/projects/gift/files/gift-openft/)
- [OpenFT protocol documentation](https://sphere.chronosempire.org.uk/~HEx/tmp/openft/docs/openft-searching.old.html/)

OpenFT is particularly interesting because its protocol explicitly supports a **source search by MD5 hash**.

The source search takes a 32-character hexadecimal MD5 identifier and discovers other users offering the corresponding file. \<Cite refs={\["turn939149904search0","turn662399361search2"\]}/\>

This is actual historical file-sharing software, not merely a protocol proposal.

- MD5-based source discovery: Yes.
- Multiple sources: Yes.
- DHT: No, supernode-based network.
- Open source: Yes.
- Still packaged: [NetBSD pkgsrc](https://ftp.netbsd.org/pub/pkgsrc/current/pkgsrc/net/gift-openft/index.html).

I could not establish whether the original network remains operational, or independently verify from the hashing implementation that its MD5 always covers the entire file.

# 3. P2PP - an actual configurable MD5-based Kademlia DHT

[Columbia University - P2PP implementation](https://www.cs.columbia.edu/~salman/peer/setupp2pp.html)

This research prototype implements several DHT algorithms with configurable hash functions and key sizes.

Its configuration options include:

| Parameter      | Value    |
|----------------|----------|
| P2P algorithm  | Kademlia |
| Hash algorithm | MD5      |
| Hash size      | 16 bytes |

It provides executable software for Linux and Windows, GPL-licensed source code and interactive insertion and retrieval commands:

<Cite ref="turn345201456view2"/>

You could use this prototype to store records associating MD5 identifiers with URLs or newer hashes.

This is a genuine MD5-capable DHT implementation, although it is not a complete file-sharing application or an established public network.

# 4. OpenDHT - mapping MD5 identifiers to URLs or newer hashes

[github.com/savoirfairelinux/opendht](https://github.com/savoirfairelinux/opendht)

OpenDHT is a Kademlia-based distributed key-value store used by Jami. It supports multiple values per key and provides both command-line tools and a REST API. \<Cite refs={\["turn644221041search2","turn426981274search1"\]}/\>

For example, define a 160-bit DHT key as:

Then publishers use the interactive `dhtnode` commands to store values:

Consumers look up the key:

The values could alternatively contain:

- SHA-256 hashes
- BLAKE3 hashes
- ED2K links
- BitTorrent magnet links
- IPFS CIDs

The DHT software already exists. The MD5 namespace and the interpretation of returned values would be your application-level convention.

Unlike KadNode, OpenDHT uses a separate overlay network rather than the BitTorrent Mainline DHT.

## Other historical networks worth investigating

| Network | MD5-related functionality |
|----|----|
| **Gnutella2** | Its protocol explicitly defines MD5 URN searches. \<Cite refs={\["turn172778602search0","turn172778602search1"\]}/\> |
| **Shareaza** | Documents `urn:md5:` identifiers. MD5-only retrieval in current clients remains to be verified. <Cite ref="turn348279220search4"/> |
| **Winny** | Japanese P2P software with MD5-based file identifiers, as documented in academic research. <Cite ref="turn669836333search15"/> |
| **eMule / Kad** | Uses a 128-bit keyspace, but normal file-source discovery uses ED2K hashes, not MD5. \<Cite refs={\["turn994332959search0","turn994332959search1"\]}/\> |

There was even a [2010 Shareaza proposal](https://shareaza.sourceforge.net/phpbb/viewtopic.php?f=20&t=574) for using the BitTorrent DHT to map other file identifiers, including MD5, to lists of BitTorrent infohashes.

That proposal is remarkably close to your request. However, I could not find a corresponding implementation. <Cite ref="turn172778602search5"/>

------------------------------------------------------------------------

# 5. Iroh - modern file sharing by tree hash using the BitTorrent DHT

This is probably the most interesting project for your **migration to newer hashes**.

- [iroh-content-discovery](https://github.com/n0-computer/iroh-content-discovery)
- [Iroh global content discovery](https://iroh-computer.vercel.app/blog/iroh-global-content-discovery)
- [iroh-mainline-endpoint-discovery Rust crate](https://docs.rs/crate/iroh-mainline-endpoint-discovery/latest)

Iroh uses BLAKE3 for content addressing. Its experimental global content discovery implementation uses the existing public BitTorrent Mainline DHT to find providers of BLAKE3-addressed files.

<card gap={2}>
  <box border radius="md" padding={3} align="center">
    **BLAKE3 file hash (256 bits)**
  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary" size="lg"/>
  </row>
  <box background="surface-secondary" radius="md" padding={3} align="center">
    `infohash_from_blake3()`

    <caption>Maps the file hash into a 160-bit DHT key</caption>

  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary" size="lg"/>
  </row>
  <box border radius="md" padding={3} align="center">
    **BitTorrent Mainline DHT**
    <caption>Provider discovery</caption>
  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary" size="lg"/>
  </row>
  <grid columns={3} gap={2}>
    {#each ["Provider A","Provider B","Provider C"] as p}
      <grid-item>
        <box border radius="md" align="center" padding={2}>
          <icon name="server" size="xl"/>
          <text size="sm">{p}</text>
        </box>
      </grid-item>
    {/each}
  </grid>
  <row justify="center">
    <icon name="arrow-down" color="secondary" size="lg"/>
  </row>
  <box background="rgba(22,163,74,0.09)" radius="md" padding={3} align="center">
    **BLAKE3-verified file download**
  </box>
  <caption>Providers are resolved through an additional endpoint address index.</caption>
</card>

Their earlier [2024 experiment](https://www.iroh.computer/blog/iroh-content-discovery) explicitly discusses SHA1-hashing a BLAKE3 digest to obtain a 160-bit DHT key. <Cite ref="turn486394630view0"/>

The newer implementation includes a runnable end-to-end demonstration:

The example publishes a file, discovers its provider through the public DHT, downloads it and verifies its BLAKE3 hash. I checked the example's source code as well as the documentation. \<Cite refs={\["turn900339133view0","turn462000811view0"\]}/\>

It even provides a browser extension and local HTTP gateway for content-addressed URLs of this form:

**This is very close to a next-generation hash-based file-sharing system.** The missing component for your use case is MD5-to-BLAKE3 alias resolution.

An earlier, now archived proof of concept is [swarmie](https://github.com/n0-computer/swarmie).

# 6. Preston - downloading files by MD5 from multiple HTTP repositories

- [github.com/bio-guoda/preston](https://github.com/bio-guoda/preston)
- [linker.bio - public content resolver](https://linker.bio/)

Preston is a content-addressed archival tool originally developed for scientific datasets.

It supports content identifiers such as:

It can retrieve files from remote repositories using their MD5 identifiers:

Multiple comma-separated remotes are also supported. The developers have demonstrated automatic searches across approximately 100 Dataverse servers. \<Cite refs={\["turn344588349view2","turn876509989view2"\]}/\>

This is already quite close to your HTTP CAS mirror downloader.

It does not use a DHT, and your particular `/cas/md5/{hash}` URL convention may require an adapter.

------------------------------------------------------------------------

# Software for migrating MD5 hashes to newer hashes

## 7. git-annex - distributed hash migration

- [git-annex](https://git-annex.branchable.com/)
- [Distributed migration documentation](https://git-annex.branchable.com/tips/migrating_data_to_a_new_backend/)

This is the best existing implementation I found of an actual **distributed hash migration mechanism**.

Git-annex supports multiple content-addressing backends:

- MD5
- SHA1
- SHA256
- SHA512
- SHA3
- BLAKE2
- BLAKE3

You can migrate existing content to a different hash algorithm:

Or to BLAKE3, if enabled in your build:

Other repositories can apply the recorded migrations:

What makes this particularly interesting:

- Records old-to-new key migrations.
- Distributes migration information between repositories.
- Retains old keys until they are explicitly cleaned up.
- Uses hard links where possible to avoid duplicating file contents.
- Supports multiple hash algorithms within one repository.

\<Cite refs={\["turn883226935view0","turn876509989view0","turn876509989view1"\]}/\>

The limitation is that this operates on git-annex repositories. It is not a public hash translation service.

## 8. CIRCL hashlookup - existing MD5-to-SHA1/SHA256 database

- [Public service](https://www.circl.lu/services/hashlookup/)
- [hashlookup-server source code](https://github.com/adulau/hashlookup-server)
- [API documentation](https://hashlookup.circl.lu/)

This is an open-source, self-hostable file-hash lookup server with a substantial existing database of known files.

Example:

It also supports bulk lookups, including:

Its databases include NIST NSRL, operating system files, and Linux distribution packages. \<Cite refs={\["turn344588349view3","turn314538697search5"\]}/\>

This could serve as a model for a public hash alias database covering other kinds of files.

It returns metadata rather than the file content itself.

## 9. Hydrus Network - self-hosted hash translation API

- [github.com/hydrusnetwork/hydrus](https://github.com/hydrusnetwork/hydrus)
- [API documentation](https://hydrusnetwork.github.io/hydrus/developer_api.html)

Hydrus has an API endpoint specifically designed for translating between file hashes.

Supported hash types:

- MD5
- SHA1
- SHA256
- SHA512

It supports batch queries using the `hashes` parameter.

Interestingly, Hydrus retains hash mappings even after the corresponding files have been deleted. <Cite ref="turn883226935view4"/>

This makes it a persistent hash translation database as well as a file management system.

## 10. RHash - producing cross-hash mappings in a single pass

[github.com/rhash/RHash](https://github.com/rhash/RHash)

For migrating a large collection of existing files, RHash can calculate multiple file hashes while reading each file once.

It supports modern and traditional file-sharing hashes:

| Hash   | Type                   |
|--------|------------------------|
| MD5    | Flat                   |
| SHA1   | Flat                   |
| SHA256 | Flat                   |
| SHA512 | Flat                   |
| BLAKE3 | Merkle tree            |
| TTH    | Tiger Tree Hash        |
| AICH   | SHA1-based hash tree   |
| ED2K   | MD4-based chunked hash |

Recent versions support BLAKE3. <Cite ref="turn344588349view4"/>

RHash can also generate magnet links. However, its BTIH support should not be confused with the BitTorrent v2 per-file BTRH.

For BTRH generation, [torrentfile](https://github.com/alexpdev/torrentfile) or libtorrent's BitTorrent v2 support are additional options.

## 11. Bao - verified partial downloads using BLAKE3

[github.com/oconnor663/bao](https://github.com/oconnor663/bao)

Bao is particularly suitable for migrating large files from MD5 to a modern tree hash.

Its outboard format allows the hash tree data to be stored separately from the original file:

This allows:

- Verification of individual file ranges.
- Verified streaming.
- Partial downloads.
- Keeping the original file unchanged.
- Verifying data obtained from different sources against the same BLAKE3 root.

<Cite ref="turn983601610view2"/>

A CAS server could continue serving the original file while additionally providing the associated Bao verification data. This would avoid duplicating the file itself.

Iroh uses this general approach for its BLAKE3-based blob transfers.

## 12. Rucio - a modern successor to eMule

[github.com/ogarcia/rucio](https://github.com/ogarcia/rucio)

Another interesting file-sharing application I found.

It implements:

- File identification using BLAKE3.
- Its own Kademlia DHT using libp2p.
- Resumable, chunk-verified transfers.
- CLI and web interface.
- Optional compatibility with the eMule/Kad2 network.

Its native file links have the format:

<Cite ref="turn983601610view3"/>

It does not appear to implement MD5 alias resolution, but it is a useful example of modernizing the eDonkey model with tree hashes.

## 13. Bitzi / Bitcollider - historical universal file hash database

[Bitcollider source code](https://sourceforge.net/projects/bitcollider/)

Bitzi historically maintained a database of file identifiers spanning multiple P2P protocols.

Its Bitcollider client calculated various file hashes, including MD5, SHA1, TTH, ED2K and FastTrack identifiers, and submitted file metadata to the central database. \<Cite refs={\["turn741122268search0","turn741122268search2"\]}/\>

Bitzi shut down in 2013, but the idea and implementation are relevant precedents for a universal file-hash translation service.

------------------------------------------------------------------------

# Summary

| Software | MD5 lookup | DHT | Hash migration / translation | Tree hashes |
|----|----|----|----|----|
| KadNode | Via padded identifier | Mainline | \- | \- |
| OpenFT | Native protocol | No | \- | \- |
| P2PP | MD5-capable keys | Kademlia | Custom records | \- |
| OpenDHT | Custom convention | Kademlia | Custom records | \- |
| Gnutella2 | Protocol support | No | Partial | TTH |
| Preston | Native | No | \- | \- |
| CIRCL hashlookup | Native | No | Native | \- |
| Hydrus | Native | No | Native | \- |
| git-annex | Native | No | Distributed migration | BLAKE3 |
| RHash | Local files | No | Generates mappings | Multiple |
| Bao | \- | No | \- | BLAKE3 |
| Iroh | \- | Mainline | \- | BLAKE3 |
| Rucio | \- | Kademlia | \- | BLAKE3 |

# What I would use for your CAS filesystem

I would investigate these four combinations first:

| Goal | Existing software |
|----|----|
| Discover HTTP CAS mirrors by MD5 through an existing public DHT | **KadNode** |
| Resolve MD5 to newer file hashes | **CIRCL hashlookup-server** |
| Distribute hash migrations between storage nodes | **git-annex** |
| Download large files using modern tree hashes and DHT discovery | **Iroh + Bao** |

The resulting architecture could look like this:

<card gap={2}>
  <box border radius="md" align="center" padding={3}>
    **Legacy MD5 identifier**
  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <grid columns={2} gap={2}>
    <grid-item>
      <box border radius="md" padding={3} align="center">
        **KadNode**
        <caption>Discover HTTP mirrors</caption>
      </box>
    </grid-item>
    <grid-item>
      <box border radius="md" padding={3} align="center">
        **Hash alias database**
        <caption>Resolve MD5 to BLAKE3</caption>
      </box>
    </grid-item>
  </grid>
  <row justify="around">
    <icon name="arrow-down" color="secondary"/>
    <icon name="arrow-down" color="secondary"/>
  </row>
  <grid columns={2} gap={2}>
    <grid-item>
      <box border radius="md" padding={3} align="center">
        <icon name="server" size="xl"/>
        **HTTP CAS servers**
        <caption>Legacy file access</caption>
      </box>
    </grid-item>
    <grid-item>
      <box border radius="md" padding={3} align="center">
        <icon name="network" size="xl"/>
        **Iroh DHT**
        <caption>Verified P2P downloads</caption>
      </box>
    </grid-item>
  </grid>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <box background="surface" border radius="md" align="center" padding={3}>
    **Local CAS storage**
    <caption>Retain both legacy and modern identifiers</caption>
  </box>
</card>

One important distinction for the migration:

- `SHA1(MD5(file))` can create a DHT routing key without accessing the file.
- Obtaining `BLAKE3(file)` from an MD5 identifier requires either the original file or a previously calculated mapping.
- Hashing an MD5 digest again does not eliminate MD5 collisions. A hash translation database should therefore allow multiple candidate modern hashes for an MD5 identifier.

**I did not find a maintained, turnkey application combining all these capabilities.** The individual components, however, are real software with documented implementations. I inspected their documentation and selected source code, but have not installed or independently tested their network interoperability. For a large archive, I would also consider a dedicated DHT overlay rather than publishing millions of non-torrent records into the public BitTorrent DHT.

## Prompt:

1/1/2027, 12:31:07 PM

ok, one problem with DHT is the problem of scale:

lets say i want to share 1E100 files, or an "near-infinite" number of files, then i would soon exhaust either my network resources or the network resources of the DHT network (by flooding the DHT network with all my announce messages every N minutes...)

this brings me back to this idea:

[<https://github.com/bittorrent/bittorrent.org/pull/171#issuecomment-3919331742>](https://github.com/bittorrent/bittorrent.org/pull/171#issuecomment-3919331742)

> The "cas" parameter allows to drastically reduce the announce traffic for seeders,  
> because seeders can announce their CAS URL  
> with the catch-all infohash 0000000000000000000000000000000000000000  
> because that one CAS URL works for all torrents

so the DHT network would only be used to build a "caslist.txt" (similar to a "trackerlist.txt" for bittorrent), where each node in the caslist is just a simple HTTP server accepting requests like `http://{server_ip}:{server_port}/cas/{hashtype}/{hash}`

i am not-yet sure whether my idea is "brilliant and genius" or "totally stupid", because to my knowledge, such a "simple but effective" p2p network of CAS-HTTP servers has not-yet been implemented, but i dont understand why, because in my eyes, this idea is just "simple and beautiful" and i do not (yet) see why it should not work...

## Response:

1/1/2027, 12:31:08 PM

I’ll check the proposal against existing content-routing and HTTP CAS systems, particularly how they handle very large inventories and the cost of finding a file among many servers.

> **Worked**
>
> **Searched the web**
>
> **Searched the web**
>
> Worked for 2m 34s

I think your idea is **genuinely good, particularly for large, relatively stable file archives**. It is not a universally scalable replacement for content-routing DHTs, but it solves a real scaling problem that conventional P2P systems often handle poorly.

The fundamental insight is that you are separating two different problems:

- **Service discovery:** Who operates a CAS server?
- **Content discovery:** Which CAS server has a particular file?

Most file-sharing DHTs combine these problems. Your proposal solves only the first problem through the DHT and delegates the second to HTTP.

That is a legitimate architectural decision, with some surprisingly attractive properties.

# 1. The scaling advantage of your idea

<grid columns={2} gap={3}>
  <grid-item>
    <card gap={2}>
      <title size="md">Traditional DHT</title>
      <box border radius="md" align="center" padding={3}>
        <icon name="server" size="2xl"/>
        Archive server
        <caption>1 billion files</caption>
      </box>
      <svg viewBox="0 0 160 68" width="100%">
        {#each [15,40,65,95,120,145] as x}
          <path d={`M80 0 L${x} 59`} stroke="#dc6666" strokeWidth="1.5" fill="none"/>
          <circle cx={x} cy="59" r="4" fill="#dc6666"/>
        {/each}
        <rect x="14" y="12" width="132" height="19" rx="4" fill="#fde8e8"/>
        <text x="80" y="25" fill="#991b1b" fontSize="10" textAnchor="middle">Per-file announcements</text>
      </svg>
      <box background="surface-secondary" radius="md" align="center" padding={3}>
        **DHT network**
        <caption>1 billion provider records</caption>
      </box>
    </card>
  </grid-item>
  <grid-item>
    <card gap={2}>
      <title size="md">Your CAS network</title>
      <box border radius="md" align="center" padding={3}>
        <icon name="server" size="2xl"/>
        Archive server
        <caption>1 billion files</caption>
      </box>
      <svg viewBox="0 0 160 68" width="100%">
        <path d="M80 0 L80 60" stroke="#16a34a" strokeWidth="2" fill="none"/>
        <circle cx="80" cy="59" r="4" fill="#16a34a"/>
        <rect x="14" y="12" width="132" height="19" rx="4" fill="#dcfce7"/>
        <text x="80" y="25" fill="#166534" fontSize="10" textAnchor="middle">One server announcement</text>
      </svg>
      <box background="surface-secondary" radius="md" align="center" padding={3}>
        **DHT network**
        <caption>1 provider record</caption>
      </box>
    </card>
  </grid-item>
</grid>

Assume a hypothetical archive contains one billion files, with records refreshed every 15 minutes.

<grid columns={2}>
  <grid-item>
    <card gap={1}>
      <caption>Per-file announcements</caption>
      <title size="2xl" color="danger" tabularNums={true}>1,111,111/s</title>
    </card>
  </grid-item>
  <grid-item>
    <card gap={1}>
      <caption>Per-server announcements</caption>
      <title size="2xl" color="success" tabularNums={true}>0.0011/s</title>
    </card>
  </grid-item>
</grid>

That is a **billion-fold reduction** in logical announcement rate, before counting DHT lookups and replication.

Your design makes announcement traffic independent of the number of files being shared. You could add another billion files to your HTTP server without generating a single additional DHT announcement for them.

That is an excellent property for an archival network.

# 2. Where your idea stops scaling

The distinction is that your architecture scales extremely well with the **number of files**, but not necessarily with the **number of servers**.

Consider a network of HTTP CAS servers:

- 100 servers.
- Each server contains one billion files.
- You want to download a particular file.

You send HTTP HEAD requests:

Each server answers `200 OK` or `404 Not Found`.

This is perfectly reasonable with 100 servers. But what happens with one million servers?

{@body const \[serverLog,setServerLog\] = DIL.useState(3)}  
{@body const \[replicaCount,setReplicaCount\] = DIL.useState(1)}  
{@body const servers = 10\*\*serverLog}  
{@body const copies = Math.min(replicaCount,servers)}  
{@body const expected = (servers+1)/(copies+1)}  
<card gap={3}>

  <title>CAS network scaling simulator</title>
  <row>
    <label>Number of CAS servers</label>
    <spacer/>
    **{servers.toLocaleString("en-US")}**
  </row>
  <slider min={1} max={6} step={1} value={serverLog} onChange={setServerLog} marks={[{value:1,label:"10"},{value:3,label:"1K"},{value:6,label:"1M"}]}/>
  <row>
    <label>Servers holding the requested file</label>
    <spacer/>
    **{copies.toLocaleString("en-US")}**
  </row>
  <slider min={1} max={Math.min(servers,1000)} step={1} value={copies} onChange={setReplicaCount}/>
  <divider/>
  <grid columns={2}>
    <grid-item>
      <caption>Expected HTTP probes until first match</caption>
      <title size="2xl" color="warning" tabularNums={true}>{expected.toLocaleString("en-US",{maximumFractionDigits:1})}</title>
    </grid-item>
    <grid-item>
      <caption>Probes if the file is unavailable</caption>
      <title size="2xl" tabularNums={true}>{servers.toLocaleString("en-US")}</title>
    </grid-item>
  </grid>
  <caption>Assumes reachable servers are queried in random order without repetition and there is no cached provider information.</caption>
</card>

If there are $`S`$ servers and $`R`$ of them have the file, the expected number of probes in random order is:

``` math
E=\frac{S+1}{R+1}
```

|   Servers | Copies of requested file | Average probes |
|----------:|-------------------------:|---------------:|
|       100 |                        1 |           50.5 |
|       100 |                       10 |            9.2 |
|     1,000 |                        1 |          500.5 |
|     1,000 |                      100 |            9.9 |
| 1,000,000 |                        1 |      500,000.5 |
| 1,000,000 |                  100,000 |             10 |

Parallel HTTP requests reduce latency, but they do not eliminate network traffic.

In other words, **you have exchanged publication-time costs for lookup-time costs**.

That is a very favorable trade-off when there are relatively few servers, many files, and relatively few requests for each individual file.

# 3. Your idea actually has historical precedents

I found several implementations that are architecturally much closer to your proposal than BitTorrent or conventional DHT networks.

## Internet Cache Protocol (ICP), 1997

[RFC 2186 - Internet Cache Protocol](https://www.rfc-editor.org/rfc/rfc2186)

This is perhaps the most interesting historical precedent.

ICP was designed for networks of cooperating HTTP cache servers.

The workflow is:

1.  Ask neighboring caches whether they have a particular object.
2.  Receive HIT or MISS responses.
3.  Download the object from a responding cache using HTTP.

No per-object announcements are required by the basic lookup mechanism. <Cite ref="turn839943352search5"/>

This was implemented in **Squid**, which allows administrators to configure lists of cooperating HTTP cache servers using the `cache_peer` directive. <Cite ref="turn839943352search7"/>

The main difference is that ICP identifies objects by their original URLs instead of content hashes.

## Nix binary caches

[Nix - Serving a Nix store via HTTP](https://nix.dev/manual/nix/2.35/package-management/binary-cache-substituter)

Nix effectively has an equivalent of your `caslist.txt`:

Clients check these HTTP servers for the required store objects. A server can contain millions of objects without registering each one in a DHT. <Cite ref="turn316045300search2"/>

A particularly relevant extension is:

**[cid-chan/peerix](https://github.com/cid-chan/peerix)**

Peerix implements peer-to-peer Nix binary caches. It dynamically queries other peers to determine whether they have a requested package, then downloads it from an available peer. <Cite ref="turn817405981search0"/>

The original implementation operates on local networks.

Nix store identifiers are not always raw file-content hashes, but the network architecture is very similar to yours.

## Bazel remote cache

[github.com/buchgr/bazel-remote](https://github.com/buchgr/bazel-remote)

This is an actual production-used HTTP CAS server.

Its API is almost identical to your proposal:

The software has been used to serve terabytes of build artifacts per day. <Cite ref="turn361291703search2"/>

It lacks decentralized public server discovery, but the CAS server implementation already exists.

## IPFS Bitswap

[IPFS Bitswap documentation](https://docs.ipfs.tech/concepts/bitswap/)

Interestingly, IPFS already uses a variation of your strategy.

Before looking up content in the DHT, Bitswap can ask its connected peers whether they have the requested content using `WANT_HAVE` messages.

Peers respond with `HAVE` or `DONT_HAVE`.

Only when the connected peers cannot provide the requested root block does the described discovery workflow fall back to the DHT. <Cite ref="turn316045300search0"/>

Your HTTP HEAD requests are essentially the HTTP equivalent of `WANT_HAVE`.

## Tahoe-LAFS

[Tahoe-LAFS architecture](https://tahoe-lafs.org/~warner/pycon-tahoe.html)

Tahoe-LAFS maintains a list of storage servers and derives a server-selection order from the requested object's storage identifier.

It does not need a global DHT record for every stored object. It uses deterministic placement and erasure-coded shares instead. <Cite ref="turn316045300search6"/>

This is another example of successfully separating server discovery from individual file discovery, although Tahoe controls where data is placed rather than accommodating arbitrary inventories.

------------------------------------------------------------------------

# 4. One significant problem with the catch-all infohash

I would reconsider this particular implementation detail from your [draft BEP proposal](https://github.com/bittorrent/bittorrent.org/pull/171):

Using a single DHT key for all CAS servers creates a **hot key**.

Kademlia routes announcements for that key toward a relatively small set of responsible DHT nodes.

Moreover, implementations impose limits on the number of peers stored for each infohash. For example, libtorrent documents a default `dht_max_peers` of 500. <Cite ref="turn548301947search1"/>

Consequently, a single `get_peers` lookup is not a reliable way to enumerate every participating CAS server.

Standard BEP 5 also returns compact IP-address-and-port records, not arbitrary HTTP URLs. Your extension would therefore need to define how those endpoints are interpreted or how full URLs are discovered. <Cite ref="turn361291703search0"/>

## Solution A: Use the DHT only for bootstrapping

This would be my preferred solution for a first implementation.

<box border radius="xl" padding={3} gap={2}>
  <box background="surface-secondary" radius="md" padding={3} align="center">
    **BitTorrent DHT**
    <caption>Discover some participating servers</caption>
  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <grid columns={3} gap={2}>
    {#each ["Server A","Server B","Server C"] as server}
      <grid-item>
        <box border radius="md" padding={2} align="center">
          <icon name="server" size="xl"/>
          **{server}**
          <caption>/caslist.txt</caption>
        </box>
      </grid-item>
    {/each}
  </grid>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <box border radius="md" padding={3} align="center">
    **Merge and deduplicate server lists**
  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <box background="surface" border radius="md" align="center" padding={3}>
    <icon name="file-text" size="xl"/>
    **Local caslist.txt**
  </box>
</box>

Every participating discovery node could publish its known list of CAS servers.

Once a client knows a few peers, it discovers additional peers through those peers. The DHT no longer needs to store the complete server directory.

Essentially, this is a gossip-based membership network.

Importantly, the HTTP CAS servers themselves would not even need to implement DHT or gossip protocols. A separate daemon could do that on their behalf.

## Solution B: Shard the service-discovery namespace

Define 256 different catch-all keys instead of one:

Each server announces itself under a shard derived from its stable server identifier.

That distributes the DHT records across many different responsible nodes while preserving the property that each server only needs one logical announcement per refresh cycle.

Clients can periodically discover servers across the shards.

This is still not guaranteed to provide exhaustive membership, but it avoids concentrating every announcement on the same DHT key.

# 5. Optional Bloom filters could solve much of the remaining scaling problem

Suppose a CAS server publishes a compact representation of its inventory:

Clients download these filters periodically or on demand.

Instead of asking every server whether it has a file, they check their local filters first.

<card gap={2}>
  <box border radius="md" align="center" padding={2}>
    **Requested file hash**
  </box>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <grid columns={4} gap={1}>
    {#each ["A","B","C","D"] as s,i}
      <grid-item>
        <box border radius="md" padding={2} align="center" gap={1}>
          <icon name="server" size="lg"/>
          **{s}**
          {#if i===1}
            <badge color="success">Maybe</badge>
          {:else}
            <badge color="secondary">Absent</badge>
          {/if}
        </box>
      </grid-item>
    {/each}
  </grid>
  <row justify="center">
    <icon name="arrow-down" color="secondary"/>
  </row>
  <box background="#16a34a15" radius="md" align="center" padding={3}>
    **HTTP request to server B only**
  </box>
</card>

For a Bloom filter with a 1% false-positive probability, approximately 9.6 bits per file are needed.

| Files per server | Approximate filter size |
|-----------------:|------------------------:|
|           10,000 |                   12 KB |
|          100,000 |                  120 KB |
|        1 million |                  1.2 MB |
|      100 million |                  120 MB |
|        1 billion |                  1.2 GB |

For a huge archive, even this becomes expensive. But the filters can be divided into hash-prefix partitions and downloaded only when necessary.

A stale filter can also miss newly added files, so it should be treated as an optimization rather than authoritative proof that a file is unavailable.

Interestingly, **this exact optimization was implemented decades ago**.

The 1998 paper [Summary Cache: A Scalable Wide-Area Web Cache Sharing Protocol](https://pages.cs.wisc.edu/~cao/papers/summarycache.html) describes and evaluates an implementation of Bloom-filter inventories exchanged by cooperating HTTP caches.

The researchers reported substantial reductions in inter-cache query traffic. Squid also implemented the concept as [Cache Digests](https://wiki.squid-cache.org/SquidFaq/CacheDigests). \<Cite refs={\["turn570786627search0","turn570786627search1"\]}/\>

You would essentially be adapting Summary Cache to content-addressed storage.

# 6. An even simpler optimization: lazy content discovery

You could combine the benefits of conventional DHTs with your CAS network without announcing the entire inventory.

**Only publish per-file provider information for files that are actually requested.**

For example:

1.  A client wants file X.
2.  No cached provider information exists.
3.  The client searches its CAS server list.
4.  It discovers that server C has file X.
5.  The client caches that result and optionally publishes a short-lived provider hint.
6.  Subsequent clients can discover server C directly.

The amount of content-routing metadata now scales with **actual demand**, rather than the total size of the archive.

For extremely large collections of rarely requested files, this is a particularly attractive property.

An alternative existing approach worth noting is [IPNI](https://github.com/ipni/storetheindex), which was specifically designed for indexing billions of content identifiers. It publishes incremental inventory changes in batches rather than requiring periodic full per-file DHT announcements. It is more complex than your proposal, but it addresses the same underlying scaling problem. \<Cite refs={\["turn839943352search2","turn839943352search3"\]}/\>

# 7. A minimal CAS network could be very simple

I would deliberately avoid requiring Bloom filters, hash trees, distributed indexes or other optimizations in version 1.

Only two interfaces would be essential:

| Endpoint                     | Purpose                         |
|------------------------------|---------------------------------|
| `GET /caslist.txt`           | Discover additional CAS servers |
| `GET /cas/{hashtype}/{hash}` | Retrieve a file                 |

Recommended but optional:

| Endpoint or mechanism         | Purpose                              |
|-------------------------------|--------------------------------------|
| `HEAD /cas/{hashtype}/{hash}` | Check availability                   |
| HTTP Range requests           | Partial and parallel downloads       |
| `/cas/index/`                 | Optional inventory filters           |
| HTTPS                         | Transport privacy and authentication |

The download component could even use existing software such as **aria2**, rather than implementing a new multi-source downloader.

Aria2 already supports multi-source HTTP downloads, segmented transfers, checksums and Metalink chunk verification. <Cite ref="turn806273658search0"/>

A small companion program would only need to:

- Discover and maintain the CAS server list.
- Probe servers with bounded concurrency.
- Cache working sources and temporary failures.
- Pass available URLs to the downloader.

A public network would additionally need to handle malicious or unavailable servers, untrusted peer lists, rate limiting, MD5 collisions and the privacy implications of revealing requested hashes to multiple servers.

None of those problems invalidates the architecture.

# 8. Why hasn't this become the standard file-sharing architecture?

I think the main reason is that you are optimizing for a different workload.

|  | Traditional BitTorrent | Your CAS network |
|----|----|----|
| Typical provider | Individual user | Dedicated archive or mirror |
| Files per provider | Relatively few | Potentially billions |
| Provider count | Potentially enormous | Relatively small |
| Provider lifetime | Often transient | Potentially years |
| Inventory | Frequently changing | Mostly immutable |
| Discovery | Per torrent | Per server |
| Main optimization | Efficiently locate rare providers | Minimize inventory announcement overhead |

Your architecture is especially appropriate for:

- Digital preservation.
- Public-domain media archives.
- Scientific datasets.
- Software package archives.
- Library collections.
- Large deduplicated storage systems.
- Content-addressed backups.

It is less appropriate for millions of casual users, each sharing a small and disjoint collection of files.

# My verdict

I would describe your proposal as a **decentralized federated HTTP CAS network with lazy content discovery**.

The individual architectural ideas are not entirely new. The historical ICP and Summary Cache implementations, Peerix, and parts of IPFS demonstrate this.

But combining them into a generic, hash-algorithm-independent, Internet-wide file-sharing protocol using ordinary HTTP servers is an interesting idea. I have not found a maintained implementation that combines exactly those properties.

Its greatest strength may actually be its simplicity:

- No specialized software required on basic storage servers.
- No per-file registration required.
- No dependence on filenames or directory layouts.
- No mandatory file metadata database.
- No mandatory torrent creation.
- Compatibility with existing HTTP infrastructure.
- Freedom to migrate between hash algorithms.

I would keep the basic [`cas-filesystem-spec`](https://github.com/milahu/cas-filesystem-spec) independent of BitTorrent entirely. BitTorrent DHT discovery, gossip discovery, static server lists, Bloom filters and other optimizations could all be optional layers.

**A billion-file archive should be able to join the network by publishing a single URL.** I think that is a design principle worth pursuing.

------------------------------------------------------------------------

Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)

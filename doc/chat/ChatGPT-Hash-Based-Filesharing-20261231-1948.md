# Hash Based Filesharing!

**User:** Anonymous  
**Created:** 2026/12/31 0:23:32  
**Updated:** 2027/1/1 11:30:52  
**Exported:** 2027/1/1 12:10:44  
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

## Response:

1/1/2027, 11:30:23 AM

------------------------------------------------------------------------

Powered by [ChatGPT Exporter](https://www.chatgptexporter.com)

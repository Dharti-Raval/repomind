# Architecture

```mermaid
flowchart LR
  UI[Same-origin web client] --> API[FastAPI]
  API --> Q[Bounded import queue]
  Q --> GH[Public GitHub API and raw files]
  GH --> S[Redacted snapshot at SHA]
  S --> A[AST and Tree-sitter facts]
  A --> G[Graph and guides]
  A --> P[Package checks]
  A --> C[Source chunks]
  C --> V[Per-job Qdrant or SQLite FTS5]
  V --> R[Vector and lexical ranking]
  R --> L[Local evidence or chat model]
  L --> UI
  G --> UI
  P --> UI
```

## Ownership and lifecycle
One process serves the client and holds five jobs. A single background worker accepts up to three outstanding imports. On admission the oldest completed job is evicted if necessary. A restart discards all jobs. The random job ID grants access to public snapshot data. Questions carry client-supplied history. No conversations are written to a database. Use one Uvicorn worker. Horizontal scaling requires external job state and shared or routed indexes.

## Source integrity
An HTTPS owner/repository pair goes to fixed GitHub hosts with redirects disabled. RepoMind reads the first public Git smart-HTTP ref advertisement to resolve HEAD and its default branch. The single import worker keeps up to five bounded, normalized source snapshots in memory, separate from job indexes. A hit requires a fresh public HEAD and the same case-insensitive repository name, full commit and scope. Metadata can reflect the first fetch of that revision. Each import builds its own search index.

On a miss, one anonymous REST request can enrich the description and stars. A quota or transient metadata error leaves these optional fields unavailable. On HTTP 429, confirmed rate-limited 403 or exhausted remaining quota, the process pauses REST calls according to Retry-After and X-RateLimit-Reset, defaulting to a minute. Ordinary access denials are not treated as quota errors. If the public Git advertisement cannot be read, branch resolution requires REST.

The archive URL includes the commit SHA. RepoMind checks the ZIP comment and root against the requested snapshot, bounds the download to 24 MB in a temporary file and the directory to 7 MB, and reads only selected regular files into memory. Selection cycles across directory groups within priority tiers. Root documentation and manifests, entry candidates and implementation files precede auxiliary material. Scope is applied before selection. GitHub archives may omit files marked export-ignore. The tree and raw-file path is retained for oversized or unavailable archives when REST is available. For a focused import the fallback resolves up to eight exact path components before listing descendants. When a recursive root listing is too large, a bounded walk inspects up to nine directories and marks the tree partial. Raw file requests include the commit SHA. No cloning, filesystem extraction, package installation from imported files or code execution occurs. Binary data, symlinks, selected generated paths, oversized files and likely credentials are filtered. UTF-8 line endings are normalized and common secrets redacted while retaining offsets. Redaction is best effort. GitHub source links open original public files.

## Static evidence
Python AST collects definitions, import candidates, local calls and maintainability hints. Tree-sitter walks JavaScript, TypeScript and TSX declarations and relative imports. Regex matches common HTTP path literals and database keywords. Matching an HTTP path cannot prove a live connection. Dynamic imports, aliases, route prefixes, type resolution, framework dispatch and runtime order can be missed. Other languages have file and text search support. Configuration, main guards and filenames seed entry candidates. Incoming edges prioritize reading order.

## Retrieval and answer boundary
Chunk boundaries include symbol starts and ends, nested declarations and Markdown headings. Long spans break on lines up to 60 lines or roughly 4,200 characters. Metadata includes revision, path, language, kind, symbol, imports and one-based inclusive lines. Small jobs use Qdrant, cosine similarity, IDF and lexical concepts. Above 1,400 chunks or one million source characters the worker builds a job-private, temporary SQLite FTS5 index with postings for names, paths and bodies. It stores line coordinates separately and reconstructs excerpts from the same normalized files. Eviction releases the temporary database after in-flight readers finish. No source file is extracted from the ZIP to disk.

The large index retrieves weighted BM25 matches plus exact name and path candidates. Up to 128 candidates are reranked with local Potion cosine scores when available, token overlap, path and symbol boosts and lower priority for auxiliary files. Semantic similarity alone cannot produce evidence. Windows center on matching lines or the selected finding and retain complete lines up to 950 characters. A longer individual line remains available as evidence but is excluded from generation. The browser polls for metadata with null file bodies and loads source by job and path for inspection and AI validation. Four excerpts at most, two per file. Review requests can target a finding directly. The optional server chat prompt includes up to 950 characters per excerpt and separates untrusted content from the system message. Only application-derived references are navigable. The model has no tools. Output filtering is partial and interpretations can still be wrong or reflect prompt injection. Treat all generated advice as untrusted.

## Hosted generation
The public client renders the retrieval response first. It checks the revision, repository, paths, offsets and text against the snapshot. It sends up to three excerpts of at most 1,000 characters each on complete line boundaries, with integer IDs and the question, to https://text.pollinations.ai/openai. If the primary is unavailable or rate-limited, the same bounded input goes to https://api.apisfreellm.com/v1/chat/completions using free-ai. Each request omits credentials and referrer, and rejects redirects. The browser calls the provider directly so users do not share the server's outbound IP quota. The provider can change its underlying model.

Structured responses must select valid excerpt IDs. The UI constructs navigable references exclusively from verified source slices. Filters reject some likely secrets, injection instructions, ungrounded identifiers and model-generated references. These heuristics do not prove factual accuracy. Up to 24 answers are cached in page memory by revision, question and source ranges. Each provider gets at most one attempt per question and a ten-second timeout. The page independently tracks rate limits and skips cooling providers. A rejected citation, insufficient evidence, explicit refusal or user cancellation stops generation. Both providers share the same validation rules. If neither succeeds, the original evidence remains visible.

## Reliability
Limits include 30,000 tree entries, 6 MB metadata responses, 1,200 selected archive files or 220 raw requests, 80 KB per file, 6 MB per import, 3,500 newlines per file and 2,500 characters per line. Raw reads use five workers and stop starting downloads after 80 seconds. Some downloads may fail independently. Inventory limits include 12,000 symbols, 1,200 route candidates, 4,500 relationships and 500 static findings. These limits do not remove source text from search. Eligible counts describe filtered tree entries before sampling. API writes are globally throttled to 40 per minute with up to three simultaneous answers. Before opening a metered provider to anonymous traffic, add authentication, per-user quotas and spending limits at a gateway. Use process isolation and memory limits for hostile multi-tenant workloads.

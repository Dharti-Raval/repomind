# HTTP API
Use same-origin requests with application/json and a Content-Length up to 8 KiB for POST. Machine-readable schemas are available at /openapi.json. Results have dynamic fields.

| Method and path | Input | Response |
|---|---|---|
| GET /health | none | 200 with status, chat and embeddings server provider flags, and hostedChat and hostedFallback for the browser-accessed providers. This checks process readiness only. |
| POST /api/jobs | {"url":"https://github.com/pallets/itsdangerous"} | 202 with id |
| GET /api/jobs/{id} | job ID | state (running, error, ready), status text, result when ready |
| GET /api/jobs/{id}/file?path=... | URL-encoded exact path | repo, sha, path and normalized text from the named job |
| POST /api/jobs/{id}/ask | {"question":"Explain Signer","history":[]} | answer, mode and refs |
| GET / | none | web client |

Submission may include `scope`, an optional case-sensitive relative file or folder path of up to 240 characters. Absolute paths and traversal are rejected. For large results use `GET /api/jobs/{id}?compact=true` to return a path map with null values, then request individual files. Omitting compact preserves the full response.

Results include scope, indexedBytes (normalized UTF-8), search, partial (unread eligible files or incomplete tree), optional treePartial (only part of the tree inventoried) and staticPartial (some inventory limits reached). Eligibility applies within the inspected scope. The legacy truncated flag describes dropped chunks only. A supplemental flag on a reference identifies likely tests, examples or documentation.

Poll every second until a terminal state. A ready result includes repo, sha, branch, stars, description, treeSize, eligible, source, cached, files (path to normalized text), facts (language, kind, symbols, calls, imports, routes, database), links, packages, audit, issues, focus, intro, languages, directories, docs, onboarding, chunks, truncated, embedding and chat. Source is GitHub archive or GitHub tree. The cached flag indicates revalidated source reuse. Stars can be null and description empty when metadata is unavailable. Guides are Markdown strings. The client handles download and print.

With server chat disabled, the ask endpoint returns retrieval evidence. The web client requests a hosted interpretation separately and never sends the result back to the API. Questions accept 1–500 characters, up to four history strings and an optional zero-based finding index into issues. Only the latest prior question is used for follow-ups. Each ref contains repo, sha, path, start, end, language, kind, name, related, id and text. Offsets are inclusive, starting at one. An empty refs array indicates insufficient evidence.

Errors include 403 cross-site POST, 404 expired job, 409 unavailable index, 413 body limit, 415 media type, 422 validation and 429 saturation. Asynchronous GitHub and processing failures appear as state error. Retry rate-limited imports later. Avoid logging job URLs.

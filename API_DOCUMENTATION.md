# HTTP API
Use same-origin requests with application/json and a Content-Length up to 8 KiB for POST. Machine-readable schemas are available at /openapi.json. Results have dynamic fields.

| Method and path | Input | Response |
|---|---|---|
| GET /health | none | 200 with status, chat and embeddings server provider flags, and hostedChat and hostedFallback for the browser-accessed providers. This checks process readiness only. |
| POST /api/jobs | {"url":"https://github.com/pallets/itsdangerous"} | 202 with id |
| GET /api/jobs/{id} | job ID | state (running, error, ready), status text, result when ready |
| POST /api/jobs/{id}/ask | {"question":"Explain Signer","history":[]} | answer, mode and refs |
| GET / | none | web client |

Poll every second until a terminal state. A ready result includes repo, sha, branch, stars, description, treeSize, eligible, source, cached, files (path to normalized text), facts (language, kind, symbols, calls, imports, routes, database), links, packages, audit, issues, focus, intro, languages, directories, docs, onboarding, chunks, truncated, embedding and chat. Source is GitHub archive or GitHub tree. The cached flag indicates revalidated source reuse. Stars can be null and description empty when metadata is unavailable. Guides are Markdown strings. The client handles download and print.

With server chat disabled, the ask endpoint returns retrieval evidence. The web client requests a hosted interpretation separately and never sends the result back to the API. Questions accept 1–500 characters, up to four history strings and an optional zero-based finding index into issues. Only the latest prior question is used for follow-ups. Each ref contains repo, sha, path, start, end, language, kind, name, related, id and text. Offsets are inclusive, starting at one. An empty refs array indicates insufficient evidence.

Errors include 403 cross-site POST, 404 expired job, 409 unavailable index, 413 body limit, 415 media type, 422 validation and 429 saturation. Asynchronous GitHub and processing failures appear as state error. Retry rate-limited imports later. Avoid logging job URLs.

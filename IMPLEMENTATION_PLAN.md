# Release sequence
| Phases | Prerequisite | Deliverable and exit check |
|---|---|---|
|1–2 Foundation and design|Empty workspace|Initialize main, define session lifetime, API and toolchain|
|3–5 Import and parse|Validated URL|Read public pinned sources and confirm symbols, metadata and import edges|
|6–7 Search and assistant|Parsed revision|Isolate indexes and verify relevant lines, insufficient evidence and model failure paths|
|8–10 Explorer, checks and guides|Source facts|Navigate filtered edges, inspect packages, export source-backed guides|
|11–12 Integration and QA|API and client|Exercise Chrome, HTTP tests and invalid inputs|
|13–14 Review and release|Passing tests|Check limits, disclosure, docs, staged files and CI|
|15 Publication|Authenticated GitHub account|Create only if absent, push main, compare remote SHA and inspect CI|
|16 Hosting|Passing CI and host access|Connect Blueprint, verify HTTPS health and import workflow|
|17 Scale|Pinned imports and search|Verify late symbols, scoped reimport, partial coverage and source navigation beyond 1,400 chunks|

See PROGRESS.md for verification status and outstanding gates.

# Technical decisions
- A single same-origin process keeps setup small, with no cross-origin credential handling. Pure browser controls support responsive source views and native print-to-PDF.
- Process-local Qdrant, temporary SQLite FTS5 postings and bounded dictionaries fit short-lived public exploration. There is no schema migration step. Durable workspaces would require versioned snapshot storage.
- Anonymous Git HEAD discovery and commit-pinned ZIPs separate source availability from REST metadata quotas. Read selected files in memory and keep the raw path for large projects. No user token, account rotation or paid proxy is needed. GitHub outages and transport limits can still affect imports.
- A small optional semantic encoder and a deterministic fallback keep search usable without billing. Local CPU chat trades latency and accuracy for privacy. Remote providers are opt-in.
- Package checks submit only package names, ecosystem and exact versions when enabled. OSV matches are review candidates. Manifest ranges do not establish installed versions.
- Guides cite manifest evidence or quote README text. They deliberately omit unsupported commands. Inspect scripts and dependencies before running anything.
- Render is the selected full-stack preview host. GitHub Pages cannot serve the Python process. Hugging Face Docker Spaces is another possible host but would require an additional publication workflow. No paid resources are provisioned.

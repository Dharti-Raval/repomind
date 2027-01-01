# RepoMind
**Understand any codebase. Explore every connection. Build with confidence.**

[![CI](https://github.com/Dharti-Raval/repomind/actions/workflows/ci.yml/badge.svg)](https://github.com/Dharti-Raval/repomind/actions/workflows/ci.yml)

[Open RepoMind](https://repomind-rvok.onrender.com) · [Health check](https://repomind-rvok.onrender.com/health)

RepoMind turns a public GitHub repository into a searchable, commit-pinned workspace. Start with a module, follow an import, ask about a function and check the answer against its original lines.

![RepoMind landing page](docs/home.png)

## Run locally
Use Python 3.12 and an activated virtual environment.

```sh
git clone https://github.com/Dharti-Raval/repomind.git
cd repomind
python -m pip install -r requirements.txt
python -m mind.model
python -m uvicorn mind.api:app --port 8765 --no-access-log
```

Open [localhost](http://127.0.0.1:8765), paste `https://github.com/pallets/itsdangerous` and choose **Analyze**. Ask “Where does Signer sign a value?” Open a citation, inspect the highlighted lines and compare the GitHub permalink. Use Architecture to follow imports and Documentation to save the technical reference.

**Free hosted AI** · Ask a question in Assistant. Source matches appear first. The browser sends the question and up to three matching public code excerpts to Pollinations Classic for a short explanation. If it is unavailable or rate-limited, the browser automatically sends the same input to [APIsFreeLLM](https://apisfreellm.com/). The answer identifies the responding provider. No model download, API key or payment account is needed. Keep sensitive information out of prompts. Choose **Use evidence only** before asking to skip both providers. Shared IP limits, outages or insufficient support can leave only the retrieved evidence. Always inspect the linked source.

## Large repositories
Analyze the repository first or open **Focus on a folder or file** and enter a case-sensitive path such as `src/requests` or `src/vs/base/common/arrays.ts`. Each analysis resolves the current public default branch. Check the displayed revision when comparing runs.

The header shows how many eligible files were read, the chunk count and the retrieval engine. A partial result offers a focused reimport. Search indexes every imported file even when static symbols or quality findings are capped. Ask about a specific identifier and include the relative path to distinguish duplicate names. Citations open the complete file on demand. A missing match says nothing about files outside this snapshot.

## Workspace

| View | What you can inspect |
|---|---|
| Overview | Description, languages, directories, entry candidates, configuration and libraries |
| Files | Filter by path or symbol, inspect calls and open exact revision links |
| Assistant | Hybrid retrieval, follow-up questions, optional model interpretations and source excerpts |
| Architecture | Filtered import arrows, matching HTTP paths, route candidates and database hints |
| Quality | Static review items, focused evidence, optional registry and OSV checks |
| Documentation | Markdown reference and browser print-to-PDF |
| Onboarding | Suggested reading order, configuration evidence, workflow hints and open questions |

## Scope and trust
- Reads up to 1,200 files and 6 MB from a default-branch archive, with an 80 KB per-file limit. Eligibility excludes unsupported, generated, sensitive and oversized paths. In-memory sessions expire on eviction or restart. Public Git references and commit-pinned archives keep regular imports working when the REST quota is exhausted. RepoMind rechecks the branch head before reusing cached source. Archives over 24 MB or 30,000 entries require the REST tree fallback, which reads up to 220 files and still depends on quota. Very large trees may be sampled. Narrow the scope to inspect a particular package.
- Python and JavaScript/TypeScript receive the deepest analysis. Other recognized languages are searchable as text. Static relationships can be incomplete.
- RepoMind never runs imported code. Source text and model interpretations may contain misleading instructions. Check references and review scripts before executing anything.
- Provider configuration can transmit source and questions externally. Public deployments need access controls before enabling billable services. The hosted preview offers hosted AI and an evidence-only option. Free hosting can take time to wake up.

## Project resources
[Development](DEVELOPMENT.md) · [Testing](TESTING.md) · [Architecture](ARCHITECTURE.md) · [API](API_DOCUMENTATION.md) · [Deployment](DEPLOYMENT.md) · [Decisions](TECHNICAL_DECISIONS.md) · [Release status](PROGRESS.md) · [MIT license](LICENSE)

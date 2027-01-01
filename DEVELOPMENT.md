# Development
Install Python 3.12, Git and, for the JavaScript syntax check, Node.js. From the project root create a virtual environment.

```sh
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on Linux/macOS. You can also use the environment's Python executable directly.

```sh
python -m pip install -r requirements-dev.txt
python -m mind.model
python -m uvicorn mind.api:app --host 127.0.0.1 --port 8765 --no-access-log
```

The second command downloads the pinned [Potion 8M](https://huggingface.co/minishlab/potion-base-8M) encoder, about 31 MB, under .local. Skip it for lexical and concept-vector search. Restart after changing configuration. The web directory needs no build. Use a Python distribution with SQLite FTS5 enabled and writable temporary space for ZIP and search data. Use --reload during development without large model weights.

## Hosted AI in the public client
When server chat is off, the web client calls the anonymous Pollinations Classic text endpoint directly. If the primary is unavailable, the client tries the anonymous APIsFreeLLM free-ai endpoint. Each receives at most one HTTPS POST per uncached supported question. It uses no credentials, payment mechanism, paid fallback or automatic retries. Inference runs on provider infrastructure. Anonymous availability, response time, routing and rate limits can change. Never send private data. Each contacted provider receives the visitor's network address, current question, any selected finding detail and up to three public excerpts. RepoMind receives the original search request and recent history.

Use **Use evidence only** in Assistant to skip the external call for this page session. No browser weights or WebAssembly runtime are required. The app clears the old Qwen cache entry on load where available. A custom server chat configuration supersedes the free client provider.

## Chat options
Copy .env.example to .env if no local file exists. Keep all keys server-side. Environment variables override the file.

For CPU inference the following setup was tested with Windows x64, Python 3.12 and an Intel i3-1215U. Wheel compatibility varies by platform. Use only the pinned model downloader, never a submitted repository's weights.

```sh
python -m pip install --only-binary=:all: --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu llama-cpp-python==0.3.2
python -m mind.local_chat
```

Set LOCAL_CHAT=1 and restart. The script verifies the SHA-256 of [Qwen2.5-Coder 1.5B Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-Coder-1.5B-Instruct-GGUF) before installation. Allow roughly 1.2 GB download space and additional RAM. Inference is serialized. Small models can give misleading answers. The model and encoder have their own licenses.

For OpenAI-compatible providers set LOCAL_CHAT=0 and supply CHAT_URL (complete chat completions endpoint), CHAT_MODEL and optionally CHAT_KEY. EMBED_URL, EMBED_MODEL and EMBED_KEY configure the complete embeddings endpoint independently. Use HTTPS or loopback HTTP. Source excerpts and questions are sent to the chat provider and chunk text to the embedding provider. Embedding batches are limited to 400 chunks per repository before falling back to local mode. Remote services may charge for usage. No provider is required for evidence search.

CHECK_PACKAGES=1 enables external package checks. The default is off. Results cover up to ten exact pins in requirements.txt, PEP 621 dependencies and npm dependencies or devDependencies. Check coverage before relying on results.

## Contributing
Keep ingestion, parsing, retrieval and UI changes separate where possible. Use fixtures for regression tests and real imports for smoke checks. Keep .env, .venv, .local and test output out of version control. Run the checks in TESTING.md before submitting changes.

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

The second command downloads the pinned [Potion 8M](https://huggingface.co/minishlab/potion-base-8M) encoder, about 31 MB, under .local. Skip it for lexical and concept-vector search. Restart after changing configuration. The web directory needs no build. Use --reload during development without large model weights.

## Browser generation
With server chat off, use Assistant → Enable free AI. HTTPS or loopback, WebAssembly SIMD, workers and enough memory are required. The browser downloads a pinned [Qwen2.5-Coder 0.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-Coder-0.5B-Instruct-GGUF) from Hugging Face and verifies its SHA-256 before loading. Browser Cache Storage retains the model where supported. Clear site data to remove it. The host receives the normal download request. Questions still go to RepoMind for retrieval. The model host receives neither questions nor source excerpts.

The single-thread runtime is vendored from @wllama/wllama 2.4.0 (esm/index.js and esm/single-thread/wllama.wasm). See web/vendor/LICENSE.txt. The model is separate from the repository. On update, review the license, verify the model size and digest, check CSP and rerun the browser test. No Node build is needed.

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

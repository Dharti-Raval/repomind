# Verification

Install requirements-dev.txt in an activated environment.

```sh
python -m pip check
ruff check mind tests
ruff format --check mind tests
node --check web/app.js
node --test tests/ai.test.mjs
python -m pytest -q
```

CI runs the commands above plus a Linux service startup check. The tests mock GitHub, model and registry responses to exercise edge cases without credentials. They cover URL and file restrictions, redaction, pinned raw paths, rate limiting, route and import links, large functions, malformed code, quality hints, guide generation, injection handling, unsupported queries, revision isolation, line slices and HTTP validation.

## Live checks
Run the server on port 8765, install Chrome and run `python tests/browser.py`. BASE_URL changes the origin and BROWSER selects a Playwright channel. REQUIRE_CHAT=1 requires an AI interpretation in addition to a citation. Set HOSTED_AI=1 against a server without server chat to test live Pollinations generation, no-match behavior, line highlighting, permalink offsets and absence of model downloads. Set SIMULATE_PRIMARY to 429, 503 or offline with HOSTED_AI=1 to intercept only Pollinations in Playwright and require an actual APIsFreeLLM answer. Leave it unset to exercise normal routing. Both providers can rate-limit this test. The test uses a public GitHub project. Network limits or upstream changes can affect it. Screenshots stay under .local.

Local Windows verification recorded for the release:
- 26 pytest cases passed. Ruff formatting, lint, pip consistency and Node syntax checks passed.
- Public pallets/itsdangerous revision 672971d66a2ef9f85151e53283113f33d642dabd produced 216 chunks and 32 relationships in the initial live run. The signing query ranked signer.py line 222 first.
- Headless Chrome passed in evidence mode and with local Potion and Qwen chat. The strict run required a generated answer, navigated the signing citation, filtered links and quality, downloaded Markdown and checked all views for horizontal overflow at 375 px.
- Live PyPI and OSV checks on a sample Flask pin returned newer-version and advisory candidates. This does not assess the security of the app itself.
- The initial llama-cpp-python 0.3.38 wheel failed CPU initialization on the test machine. Version 0.3.2 worked. Model answers require human verification.

The Render preview returned HTTPS 200 on /health and passed the Chrome workflow in evidence mode. A second hosted import of psf/requests at c184a0aa7339f34552864ca8adcd1b9b5191e9ea used Potion 8M and produced 75 files, 94 links and 726 chunks. HTTPBasicAuth ranked first at src/requests/auth.py line 85. All returned excerpts matched the source slices. An invalid URL returned 422.

Chrome exercised Pollinations Classic and real APIsFreeLLM fallback against local previews, with a simulated primary rate limit. Optional keyed endpoints use controlled test responses. Browser print dialogs, a full PDF save and multi-tenant load have not been verified.

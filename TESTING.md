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

## Import reliability

Run python -m pytest tests/test_public_snapshot.py -q for simulated primary and secondary limits, reset handling, denial handling, cache separation, invalid archives and size limits. Run python tests/live_import.py against BASE_URL to import two projects, check a repeated import and compare a citation with the original raw file. The test expects the repeated job to reach the same service instance.

For a local quota simulation, start a dedicated test process with the following command and set NO_REST=1 for the live import test. This does not consume the REST quota or change production settings.

```sh
python -c "import time, uvicorn; from mind import github; github._rest_after=time.time()+3600; uvicorn.run('mind.api:app',port=8765,access_log=False)"
```

The local simulation imported pallets/itsdangerous, psf/requests and pallets/flask and passed the Chrome hosted-answer workflow. First and repeat imports of itsdangerous took 4.27 and 1.62 seconds in one run. The test matched signer.py lines 222–225 to the original public revision.

## Live checks
Run the server on port 8765, install Chrome and run `python tests/browser.py`. BASE_URL changes the origin and BROWSER selects a Playwright channel. REQUIRE_CHAT=1 requires an AI interpretation in addition to a citation. Set HOSTED_AI=1 against a server without server chat to test live Pollinations generation, no-match behavior, line highlighting, permalink offsets and absence of model downloads. Set SIMULATE_PRIMARY to 429, 503 or offline with HOSTED_AI=1 to intercept only Pollinations in Playwright and require an actual APIsFreeLLM answer. Leave it unset to exercise normal routing. Both providers can rate-limit this test. The test uses a public GitHub project. Network limits or upstream changes can affect it. Screenshots stay under .local.

Local Windows verification recorded for the release:
- 46 pytest cases and 17 JavaScript tests passed. Ruff formatting, lint, pip consistency and Node syntax checks passed.
- Public pallets/itsdangerous revision 672971d66a2ef9f85151e53283113f33d642dabd produced 216 chunks and 32 relationships in the initial live run. The signing query ranked signer.py line 222 first.
- Headless Chrome passed in evidence mode and with local Potion and Qwen chat. The strict run required a generated answer, navigated the signing citation, filtered links and quality, downloaded Markdown and checked all views for horizontal overflow at 375 px.
- Live PyPI and OSV checks on a sample Flask pin returned newer-version and advisory candidates. This does not assess the security of the app itself.
- The initial llama-cpp-python 0.3.38 wheel failed CPU initialization on the test machine. Version 0.3.2 worked. Model answers require human verification.

The earlier 0.5 preview returned HTTPS 200 on /health and passed the Chrome workflow in evidence mode. A second hosted import of psf/requests at c184a0aa7339f34552864ca8adcd1b9b5191e9ea used Potion 8M and produced 75 files, 94 links and 726 chunks. HTTPBasicAuth ranked first at src/requests/auth.py line 85. All returned excerpts matched the source slices. An invalid URL returned 422.

Chrome exercised Pollinations Classic and real APIsFreeLLM fallback against local previews, with a simulated primary rate limit. Optional keyed endpoints use controlled test responses. Browser print dialogs, a full PDF save and multi-tenant load have not been verified.

## Scale verification
Run `python tests/live_scale.py` with BASE_URL set to the target service and Chrome installed. The smoke test depends on the current public Pydantic tree. It verifies an excerpt beyond both former limits against GitHub, checks the highlighted range and mobile views, then reimports just that file. The offline scale suite covers bounded directory traversal, budget fairness, mixed revisions, concurrent readers, hostile inputs, no matches, focused findings, compact polling and exact lines.

Local Chrome indexed 1,198 of 3,331 eligible Pydantic files at 46d5cfee0 in 14,594 chunks. Chunk ID 10,495 matched test_ordered_dict.py lines 13–21. A separate focused import of microsoft/vscode at 2408febaa used GitHub tree fallback and matched arrays.ts lines 73–75. Counts and ordering vary with upstream changes.

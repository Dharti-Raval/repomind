"""Live browser test. Requires a running server and Chromium."""

import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

Path(".local").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER", "chrome"))
    page = browser.new_page(viewport={"width": 1366, "height": 850})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    requests = []
    page.on("request", lambda req: requests.append(req.url))
    primary = "https://text.pollinations.ai/openai"
    secondary = "https://api.apisfreellm.com/v1/chat/completions"
    failure = os.getenv("SIMULATE_PRIMARY")
    if failure:
        assert os.getenv("HOSTED_AI") == "1" and failure in ("429", "503", "offline")

        def intercept(route):
            if failure == "offline":
                route.abort("failed")
            else:
                route.fulfill(
                    status=int(failure),
                    headers={"Access-Control-Allow-Origin": "*", "Retry-After": "60"},
                    body="{}",
                )

        page.route(primary, intercept)
    page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8765"), timeout=120000)
    page.screenshot(path=".local/home.png")
    page.click("#help")
    page.click("#close")
    page.fill("#url", "https://github.com/pallets/itsdangerous")
    page.click("#import button")
    try:
        page.wait_for_selector(
            "#workspace:visible, #status:not(.busy):not(:empty)", timeout=120000
        )
        assert page.is_visible("#workspace"), page.inner_text("#status")
    except Exception:
        print(page.inner_text("#status"), errors)
        raise

    def tab(name):
        page.locator("nav").get_by_text(name, exact=True).click()

    tab("Assistant")
    hosted_ai = os.getenv("HOSTED_AI") == "1"
    if hosted_ai:
        assert page.locator("#ai-toggle").get_attribute("aria-pressed") == "true"
    elif page.locator("#ai-toggle").count():
        page.click("#ai-toggle")
    started = time.monotonic()
    page.fill("#question", "Where does Signer sign a value?")
    page.click("#ask button")
    page.wait_for_selector("#thread .path", timeout=30000)
    print("First evidence", round(time.monotonic() - started, 2), flush=True)
    page.wait_for_selector("#ask button:enabled", timeout=30000)
    print("Answer", round(time.monotonic() - started, 2), flush=True)
    print(page.locator("#thread small").first.inner_text(), flush=True)
    if os.getenv("REQUIRE_CHAT") or hosted_ai:
        assert "AI interpretation" in page.inner_text("#thread")
    if hosted_ai:
        print(page.inner_text("#thread")[:420], flush=True)
        expected = "APIsFreeLLM" if failure or secondary in requests else "Pollinations"
        assert expected in page.locator("#thread small").first.inner_text()
        assert "signature" in page.locator("#thread .answer").first.inner_text().lower()
        excerpt = page.locator("#thread pre").first.text_content()
        link = page.locator("#thread .path").first
        start = int(link.get_attribute("data-line"))
        end = int(link.get_attribute("data-end"))
        page.fill("#question", "quasarzzzznothing")
        page.click("#ask button")
        page.get_by_text("No match", exact=True).wait_for()
        assert not page.locator("#thread .panel").last.locator(".path").count()
    assert "signer.py" in page.inner_text("#thread")
    page.locator("#thread .path").first.click()
    assert "sign" in page.inner_text(".code").lower()
    assert page.locator(".highlight").count()
    if hosted_ai:
        assert page.locator(".highlight").count() == end - start + 1
        assert "\n".join(page.locator(".highlight span").all_text_contents()) == excerpt
        assert (
            page.locator("#source a")
            .get_attribute("href")
            .endswith(f"#L{start}-L{end}")
        )
    tab("Architecture")
    page.fill("#filter", "signer")
    assert page.locator(".map").count()
    tab("Quality")
    page.select_option("#severity", "low")
    tab("Documentation")
    with page.expect_download() as download:
        page.click("#download")
    assert "itsdangerous" in download.value.path().read_text(encoding="utf8")
    tab("Onboarding")
    assert "Read in order" in page.inner_text("#view")
    page.set_viewport_size({"width": 375, "height": 800})
    for name in [
        "Overview",
        "Files",
        "Architecture",
        "Quality",
        "Assistant",
        "Documentation",
        "Onboarding",
    ]:
        tab(name)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name
    page.click(".brand")
    page.screenshot(path=".local/mobile.png", full_page=True)
    assert not any(
        ".gguf" in url or ".wasm" in url or "huggingface.co" in url for url in requests
    )
    if hosted_ai:
        assert [url for url in requests if url in (primary, secondary)] == (
            [primary, secondary] if expected == "APIsFreeLLM" else [primary]
        )
    else:
        assert primary not in requests and secondary not in requests
    assert not errors, errors
    print("Browser checks passed")
    browser.close()

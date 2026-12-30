"""Live browser test. Requires a running server and Chromium."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

Path(".local").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER", "chrome"))
    page = browser.new_page(viewport={"width": 1366, "height": 850})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8765"), timeout=120000)
    page.screenshot(path=".local/home.png")
    page.click("#help")
    page.click("#close")
    page.fill("#url", "https://github.com/pallets/itsdangerous")
    page.click("#import button")
    try:
        page.wait_for_selector("#workspace", timeout=120000)
    except Exception:
        print(page.inner_text("#status"), errors)
        raise

    def tab(name):
        page.locator("nav").get_by_text(name, exact=True).click()

    tab("Assistant")
    browser_ai = os.getenv("BROWSER_AI") == "1"
    if browser_ai:
        page.click("#enable-ai")
        page.get_by_text("Cancel download", exact=True).wait_for(
            state="hidden", timeout=420000
        )
        assert "ready" in page.inner_text("#ai-status"), page.inner_text("#ai-status")
    page.fill("#question", "Where does Signer sign a value?")
    page.click("#ask button")
    page.wait_for_selector("#thread .path", timeout=240000)
    print(page.locator("#thread small").first.inner_text(), flush=True)
    if os.getenv("REQUIRE_CHAT") or browser_ai:
        assert "AI interpretation" in page.inner_text("#thread")
    if browser_ai:
        print(page.inner_text("#thread")[:420], flush=True)
        assert "Qwen on this device" in page.inner_text("#thread")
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
    if browser_ai:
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
    assert not errors, errors
    print("Browser checks passed")
    browser.close()

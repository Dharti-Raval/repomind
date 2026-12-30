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
    page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8765"))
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
    page.fill("#question", "Where does Signer sign a value?")
    page.click("#ask button")
    page.wait_for_selector("#thread .path", timeout=120000)
    print(page.locator("#thread small").first.inner_text(), flush=True)
    if os.getenv("REQUIRE_CHAT"):
        assert "AI interpretation" in page.inner_text("#thread")
    assert "signer.py" in page.inner_text("#thread")
    page.locator("#thread .path").first.click()
    assert "sign" in page.inner_text(".code").lower()
    assert page.locator(".highlight").count()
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

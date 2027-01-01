"""Chrome regression against a public snapshot beyond both legacy limits."""

import os
import time

import httpx
from playwright.sync_api import sync_playwright

repo = "pydantic/pydantic"
path = "pydantic-core/tests/validators/test_ordered_dict.py"
origin = os.getenv("BASE_URL", "http://127.0.0.1:8765")
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=os.getenv("BROWSER", "chrome"))
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto(origin, timeout=120000)
    page.fill("#url", "https://github.com/" + repo)
    started = time.monotonic()
    page.click("#import button")
    page.wait_for_selector(
        "#workspace:visible, #status:not(.busy):not(:empty)", timeout=210000
    )
    assert page.is_visible("#workspace"), page.inner_text("#status")
    print(page.inner_text("#title"), round(time.monotonic() - started, 2), flush=True)
    assert "FTS5" in page.inner_text("#title")
    page.click('[data-tab="2"]')
    page.click("#ai-toggle")
    page.fill("#question", "Where is test_ordered_dict defined in " + path + "?")
    with page.expect_response(lambda r: r.url.endswith("/ask")) as response:
        page.click("#ask button")
    ref = response.value.json()["refs"][0]
    print(ref["id"], ref["path"], ref["start"], ref["end"], flush=True)
    assert ref["id"] >= 1400 and ref["path"] == path and ref["repo"] == repo
    assert ref["supplemental"] and "def test_ordered_dict(" in ref["text"]
    link = page.locator("#thread .path").first
    assert int(link.get_attribute("data-file")) >= 75
    with page.expect_response(lambda r: "/file?path=" in r.url) as source:
        link.click()
    assert source.value.json()["sha"] == ref["sha"]
    page.wait_for_selector(".highlight")
    assert "\n".join(page.locator(".highlight span").all_text_contents()) == ref["text"]
    permalink = f"https://github.com/{repo}/blob/{ref['sha']}/{path}#L{ref['start']}-L{ref['end']}"
    assert page.locator("#source a").get_attribute("href") == permalink
    raw = httpx.get(
        f"https://raw.githubusercontent.com/{repo}/{ref['sha']}/{path}", timeout=40
    ).raise_for_status()
    assert ref["text"] == "\n".join(
        raw.content.decode().split("\n")[ref["start"] - 1 : ref["end"]]
    )
    print(permalink, flush=True)
    page.set_viewport_size({"width": 375, "height": 800})
    for i in range(7):
        page.click(f'[data-tab="{i}"]')
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), i
    page.click("#narrow")
    page.fill("#scope", path)
    page.click("#import button")
    page.wait_for_selector(
        "#workspace:visible, #status:not(.busy):not(:empty)", timeout=150000
    )
    assert page.is_visible("#workspace"), page.inner_text("#status")
    assert "1 of 1 eligible files" in page.inner_text("#title")
    page.click('[data-tab="2"]')
    assert not page.locator("#thread .panel").count()
    assert not errors, errors
    print("Large snapshot, source navigation, mobile views and focused import passed")
    browser.close()

"""Drop real chat responses after the local server commits. Check idempotent recovery."""

import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
if urlparse(base).hostname not in ("127.0.0.1", "localhost", "::1") or not __debug__:
    raise SystemExit("Run only against a local simulation with assertions on.")
Path("checks").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 390, "height": 844})
    attempts = Counter()
    requests = {}
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Permission-denial simulation; no microphone or audio capture.
    page.add_init_script(
        'window.SpeechRecognition=class {start(){this.onerror({error:"not-allowed"})}}'
    )

    def drop(route):
        body = route.request.post_data_json
        text = body["text"].lower()
        attempts[text] += 1
        assert requests.setdefault(text, body) == body
        response = route.fetch()
        if attempts[text] == 1 or (text == "yes" and attempts[text] == 2):
            route.fulfill(response=response, body=b'data: {"delta":"partial"}\n\n')
        else:
            route.fulfill(response=response)

    page.route("**/api/chat", drop)
    page.goto(base)
    expect(page.locator("#send")).to_be_enabled()
    page.locator("#mic").click()
    expect(page.locator("#notice")).to_contain_text("Microphone unavailable")
    page.locator("#input").fill("order a dosa")
    page.locator("#send").click()
    last = page.locator(".answer").last
    expect(last).to_contain_text("Place this order?", timeout=10000)
    expect(page.locator("#count")).to_have_text("1 item")
    page.get_by_text("Yes, place order", exact=True).last.click()
    expect(page.get_by_text("Recover response", exact=True)).to_be_visible(
        timeout=10000
    )
    expect(page.locator("#send")).to_be_enabled()
    page.get_by_text("Recover response", exact=True).click()
    expect(page.locator("#messages")).to_contain_text("placed!")
    expect(page.locator("#empty")).to_be_visible()
    assert sorted(attempts.values()) == [2, 3], attempts
    expect(page.locator("#tracking .line")).to_have_count(1)
    assert not errors, errors
    browser.close()
    print(
        "PASS: dropped edit, dropped approval, manual recovery, one delivery and denied microphone."
    )

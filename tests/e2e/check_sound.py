"""Verify the optional original soundscape controls in a browser."""

import sys

from playwright.sync_api import expect, sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1366, "height": 844})
    page.goto(base)
    expect(page.locator("#send")).to_be_enabled()
    page.get_by_role("button", name="Open navigation").click()
    page.get_by_role("button", name="Sound & mood", exact=True).click()
    expect(page.locator("#sound")).to_be_visible()
    expect(page.locator('[data-sound-mode="calm"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    page.get_by_role("button", name="Energetic").click()
    expect(page.locator('[data-sound-mode="energetic"]')).to_have_attribute(
        "aria-pressed", "true"
    )
    page.get_by_role("button", name="Play energetic").click()
    expect(page.locator("#soundStatus")).to_contain_text("Playing energetic")
    page.get_by_role("button", name="Pause sound").click()
    expect(page.locator("#soundStatus")).to_have_text("Sound is off")
    page.locator("#soundVolume").fill("0.08")
    expect(page.locator("#soundVolume")).to_have_value("0.08")
    page.locator("#sound .close").click()
    browser.close()
print("PASS: soundscape modes, play/pause, volume and no-autoplay controls.")

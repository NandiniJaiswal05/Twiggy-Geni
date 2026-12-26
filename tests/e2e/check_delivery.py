"""Verify delivery details, instructions and the navigation drawer in a browser."""

import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
Path("checks").mkdir(exist_ok=True)

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    for width in (1366, 390):
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.goto(base)
        expect(page.locator("#send")).to_be_enabled()
        expect(page.locator("#menu svg")).to_be_visible()
        page.get_by_role("button", name="Open navigation").click()
        expect(
            page.get_by_role("button", name="Order history", exact=True)
        ).to_be_visible()
        page.get_by_role("button", name="Help & contact", exact=True).click()
        expect(page.locator("#help")).to_be_visible()
        page.locator("#help .close").click()
        page.locator("#input").fill("add D0001")
        page.locator("#send").click()
        expect(page.locator("#send")).to_be_enabled()
        page.locator("#input").fill("yes")
        page.locator("#send").click()
        expect(page.locator("#send")).to_be_enabled()
        page.locator("#input").fill("track")
        page.locator("#send").click()
        expect(page.locator("#send")).to_be_enabled()
        expect(page.locator(".chat-delivery-card").last).to_be_visible()
        expect(page.locator(".chat-delivery-card").last).to_contain_text(
            "Your delivery partner"
        )
        expect(page.locator(".chat-delivery-card .order-number").last).to_be_visible()
        page.get_by_role("button", name="Open navigation").click()
        page.get_by_role("button", name="Deliveries & live map", exact=True).click()
        expect(page.locator("#delivery")).to_be_visible()
        expect(page.locator("#delivery .delivery-map")).to_be_visible()
        expect(page.locator("#deliveryBody")).to_contain_text("Live simulated map")
        expect(page.locator("#deliveryBody")).to_contain_text("delivery partner")
        page.locator("#deliveryBody textarea").fill("Leave at reception")
        page.locator("#deliveryBody input").fill("I am in the lobby")
        page.get_by_role("button", name="Save instructions and send message").click()
        expect(page.locator("#deliveryBody")).to_contain_text("Leave at reception")
        page.screenshot(path=f"checks/sidebar-{width}.png", full_page=True)
        page.close()
    browser.close()
print(
    "PASS: sidebar, help, live tracking, partner details, instructions and message form at desktop/mobile widths."
)

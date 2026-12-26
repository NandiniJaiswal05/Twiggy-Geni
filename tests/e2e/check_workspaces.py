"""Exercise two independent browser contexts on a local test instance."""

import secrets
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8090"
Path("checks").mkdir(exist_ok=True)
errors = []


def signup(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 844})
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(15000)
    page.goto(base, wait_until="domcontentloaded", timeout=30000)
    expect(page.locator("#send")).to_be_enabled()
    page.locator("#account").click()
    page.locator("#switch").click()
    page.locator("[name=email]").fill(secrets.token_hex(8) + "@example.test")
    page.locator("[name=password]").fill(secrets.token_urlsafe(15))
    page.locator("#login").click()
    expect(page.locator("#signin")).to_have_text("Account")
    page.locator("#spaces").click()
    return page


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    a = signup(browser, 1366)
    a.locator("#newSpace input").fill("Lunch group")
    a.locator("#newSpace button").click()
    expect(a.locator("#spaceName")).to_have_text("Lunch group")
    a.locator("#spaces").click()
    a.get_by_text("Create invite code").click()
    code = a.locator("#management input").input_value()
    a.locator("#teams .close").click()
    b = signup(browser, 390)
    b.locator("#joinSpace input").fill(code)
    b.locator("#joinSpace button").click()
    expect(b.locator("#spaceName")).to_have_text("Lunch group")
    a.locator("#browse").click()
    for dish in ["Masala Dosa", "Gulab Jamun"]:
        a.locator("#query").fill(dish)
        a.locator("#sort").select_option("price")
        a.get_by_role("button", name="Select " + dish).first.click()
    a.screenshot(path="checks/menu.png")
    a.locator("#addSelection").click()
    expect(a.locator(".answer").last).to_contain_text("2 separate deliveries")
    expect(a.locator("#send")).to_be_enabled()
    a.get_by_text("Share dish", exact=True).first.click()
    a.get_by_text("Open split bill", exact=True).click()
    expect(a.locator("#workspaceOrder")).to_be_visible()
    expect(a.locator("#workspaceOrderBody")).to_contain_text("Split estimate")
    a.locator("#workspaceOrder .close").click()
    expect(b.locator("#board")).to_contain_text("Dosa")
    expect(b.locator("#empty")).to_be_visible()
    b.get_by_role("button", name="Add to cart", exact=True).first.click()
    expect(b.locator("#count")).to_have_text("1 item")
    expect(a.locator("#count")).to_have_text("2 items")
    a.get_by_text("Yes, place order").last.click()
    expect(a.locator("#tracking .line")).to_have_count(2)
    a.locator("#orders").click()
    a.get_by_text("Cancel order", exact=True).first.click()
    a.get_by_text("Confirm cancellation", exact=True).click()
    expect(a.locator("#tracking .line")).to_have_count(1)
    b.locator("#orders").click()
    expect(b.locator("#history")).to_contain_text("Your orders will appear here")
    b.locator("#past .close").click()
    b.screenshot(path="checks/member.png", full_page=True)
    b.locator("#spaces").click()
    b.get_by_role("button", name="Personal").click()
    expect(b.locator("#spaceName")).to_have_text("Workspaces")
    expect(b.locator("#count")).to_have_text("0 items")
    a.locator("#spaces").click()
    a.get_by_role("button", name="Personal").click()
    expect(a.locator("#spaceName")).to_have_text("Workspaces")
    a.locator("#groupOpen").click()
    a.get_by_role("button", name="Create group link").click()
    link = a.get_by_label("Group link", exact=True).input_value()
    b.goto(link)
    expect(b.locator("#groupBody")).to_contain_text("Only the host checks out")
    b.locator("#group .close").click()
    b.locator("#input").fill("order a dosa")
    b.locator("#send").click()
    expect(b.locator("#count")).to_have_text("1 item")
    b.locator("#groupOpen").click()
    b.get_by_role("button", name="Share my items", exact=False).click()
    expect(b.locator("#groupBody")).to_contain_text("Your contribution: 1")
    b.screenshot(path="checks/group-friend.png")
    a.locator("#groupBody").get_by_text("Refresh").click()
    expect(a.locator("#groupBody")).to_contain_text("Dosa")
    a.screenshot(
        path="checks/group-host.png", mask=[a.get_by_label("Group link", exact=True)]
    )
    a.get_by_text("Add group items and review").click()
    expect(a.locator(".answer").last).to_contain_text("Place this order?")
    expect(a.locator("#count")).to_have_text("1 item")
    expect(b.locator("#count")).to_have_text("1 item")
    assert not errors, errors
    browser.close()
    print(
        "PASS: invite, batch menu, shared pick, private cart/history, split and cancel one, switch scopes."
    )

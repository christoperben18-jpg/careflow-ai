"""Synthetic benefits upload, human review and illustrative estimate."""

import os
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
with sync_playwright() as runtime:
    browser = runtime.chromium.launch(channel="msedge" if os.name == "nt" else None)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(20000)
    page.goto("http://127.0.0.1:3000")
    page.get_by_label("Email address").fill("admin@north.test")
    page.get_by_label("Password").fill(os.environ["DEMO_PASSWORD"])
    page.get_by_role("button", name="Sign in").click()
    page.locator("nav").get_by_role("link", name="Financial Intelligence").click()
    expect(page.get_by_role("heading", name="Financial Intelligence")).to_be_visible()
    page.locator("main select").first.select_option(label="Alex Morgan · N-DEMO-001")
    page.locator("input[type=file]").set_input_files(
        root / "fixtures/synthetic/insurance_benefits.pdf"
    )
    expect(page.get_by_text("Uploaded. Wait", exact=False)).to_be_visible()
    for _ in range(20):
        page.get_by_role("button", name="Load benefits").click()
        if page.get_by_role(
            "heading", name="Extracted insurance information", exact=False
        ).count():
            break
        page.wait_for_timeout(500)
    expect(
        page.get_by_role("heading", name="Extracted insurance information", exact=False)
    ).to_be_visible()
    expect(page.get_by_text("Allowed treatment cost: $8000")).to_be_visible()
    expect(page.get_by_text("Estimated patient responsibility")).to_have_count(0)
    page.get_by_role("button", name="Confirm reviewed values").click()
    expect(
        page.get_by_text("Estimated patient responsibility", exact=False)
    ).to_contain_text("$2,000.00")
    expect(
        page.get_by_text("Estimated insurer responsibility", exact=False)
    ).to_contain_text("$6,000.00")
    page.screenshot(path=root / "docs/screenshots/financial.png", full_page=True)
    browser.close()
print("Benefits source, review, $2,000 patient and $6,000 insurer estimates passed")

"""Capture a synthetic interview walkthrough on the isolated demo server."""

import os
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
screens = root / "docs/screenshots/interview"
screens.mkdir(parents=True, exist_ok=True)

with sync_playwright() as runtime:
    browser = runtime.chromium.launch(channel="msedge" if os.name == "nt" else None)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(20000)
    page.goto("http://127.0.0.1:3000")

    def capture(name):
        page.screenshot(path=screens / f"{name}.png", full_page=True)

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def nav(name):
        page.locator("nav").get_by_role("link", name=name, exact=True).click()
        expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()

    capture("01-login")
    page.get_by_label("Email address").fill("admin@north.test")
    page.get_by_label("Password").fill(os.environ["DEMO_PASSWORD"])
    click("Sign in")
    expect(page.get_by_text("Document mix")).to_be_visible()
    capture("02-dashboard")
    nav("Patients")
    capture("03-directory")
    page.get_by_role("searchbox").fill("Alex Morgan")
    page.get_by_role("link", name="Alex Morgan").first.click()
    expect(page.get_by_text("Approved record")).to_be_visible()
    capture("04-patient")
    page.locator("input[type=file]").set_input_files(
        {
            "name": "interview-lab-2025-01-15.txt",
            "mimeType": "text/plain",
            "buffer": (root / "fixtures/synthetic/golden.txt").read_bytes(),
        }
    )
    page.get_by_role("checkbox").check()
    capture("05-upload")
    click("Upload")
    field = page.get_by_label("Hemoglobin g/dL")
    expect(field).to_have_value("12.3")
    capture("06-extraction")
    field.fill("12.8")
    capture("07-correction")
    click("Approve record")
    expect(field).to_have_value("12.8")
    capture("08-approved")
    page.get_by_role("link", name="Alex Morgan", exact=True).first.click()
    page.get_by_role("link", name="Ask assistant").click()
    page.wait_for_function("""() => {
      const m=document.body.innerText.match(/([0-9]+) of ([0-9]+) approved documents indexed/);
      return m && m[1]===m[2] && Number(m[1])>0
    }""")
    page.get_by_role("button", name="New conversation").first.click()
    page.locator(".suggestion").first.click()
    answer = page.locator(".answer").last
    expect(answer).to_contain_text("12.8 g/dL")
    capture("09-answer")
    page.locator(".citation", has_text="interview-lab-2025-01-15.txt").first.click()
    expect(page.locator("mark")).to_have_text("Hemoglobin: 12.8 g/dL")
    capture("10-citation")
    click("Close")
    page.get_by_label("Question", exact=True).fill("What is the patient's blood type?")
    click("Ask")
    expect(answer).to_contain_text("Insufficient evidence")
    capture("11-abstention")
    nav("Clinical Summaries")
    page.get_by_label("Patient context").select_option(label="Alex Morgan · N-DEMO-001")
    click("Generate draft")
    expect(page.locator(".sourceLink").first).to_be_visible()
    capture("12-summary")
    nav("FHIR Interoperability")
    page.get_by_label("Patient context").select_option(label="Alex Morgan · N-DEMO-001")
    expect(page.get_by_text("Subset validated", exact=False)).to_be_visible()
    capture("13-fhir")
    nav("AI Evaluations")
    click("Run evaluation")
    expect(page.get_by_text("Case results", exact=True)).to_be_visible()
    capture("14-evaluations")
    nav("AI Operations")
    capture("15-operations")
    nav("Audit logs")
    capture("16-audit")
    click("Sign out")
    browser.close()
print("Captured 16 interview screens and verified the cited correction workflow")

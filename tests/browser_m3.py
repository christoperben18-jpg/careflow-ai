import json
import os
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
with sync_playwright() as runtime:
    browser = runtime.chromium.launch(channel="msedge" if os.name == "nt" else None)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(20000)
    page.on("pageerror", lambda err: print("Browser error", err))
    page.on(
        "response",
        lambda res: (
            print(res.status, res.url.split("?")[0])
            if res.status >= 400 and res.status != 401
            else None
        ),
    )

    def click(label):
        page.get_by_role("button", name=label, exact=True).click()

    def nav(label):
        page.locator("nav").get_by_role("link", name=label, exact=True).click()
        expect(page.get_by_role("heading", name=label, exact=True)).to_be_visible()

    def alex():
        page.get_by_label("Patient context").select_option(
            label="Alex Morgan · N-DEMO-001"
        )

    def capture(name):
        page.screenshot(
            path=root / "docs" / "screenshots" / (name + ".png"), full_page=True
        )

    def download(label):
        with page.expect_download() as item:
            click(label)
        return json.loads(item.value.path().read_text(encoding="utf8"))

    page.goto("http://localhost:3000")
    page.get_by_label("Email address").fill("admin@north.test")
    page.get_by_label("Password").fill(os.environ["DEMO_PASSWORD"])
    click("Sign in")
    nav("FHIR Interoperability")
    alex()
    expect(page.get_by_text("Subset validated", exact=False)).to_be_visible()
    bundle = download("Download FHIR JSON")
    assert bundle["resourceType"] == "Bundle" and len(bundle["entry"]) > 7
    capture("fhir")
    fixture = json.loads((root / "fixtures/synthetic/import.json").read_text())
    key = uuid4().hex
    fixture = json.loads(
        json.dumps(fixture)
        .replace("import-demo", key)
        .replace("M3-DEMO-001", key.upper())
    )
    page.locator("input[type=file]").set_input_files(
        {
            "name": "demo.json",
            "mimeType": "application/json",
            "buffer": json.dumps(fixture).encode(),
        }
    )
    page.get_by_role("checkbox").check()
    click("Validate & preview")
    click("Confirm import")
    page.get_by_role("link", name="Inspect imported patient").click()
    expect(page.get_by_role("heading", name="Sky River")).to_be_visible()
    expect(page.get_by_role("link", name="Imported FHIR")).to_be_visible()
    print(
        "FHIR validation, export download, preview, confirmation, patient and audit passed"
    )
    nav("Clinical Summaries")
    alex()
    click("Generate draft")
    page.locator(".sourceLink").first.click()
    expect(page.locator("mark")).to_be_visible()
    capture("summary")
    page.get_by_role("checkbox", name="Medication:", exact=False).first.uncheck()
    click("Save edits")
    click("Approve summary")
    expect(page.get_by_role("heading", name="record · approved")).to_be_visible()
    data = download("Download history")
    assert [v["action"] for v in data["versions"]] == ["approved", "edited", "draft"]
    print("Summary generation, source, versioned edit and approval passed")
    nav("AI Evaluations")
    page.get_by_label("Top k").fill("1")
    click("Run evaluation")
    expect(page.get_by_text("Case results", exact=True)).to_be_visible()
    page.get_by_label("Failed cases only").check()
    page.locator("section details summary", has_text="Fail").first.click()
    constrained = download("Export results")
    assert constrained["results"]["failed_cases"]
    page.get_by_label("Top k").fill("6")
    click("Run evaluation")
    expect(page.get_by_role("heading", name="50 passed · 0 failed")).to_be_visible(
        timeout=20000
    )
    page.get_by_label("Compare with").select_option(value=constrained["id"])
    page.get_by_label("Failed cases only").check()
    capture("evaluations")
    full = download("Export results")
    assert len(full["results"]["details"]) == 50
    print(
        "Evaluation",
        full["id"],
        "correct",
        full["results"]["correct"],
        "k1",
        constrained["results"]["correct"],
    )
    nav("Assistant")
    alex()
    page.locator(".suggestion").first.click()
    page.locator(".citation").first.click()
    expect(page.locator("mark")).to_be_visible()
    click("Close")
    page.locator("summary", has_text="Execution details").last.click()
    request = page.get_by_text("Request ", exact=False).last.inner_text().split()[1][:8]
    nav("AI Operations")
    page.locator("select[name=operation]").select_option("assistant")
    click("Apply filters")
    expect(page.get_by_text(request, exact=True)).to_be_visible()
    capture("operations")
    print("Assistant citation and matching operations request passed")
    click("Sign out")
    browser.close()

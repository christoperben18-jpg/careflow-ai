import os
from pathlib import Path

from dotenv import load_dotenv
from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
screens = root / "docs/screenshots"
screens.mkdir(exist_ok=True)

with sync_playwright() as runtime:
    browser = runtime.chromium.launch(channel="msedge" if os.name == "nt" else None)
    page = browser.new_page(viewport={"width": 1440, "height": 1000})
    page.set_default_timeout(20000)
    page.on("pageerror", lambda err: print("Page error", err))
    page.goto("http://localhost:3000")

    def click(name):
        page.get_by_role("button", name=name, exact=True).click()

    def nav(name):
        page.locator("nav").get_by_role("link", name=name, exact=True).click()
        expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()

    def capture(name):
        page.screenshot(path=screens / (name + ".png"), full_page=True)

    for role, name in [("admin", "North"), ("viewer", "South")]:
        page.get_by_label("Email address").fill(f"{role}@{name.lower()}.test")
        page.get_by_label("Password").fill(os.environ["DEMO_PASSWORD"])
        click("Sign in")
        expect(page.get_by_text("Document mix")).to_be_visible()
        page.reload()
        expect(page.get_by_text("Document mix")).to_be_visible()
        if role == "admin":
            capture("overview")
            for tab in [
                "Documents",
                "Review queue",
                "Organization settings",
                "Profile",
            ]:
                nav(tab)
                expect(page.locator("fieldset section").first).to_be_visible()
            nav("Patients")
            page.get_by_role("searchbox").fill("Alex Morgan")
            page.get_by_role("link", name="Alex Morgan").first.click()
            expect(page.get_by_text("Approved record")).to_be_visible()
            capture("patient")
            # A unique trailing whitespace sequence keeps repeat smoke runs distinct.
            data = (root / "fixtures/synthetic/golden.txt").read_bytes()
            data += bytes(9 + (b % 2) * 23 for b in os.urandom(64))
            page.locator("input[type=file]").set_input_files(
                {"name": "golden.txt", "mimeType": "text/plain", "buffer": data}
            )
            page.get_by_role("checkbox").check()
            click("Upload")
            field = page.get_by_label("Hemoglobin g/dL")
            expect(field).to_have_value("12.3")
            page.get_by_role("status").first.wait_for(state="hidden")
            capture("review")
            field.fill("12.8")
            click("Approve record")
            expect(page.get_by_text("Approved fields")).to_be_visible()
            expect(field).to_have_value("12.8")
            document_id = page.url.split("/")[-1]
            page.get_by_role("link", name="Alex Morgan", exact=True).first.click()
            page.get_by_role("link", name="Ask assistant").click()
            expect(page.get_by_text("Alex Morgan", exact=True).first).to_be_visible()
            page.wait_for_function("""() => {
              const m=document.body.innerText.match(/([0-9]+) of ([0-9]+) approved documents indexed/);
              return m && m[1]===m[2] && Number(m[1])>0
            }""")
            page.get_by_role("button", name="New conversation").first.click()
            page.locator(".suggestion").first.click()
            answer = page.locator(".answer").last
            expect(answer).to_contain_text("12.8 g/dL")
            expect(answer).to_contain_text("13.1 g/dL")
            page.get_by_role("status").first.wait_for(state="hidden")
            capture("assistant")
            page.locator(".citation", has_text="golden.txt").first.click()
            expect(page.locator("mark")).to_have_text("Hemoglobin: 12.8 g/dL")
            expect(
                page.get_by_role("link", name="Inspect full document")
            ).to_have_attribute("href", f"#document/{document_id}")
            capture("evidence")
            click("Close")
            page.get_by_label("Question", exact=True).fill(
                "What is the patient's blood type?"
            )
            click("Ask")
            expect(answer).to_contain_text("Insufficient evidence")
            page.reload()
            page.locator(".thread").first.click()
            expect(page.locator(".answer")).to_have_count(2)
            expect(answer).to_contain_text("Insufficient evidence")
            capture("abstention")
            click("Recent AI operations")
            expect(page.get_by_role("columnheader", name="Latency")).to_be_visible()
            print(
                "Assistant indexing, evidence, abstention, history and operations passed"
            )
            nav("Audit logs")
            expect(
                page.get_by_role("link", name="Approved", exact=True).first
            ).to_be_visible()
            page.get_by_role("status").first.wait_for(state="hidden")
            capture("audit")
            print(
                "Golden upload, draft correction, approval, audit and navigation passed"
            )
        else:
            expect(page.get_by_role("link", name="Audit logs")).to_have_count(0)
            nav("Patients")
            expect(page.get_by_text("New patient")).to_have_count(0)
        click("Sign out")
        expect(page.get_by_role("button", name="Sign in")).to_be_visible()
        print(name, "login, refresh and logout passed")
    browser.close()

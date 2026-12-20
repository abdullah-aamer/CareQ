"""Optional, isolated end-to-end test with Playwright. Pass --capture to refresh SRS screenshots."""

from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from waitress import create_server

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import create_app

FIXTURES = {"receptionist": "Desk-Example-1", "doctor": "Doctor-Example-1"}
images = ROOT / "docs" / "screenshots"


def check(browser, url):
    errors = []

    def session(width=1360, height=950):
        page = browser.new_page(
            viewport=dict(width=width, height=height), reduced_motion="reduce"
        )
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(7000)
        page.goto(url)
        expect(page.get_by_text("Clinic open", exact=True)).to_be_visible()
        return page

    def snap(p, name):
        assert p.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        ), name
        if "--capture" in sys.argv:
            images.mkdir(parents=True, exist_ok=True)
            p.evaluate("document.fonts.ready")
            p.mouse.move(0, 0)
            p.screenshot(
                path=images / (name + ".png"), full_page=True, animations="disabled"
            )

    def hit(p, text):
        p.get_by_role("button", name=text, exact=True).click()

    def confirm(p, text):
        p.get_by_role("dialog").get_by_role("button", name=text, exact=True).click()

    def portal(p, role):
        p.locator(".card." + ("doctor-role" if role == "doctor" else role)).click()
        p.get_by_label("Password", exact=True).fill(FIXTURES[role])
        hit(p, "Log in as " + role)

    p = session()
    hit(p, "Book appointment")
    hit(p, "New patient? Create an account")
    p.get_by_label("Full name").fill("Ayesha Noor")
    p.get_by_label("Mobile number").fill("03000000001")
    p.get_by_label("Password", exact=True).fill("Patient-Example-1")
    hit(p, "Create account")
    expect(p.get_by_text("Confirm booking")).to_be_visible()
    snap(p, "booking")
    confirm(p, "Confirm booking")
    expect(p.get_by_text("Booking confirmed")).to_be_visible()
    ref = p.locator("dialog .feature b").inner_text()
    confirm(p, "Done")
    hit(p, "Reschedule")
    p.get_by_label("Arrival window", exact=False).select_option(index=1)
    confirm(p, "Save changes")
    confirm(p, "Done")
    print("PASS  Patient registration, booking and reschedule", flush=True)

    r = session()
    portal(r, "receptionist")
    expect(r.get_by_text(ref, exact=True)).to_be_visible()
    for name, phone in [("Zain Shah", "03000000002"), ("Ali Mir", "03000000003")]:
        hit(r, "Add walk-in")
        r.get_by_label("Patient name").fill(name)
        r.get_by_label("Mobile number").fill(phone)
        confirm(r, "Confirm walk-in")
        confirm(r, "Done")
    snap(r, "reception")
    hit(r, "Check in")
    confirm(r, "Confirm arrival")
    expect(r.locator("dialog .feature b")).to_have_text("A-003")
    confirm(r, "Done")
    print("PASS  Receptionist session, two walk-ins and booked check-in", flush=True)

    d = session()
    portal(d, "doctor")
    hit(d, "Call next")
    expect(d.locator(".metrics").get_by_text("A-001")).to_be_visible()
    expect(d.locator("#toast")).to_be_hidden()
    snap(d, "doctor")
    p.bring_to_front()
    expect(p.get_by_text("A-003", exact=True)).to_be_visible(timeout=10000)
    expect(p.get_by_text("20 min", exact=True)).to_be_visible()
    snap(p, "patient")
    guest = session()
    snap(guest, "home")
    hit(guest, "Track token")
    guest.get_by_label("Today’s token", exact=False).fill("A-003")
    confirm(guest, "Check status")
    expect(guest.get_by_text("20 min", exact=True)).to_be_visible()
    assert "Ayesha" not in guest.locator("body").inner_text()
    snap(guest, "tracking")
    d.bring_to_front()
    hit(d, "Complete visit")
    confirm(d, "Complete visit")
    hit(d, "Call next")
    guest.bring_to_front()
    expect(guest.get_by_text("10 min", exact=True)).to_be_visible(timeout=10000)
    print(
        "PASS  Doctor calls, automatic queue refresh, anonymous tracking and wait change",
        flush=True,
    )
    hit(guest, "Live queue")
    snap(guest, "queue")
    hit(guest, "Clinic info")
    expect(
        guest.get_by_text("Westridge Medical Healthcare", exact=True)
    ).to_be_visible()
    snap(guest, "clinic")
    # Verify queue controls and session termination at the UI boundary.
    d.bring_to_front()
    hit(d, "Pause service")
    expect(d.get_by_role("button", name="Complete visit")).to_be_disabled()
    hit(d, "Resume service")
    expect(d.get_by_role("button", name="Complete visit")).to_be_enabled()
    d.locator("#delay").select_option("15")
    hit(d, "Apply")
    expect(
        d.get_by_text("Includes a reported", exact=False).or_(
            d.get_by_text("plus a reported delay", exact=False)
        )
    ).to_be_visible()
    d.locator(".record").filter(has_text="A-003").get_by_role(
        "button", name="Skip"
    ).click()
    confirm(d, "Skip token")
    hit(d, "Rejoin")
    confirm(d, "Rejoin queue")
    expect(d.get_by_role("button", name="Rejoin", exact=True)).to_have_count(0)
    hit(d, "Doctor")
    hit(d, "Log out")
    expect(d.get_by_role("button", name="Log in", exact=True)).to_be_visible()
    print("PASS  Pause, resume, delay, skip, rejoin and logout")
    for width in (360, 390, 768, 1024):
        m = session(width, 850)
        snap(m, "layout-" + str(width))
        portal(m, "doctor")
        expect(m.get_by_role("heading", name="Doctor dashboard")).to_be_visible()
        assert m.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        ), width
        m.close()
    print("PASS  Directory and layout checks at 360, 390, 768, 1024 and 1360 pixels")
    assert not errors, errors
    print("PASS  No uncaught browser errors")


if __name__ == "__main__":
    with TemporaryDirectory() as data, sync_playwright() as pw:
        app = create_app(data, demo=True, staff=FIXTURES)
        server = create_server(app, host="127.0.0.1", port=0)
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM"))
        try:
            check(browser, f"http://127.0.0.1:{server.effective_port}/")
        finally:
            browser.close()
            server.close()

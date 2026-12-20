"""Functional and integration checks. All records and staff accounts are temporary."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from tempfile import TemporaryDirectory
import unittest

from app import create_app, connect, PKT

PW = "FictionalOnly99"
STAFF = dict(doctor="doctor-test-pass", receptionist="desk-test-pass")
PAT = dict(name="Test Patient", login="03000000001", password=PW)


class User:
    def __init__(self, app):
        self.c = app.test_client()
        self.state()

    def state(self):
        res = self.c.get("/api/state")
        assert res.status_code == 200, res.data
        self.csrf = res.json["csrf"]
        return res.json

    def do(self, action, expected=200, **body):
        res = self.c.post(
            "/api/" + action, json=body, headers={"X-CSRF-Token": self.csrf}
        )
        assert res.status_code == expected, (action, res.status_code, res.data)
        self.csrf = res.json.get("csrf", self.csrf)
        return res.json


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.clock = datetime(2026, 12, 19, 10, 15, tzinfo=PKT)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        type(self).clock = datetime(2026, 12, 19, 10, 15, tzinfo=PKT)
        self.app = create_app(self.temp.name, clock=lambda: self.clock, staff=STAFF)
        self.app.testing = True
        db = connect(self.app.config["DATABASE"])
        for table in ["events", "visits", "service"]:
            db.execute("DELETE FROM " + table)
        db.execute("DELETE FROM accounts WHERE role='patient'")
        db.close()
        self.patient = User(self.app)
        self.patient.do("signup", **PAT)
        self.day = self.clock.date().isoformat()
        self.booking = dict(day=self.day, slot=630)
        self.desk = self.staff("receptionist")
        self.doc = self.staff("doctor")

    def staff(self, role):
        u = User(self.app)
        u.do("login", role=role, password=STAFF[role])
        return u

    def book(self):
        return self.patient.do("book", **self.booking)["changed"]

    def walk(self, i):
        return self.desk.do("walk", name=f"Guest {i}", mobile=f"031000000{i:02}")[
            "changed"
        ]

    def test_01_account(self):
        """Register a patient, log out, reject bad credentials and log back in."""
        self.assertEqual(self.patient.state()["user"]["role"], "patient")
        self.assertIsNone(self.patient.do("logout")["user"])
        self.patient.do(
            "login", 401, role="patient", login=PAT["login"], password="wrong-pass"
        )
        self.assertEqual(
            self.patient.do("login", role="patient", **PAT)["user"]["name"], PAT["name"]
        )

    def test_02_book(self):
        """A reservation returns a private reference without a token."""
        ref = self.book()
        self.assertRegex(ref, r"^CQ-[A-F0-9]{12}$")
        r = self.patient.state()["visits"][0]
        self.assertIsNone(r["token"])
        self.assertEqual(r["status"], "Booked")

    def test_03_duplicate(self):
        """Normalize Pakistani mobile formats and reject a second active visit."""
        self.book()
        self.desk.do(
            "book", 409, day=self.day, slot=660, name="Same", mobile="+92 300 0000001"
        )
        self.assertEqual(len(self.desk.state()["visits"]), 1)

    def test_04_reschedule(self):
        """Move a booking, keeping the reference; cancellation frees the date."""
        ref = self.book()
        v = self.patient.do("move", ref=ref, day=self.day, slot=720)["visits"][0]
        self.assertEqual((v["ref"], v["slot"]), (ref, 720))
        self.patient.do("cancel", ref=ref)
        self.desk.do("checkin", 409, ref=ref)
        self.assertNotEqual(self.book(), ref)

    def test_05_checkin(self):
        """Only reception can issue a single token on the booked day."""
        ref = self.book()
        self.patient.do("checkin", 403, ref=ref)
        self.doc.do("checkin", 403, ref=ref)
        self.assertEqual(self.desk.do("checkin", ref=ref)["queue"]["line"], ["A-001"])
        self.desk.do("checkin", 409, ref=ref)
        self.patient.do("cancel", 409, ref=ref)

    def test_06_walk_order(self):
        """An earlier walk-in precedes a later arrival regardless of booking time."""
        ref = self.book()
        walk = self.walk(2)
        self.desk.do("checkin", ref=ref)
        self.doc.do("call", 409, ref=ref)
        q = self.doc.do("call", ref=walk)["queue"]
        self.assertEqual((q["current"], q["line"]), ("A-001", ["A-002"]))
        self.doc.do("call", 409, ref=ref)

    def test_07_wait(self):
        """Public view hides identity and estimates change after completion."""
        first = self.walk(1)
        self.walk(2)
        guest = User(self.app)
        self.assertEqual(guest.state()["visits"], [])
        v = guest.do("track", code="a002")["tracked"]
        self.assertTrue({"name", "ref", "mobile"}.isdisjoint(v))
        self.assertEqual(v["wait"], 10)
        self.doc.do("call", ref=first)
        self.doc.do("complete", ref=first)
        self.assertEqual(guest.do("track", code="A-002")["tracked"]["ahead"], 0)

    def test_08_pause(self):
        """Pause hides estimates, blocks calls and supports delay after resume."""
        ref = self.walk(1)
        self.doc.do("pause")
        self.doc.do("call", 409, ref=ref)
        self.assertIsNone(self.patient.do("track", code=ref)["tracked"]["wait"])
        self.doc.do("delay", minutes=15)
        self.doc.do("resume")
        self.assertEqual(self.patient.do("track", code=ref)["tracked"]["wait"], 15)

    def test_09_skip(self):
        """Restore a missed patient at the tail with the original token."""
        a = self.walk(1)
        self.walk(2)
        self.doc.do("call", ref=a)
        self.doc.do("skip", ref=a)
        self.doc.do("complete", 409, ref=a)
        q = self.desk.do("restore", ref=a)["queue"]
        self.assertEqual(q["line"], ["A-002", "A-001"])

    def test_10_ownership(self):
        """A patient cannot view private fields or modify another account's visit."""
        ref = self.book()
        p = User(self.app)
        p.do("signup", name="Other", login="03000000002", password=PW, role="doctor")
        self.assertEqual(p.state()["user"]["role"], "patient")
        self.assertFalse(p.state()["visits"])
        p.do("cancel", 404, ref=ref)
        p.do("move", 404, ref=ref, day=self.day, slot=750)
        p.do("pause", 403)

    def test_11_capacity(self):
        """Three arrivals fill the window; reject an additional booking."""
        for i in range(3):
            self.desk.do("book", name="Guest", mobile=f"0320000000{i}", **self.booking)
        self.patient.do("book", 409, **self.booking)
        self.assertNotIn(630, self.patient.c.get("/api/slots").json["days"][self.day])

    def test_12_time(self):
        """Reject out-of-range dates, invalid windows, breaks and early check-ins."""
        for t in (570, 615, 900, 1050, 1440):
            self.patient.do("book", 409, day=self.day, slot=t)
        self.patient.do("book", 409, day="2026-12-26", slot=660)
        tomorrow = self.patient.do("book", day="2026-12-20", slot=660)["changed"]
        self.desk.do("checkin", 409, ref=tomorrow)
        type(self).clock += timedelta(hours=5)
        self.desk.do("walk", 409, mobile="03000000012", name="Fictional")
        self.assertEqual(len(self.desk.state()["visits"]), 1)

    def test_13_rollover(self):
        """At midnight unfinished visits expire and numbering restarts."""
        ref = self.walk(1)
        self.doc.do("pause")
        type(self).clock += timedelta(days=1)
        self.assertFalse(self.doc.state()["queue"]["paused"])
        self.assertEqual(
            self.patient.do("track", code=ref)["tracked"]["status"], "Expired"
        )
        self.walk(1)
        self.assertEqual(self.doc.state()["queue"]["line"], ["A-001"])

    def test_14_restart(self):
        """A new application instance recovers patient, visit, queue and service."""
        ref = self.book()
        self.desk.do("checkin", ref=ref)
        self.doc.do("delay", minutes=30)
        fresh = User(create_app(self.temp.name, clock=lambda: self.clock))
        v = fresh.do("login", role="patient", **PAT)
        self.assertEqual(v["visits"][0]["token"], "A-001")
        self.assertEqual(v["queue"]["delay"], 30)

    def test_15_concurrent(self):
        """Two reception sessions race to check in one appointment."""
        ref = self.book()
        users = [self.desk, self.staff("receptionist")]

        def check(u):
            return u.c.post(
                "/api/checkin", headers={"X-CSRF-Token": u.csrf}, json={"ref": ref}
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(check, users)), [200, 409])
        self.assertEqual(self.doc.state()["queue"]["line"], ["A-001"])

    def test_16_boundaries(self):
        """Reject missing CSRF, anonymous writes, malformed input and unknown references."""
        guest = User(self.app)
        self.assertEqual(self.doc.c.post("/api/pause", json={}).status_code, 403)
        guest.do("book", 401, **self.booking)
        guest.do("track", 404, code="CQ-000000000000")
        self.desk.do("walk", 400, mobile="invalid", name="Test")
        self.patient.do("book", 400, day=self.day, slot=[])
        self.doc.do("delay", 400, minutes=-1)
        self.assertEqual(self.doc.c.get("/api/call").status_code, 405)

    def test_17_distinct_concurrent(self):
        """Two arrivals at once receive different daily numbers."""
        users = [self.desk, self.staff("receptionist")]

        def walk(i):
            users[i].do("walk", name="Sample", mobile="0300000001" + str(i))

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(walk, range(2)))
        self.assertEqual(self.doc.state()["queue"]["line"], ["A-001", "A-002"])

    def test_18_late_and_assisted(self):
        """Late assisted arrivals join the tail; tracking reveals no contact fields."""
        ref = self.desk.do("book", name="Test", mobile="03000000023", **self.booking)[
            "changed"
        ]
        type(self).clock += timedelta(hours=2)
        self.patient.do("book", 409, day=self.day, slot=630)
        self.walk(3)
        self.desk.do("checkin", ref=ref)
        v = User(self.app).do("track", code=ref)["tracked"]
        self.assertEqual(v["ahead"], 1)
        self.assertNotIn("mobile", v)

    def test_19_session_edges(self):
        """Wait calculation accounts for the afternoon break and midnight."""
        self.walk(1)
        ref = self.walk(2)
        type(self).clock = self.clock.replace(hour=14, minute=55)
        v = self.patient.do("track", code=ref)["tracked"]
        self.assertEqual(v["wait"], 190)
        type(self).clock = self.clock.replace(hour=23, minute=55)
        self.assertIsNone(self.patient.do("track", code=ref)["tracked"]["wait"])

    def test_20_rate_limit(self):
        """Repeated failed attempts are limited without changing an active session."""
        client = User(self.app)
        for i in range(12):
            client.do("login", 401, role="doctor", password="sample-wrong")
        client.do("login", 429, role="doctor", password="sample-wrong")
        self.assertEqual(self.doc.state()["user"]["role"], "doctor")

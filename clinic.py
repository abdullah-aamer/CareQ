"""Domain rules for one physician. All mutation methods run under BEGIN IMMEDIATE."""

import re
import secrets
from datetime import date, timedelta


class Problem(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def mobile(value):
    number = re.sub(r"[ ()-]", "", str(value))
    if number.startswith("+92"):
        number = "0" + number[3:]
    if not re.fullmatch(r"03[0-9]{9}", number):
        raise Problem("Use a Pakistani mobile number beginning with 03 or +92 3.")
    return number


def full_name(value):
    name = " ".join(str(value).split())
    if not 2 <= len(name) <= 60 or not any(c.isalpha() for c in name):
        raise Problem("Enter a name with 2–60 characters.")
    return name


def token(n):
    return f"A-{n:03d}" if n else None


def windows():
    # Minutes after midnight, including two separate outpatient sessions.
    return [*range(600, 900, 30), *range(1080, 1440, 30)]


CAPACITY = 3
CONSULT_MIN = 10
LIVE = ("Waiting", "Serving", "Skipped")


class Clinic:
    def __init__(self, db, now, user):
        self.db, self.now, self.user = db, now, user
        self.day = now.date().isoformat()
        self.stamp = now.isoformat(timespec="seconds")
        self.minutes = now.hour * 60 + now.minute
        self.role = user["role"] if user else None
        self.staff = self.role in ("doctor", "receptionist")
        self.open = 600 <= self.minutes < 900 or self.minutes >= 1080

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def audit(self, action, visit=None):
        self.db.execute(
            "INSERT INTO events(actor,visit,action,stamp) VALUES(?,?,?,?)",
            (self.user["id"] if self.user else None, visit, action, self.stamp),
        )

    def rollover(self):
        self.db.execute(
            """UPDATE visits SET status='Expired',changed=?
                         WHERE day<? AND status IN ('Booked','Waiting','Skipped','Serving')""",
            (self.stamp, self.day),
        )

    def allow(self, *roles):
        if self.role not in roles:
            raise Problem(
                "Please sign in with the appropriate role.", 403 if self.user else 401
            )

    def schedule(self):
        counts = {
            (r[0], r[1]): r[2]
            for r in self.db.execute(
                """SELECT day,slot,count(*) FROM visits WHERE day>=? AND slot IS NOT NULL
               AND status NOT IN ('Cancelled','Expired') GROUP BY day,slot""",
                (self.day,),
            )
        }
        days = {}
        for i in range(7):
            day = (self.now.date() + timedelta(days=i)).isoformat()
            days[day] = [
                t
                for t in windows()
                if (i or t + 30 > self.minutes) and counts.get((day, t), 0) < CAPACITY
            ]
        return days

    def service(self):
        row = self.one("SELECT * FROM service WHERE day=?", self.day)
        return dict(row) if row else {"day": self.day, "paused": 0, "delay": 0}

    def status(self):
        data = self.service()
        rows = list(
            self.db.execute(
                """SELECT token,status FROM visits WHERE day=?
                       AND status IN ('Serving','Waiting') ORDER BY position""",
                (self.day,),
            )
        )
        data.update(
            open=self.open,
            now=self.now.strftime("%H:%M"),
            current=next((token(r[0]) for r in rows if r[1] == "Serving"), None),
            line=[token(r[0]) for r in rows if r[1] == "Waiting"],
            duration=CONSULT_MIN,
        )
        return data

    def present(self, row, state, private=True):
        result = {k: row[k] for k in ("day", "slot", "status")}
        if private:
            result.update({k: row[k] for k in ("name", "mobile", "ref")})
        if row["day"] < self.day and row["status"] in (*LIVE, "Booked"):
            result["status"] = "Expired"
        result["token"] = code = token(row["token"])
        if result["status"] == "Waiting" and code in state["line"]:
            ahead = state["line"].index(code) + int(bool(state["current"]))
            estimate = ahead * CONSULT_MIN + state["delay"]
            crosses_break = self.minutes < 900 <= self.minutes + estimate
            if crosses_break:
                estimate += 180
            overrun = self.minutes + estimate >= 1440
            result.update(
                ahead=ahead,
                wait=None if state["paused"] or not self.open or overrun else estimate,
                crosses_break=crosses_break,
                overrun=overrun,
            )
        return result

    def snapshot(self, code=""):
        state = self.status()
        result = {"queue": state, "user": self.user, "visits": []}
        if self.staff:
            rows = self.db.execute(
                """SELECT * FROM visits WHERE day>=?
                        ORDER BY day,slot,position,id""",
                (self.day,),
            )
            result["visits"] = [self.present(r, state) for r in rows]
        elif self.user:
            rows = self.db.execute(
                """SELECT * FROM visits WHERE owner=?
                  ORDER BY (day>=? AND status IN ('Booked','Waiting','Serving','Skipped'))
                  DESC, day DESC, id DESC LIMIT 40""",
                (self.user["id"], self.day),
            )
            result["visits"] = [self.present(r, state) for r in rows]
        if code:
            raw = code.upper().replace("-", "").strip()
            if re.fullmatch(r"A[0-9]{1,8}", raw):
                row = self.one(
                    "SELECT * FROM visits WHERE token=? AND day=?",
                    int(raw[1:]),
                    self.day,
                )
            elif re.fullmatch(r"CQ[0-9A-F]{12}", raw):
                row = self.one("SELECT * FROM visits WHERE ref=?", "CQ-" + raw[2:])
            else:
                row = None
            if not row:
                raise Problem(
                    "No match. Use today’s token or the full booking reference.", 404
                )
            result["tracked"] = self.present(row, state, False)
        return result

    def target(self, ref):
        row = self.one("SELECT * FROM visits WHERE ref=?", ref)
        if not row or (not self.staff and row["owner"] != self.user["id"]):
            raise Problem("Visit not found.", 404)
        return row

    def change(self, row, status, position=None):
        self.db.execute(
            """UPDATE visits SET status=?,position=coalesce(?,position),
                         changed=? WHERE id=?""",
            (status, position, self.stamp, row["id"]),
        )
        self.audit(status, row["id"])
        return row["ref"]

    def check_in(self, row):
        if row["status"] != "Booked" or row["day"] != self.day:
            raise Problem("Only an active booking for today can be checked in.", 409)
        if not self.open:
            raise Problem("Check-in opens during consultation sessions only.", 409)
        n = self.one(
            "SELECT coalesce(max(token),0)+1 FROM visits WHERE day=?", self.day
        )[0]
        self.db.execute("UPDATE visits SET token=? WHERE id=?", (n, row["id"]))
        return self.change(row, "Waiting", self.tail())

    def tail(self):
        return self.one(
            "SELECT coalesce(max(position),0)+1 FROM visits WHERE day=?", self.day
        )[0]

    def reserve(self, action, body):
        self.allow("patient", "receptionist")
        old = None
        if action == "walk":
            self.allow("receptionist")
            day, slot = self.day, None
        else:
            day, slot = body.get("day"), body.get("slot")
            if not isinstance(day, str) or type(slot) is not int:
                raise Problem("Choose a visit date and an arrival window.")
            if action == "move":
                old = self.target(body.get("ref", ""))
                if old["status"] != "Booked":
                    raise Problem("Only a pending booking can be changed.", 409)
                if (old["day"], old["slot"]) == (day, slot):
                    raise Problem("Select a different window.")
            if slot not in self.schedule().get(day, []):
                raise Problem(
                    "Window full or unavailable. Select a current window.", 409
                )
        if old:
            self.db.execute(
                "UPDATE visits SET day=?, slot=?,changed=? WHERE id=?",
                (day, slot, self.stamp, old["id"]),
            )
            self.audit("Rescheduled", old["id"])
            return old["ref"]
        if self.role == "patient":
            name, phone, owner = self.user["name"], self.user["login"], self.user["id"]
        else:
            name, phone = full_name(body.get("name", "")), mobile(
                body.get("mobile", "")
            )
            # Assisted bookings stay unlinked. A typed phone number is not proof of identity.
            owner = None
        ref = "CQ-" + secrets.token_hex(6).upper()
        cursor = self.db.execute(
            """INSERT INTO visits
          (ref,owner,created_by,name,mobile,day,slot,status,created,changed)
          VALUES(?,?,?,?,?,?,?,'Booked',?,?)""",
            (
                ref,
                owner,
                self.user["id"],
                name,
                phone,
                day,
                slot,
                self.stamp,
                self.stamp,
            ),
        )
        self.audit("Walk-in" if action == "walk" else "Booked", cursor.lastrowid)
        return self.check_in(self.target(ref)) if action == "walk" else ref

    def act(self, action, body):
        ref = body.get("ref", "")
        if action in ("book", "walk", "move"):
            return self.reserve(action, body)
        if action == "cancel":
            self.allow("patient", "receptionist")
            row = self.target(ref)
            if row["status"] != "Booked":
                raise Problem("Only a pending booking can be cancelled.", 409)
            return self.change(row, "Cancelled")
        if action == "checkin":
            self.allow("receptionist")
            return self.check_in(self.target(ref))
        self.allow("doctor", "receptionist")
        if action in ("pause", "resume", "delay"):
            self.db.execute("INSERT OR IGNORE INTO service(day) VALUES(?)", (self.day,))
            if action == "delay":
                minutes = body.get("minutes")
                if type(minutes) is not int or minutes not in (0, 10, 15, 30, 45, 60):
                    raise Problem("Invalid delay.")
                self.db.execute(
                    "UPDATE service SET delay=? WHERE day=?", (minutes, self.day)
                )
            else:
                self.db.execute(
                    "UPDATE service SET paused=? WHERE day=?",
                    (int(action == "pause"), self.day),
                )
            self.audit(action)
            return None
        if self.service()["paused"]:
            raise Problem("Resume service before moving the queue.", 409)
        if action == "call":
            if not self.open:
                raise Problem("Calls are available during consultation hours.", 409)
            if self.one(
                "SELECT id FROM visits WHERE day=? AND status='Serving'", self.day
            ):
                raise Problem("Complete or skip the current visit first.", 409)
            row = self.one(
                """SELECT * FROM visits WHERE day=? AND status='Waiting'
                              ORDER BY position LIMIT 1""",
                self.day,
            )
            if not row or ref != row["ref"]:
                raise Problem("The queue has changed. Review the next patient.", 409)
            return self.change(row, "Serving")
        transitions = {
            "complete": (("Serving",), "Completed"),
            "skip": (("Waiting", "Serving"), "Skipped"),
            "restore": (("Skipped",), "Waiting"),
        }
        if action not in transitions:
            raise Problem("Unknown action.", 404)
        before, after = transitions[action]
        row = self.target(ref)
        if row["day"] != self.day or row["status"] not in before:
            raise Problem("This token can no longer take that action.", 409)
        return self.change(row, after, self.tail() if action == "restore" else None)

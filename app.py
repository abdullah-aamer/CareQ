"""CareQ application factory. The HTTP server and first-run setup are in run.py."""

from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock
from time import monotonic
import secrets
import sqlite3

from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from clinic import Clinic, Problem, full_name, mobile

PKT = timezone(timedelta(hours=5), "PKT")
ROOT = Path(__file__).resolve().parent


def connect(path):
    db = sqlite3.connect(path, timeout=8, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def create_app(directory, demo=False, clock=None, staff=None):
    folder = Path(directory)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    secret = folder / "session.key"
    if not secret.exists():
        secret.write_bytes(secrets.token_bytes(32))
        secret.chmod(0o600)
    dbfile = folder / "careq.sqlite3"

    def now():
        stamp = clock() if clock else datetime.now(PKT)
        return (
            stamp.replace(hour=10, minute=0, second=0, microsecond=0) if demo else stamp
        )

    db = connect(dbfile)
    try:
        db.executescript((ROOT / "schema.sql").read_text(encoding="utf8"))
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM accounts WHERE role='doctor'").fetchone():
            if staff is None:
                raise RuntimeError("Initialize staff using python run.py.")
            for role, name in (
                ("doctor", "Duty physician"),
                ("receptionist", "Front desk"),
            ):
                db.execute(
                    """INSERT INTO accounts(login,role,name,password_hash,created)
                              VALUES(?,?,?,?,?)""",
                    (
                        role,
                        role,
                        name,
                        generate_password_hash(staff[role]),
                        now().isoformat(),
                    ),
                )
        db.commit()
    finally:
        db.close()

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secret.read_bytes(),
        DATABASE=str(dbfile),
        SESSION_REFRESH_EACH_REQUEST=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_NAME="careq_demo" if demo else "careq",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        MAX_CONTENT_LENGTH=16384,
    )
    attempts, guard = defaultdict(deque), Lock()

    @app.after_request
    def headers(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        response.headers.update(
            {
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; "
                "frame-src https://www.google.com; frame-ancestors 'none'; "
                "object-src 'none'; base-uri 'self'; form-action 'self'",
            }
        )
        return response

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/health")
    def health():
        db = connect(dbfile)
        try:
            db.execute("SELECT id FROM accounts LIMIT 1").fetchone()
        finally:
            db.close()
        return {"ok": True}

    @app.errorhandler(Problem)
    def problem(exc):
        return jsonify(error=str(exc)), exc.status

    @app.errorhandler(sqlite3.IntegrityError)
    def conflict(exc):
        return (
            jsonify(error="An active visit for this mobile and date already exists."),
            409,
        )

    @app.errorhandler(sqlite3.OperationalError)
    def busy(exc):
        app.logger.exception("Database error")
        return jsonify(error="Database unavailable. Please try again."), 503

    @app.teardown_request
    def release(exc):
        if "db" in g:
            g.db.close()  # Any failed transaction is rolled back.

    def limit(key, maximum):
        with guard:
            seen = attempts[(request.remote_addr, key)]
            t = monotonic()
            while seen and seen[0] < t - 60:
                seen.popleft()
            if len(seen) >= maximum:
                raise Problem("Too many requests. Try again in one minute.", 429)
            seen.append(t)

    def identity():
        row = g.db.execute(
            "SELECT id,name,role,login FROM accounts WHERE id=?", (session.get("uid"),)
        ).fetchone()
        return dict(row) if row else None

    def auth(action, body, c):
        if action == "logout":
            session.clear()
            return
        limit("auth", 15)
        password = body.get("password", "")
        if not isinstance(password, str) or not 8 <= len(password) <= 128:
            raise Problem("Use a password with 8–128 characters.")
        if action == "signup":
            login = mobile(body.get("login", ""))
            name = full_name(body.get("name", ""))
            if c.one("SELECT id FROM accounts WHERE login=?", login):
                raise Problem("That mobile is already registered. Log in instead.", 409)
            uid = g.db.execute(
                """INSERT INTO accounts(name,login,role,password_hash,created)
                        VALUES(?,?,'patient',?,?)""",
                (name, login, generate_password_hash(password), c.stamp),
            ).lastrowid
        else:
            role = body.get("role")
            if role not in ("patient", "doctor", "receptionist"):
                raise Problem("Choose your portal.")
            login = mobile(body.get("login", "")) if role == "patient" else role
            account = c.one(
                "SELECT * FROM accounts WHERE login=? AND role=?", login, role
            )
            if not account or not check_password_hash(
                account["password_hash"], password
            ):
                raise Problem("Login details do not match this portal.", 401)
            uid = account["id"]
        session.clear()
        session.permanent = True
        session["uid"] = uid

    @app.route("/api/<action>", methods=["GET", "POST"])
    def api(action):
        reading = action in ("state", "slots")
        if reading != (request.method == "GET"):
            raise Problem("Method not allowed.", 405)
        if not reading:
            supplied = request.headers.get("X-CSRF-Token", "")
            if not session.get("csrf") or not secrets.compare_digest(
                supplied.encode(), session["csrf"].encode()
            ):
                raise Problem("Session changed. Refresh this page first.", 403)
            body = request.get_json(silent=True)
            if not isinstance(body, dict) or any(
                not isinstance(v, (int, str)) for v in body.values()
            ):
                raise Problem("Send a JSON object with simple field values.")
        g.db = connect(dbfile)
        g.db.execute("BEGIN" if reading or action == "track" else "BEGIN IMMEDIATE")
        c = Clinic(g.db, now(), identity())
        ref = None
        code = ""
        if action == "slots":
            c.allow("patient", "receptionist")
            return jsonify(days=c.schedule())
        if action == "track":
            limit("lookup", 90)
            code = str(body.get("code", "")).strip()
            if not code:
                raise Problem("Enter a token or reference.")
        elif not reading:
            c.rollover()
            if action in ("signup", "login", "logout"):
                auth(action, body, c)
                c = Clinic(g.db, c.now, identity())
            else:
                ref = c.act(action, body)
        result = c.snapshot(code)
        g.db.commit()
        result.update(
            csrf=session.setdefault("csrf", secrets.token_urlsafe(32)),
            demo=demo,
            changed=ref,
        )
        return jsonify(result)

    return app

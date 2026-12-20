"""Local launcher. Accounts and patient data are outside the repository by default."""

import argparse
import getpass
import os
from pathlib import Path
import secrets
from threading import Timer
import webbrowser
from waitress import serve
from app import create_app, connect


def passwords():
    roles = {}
    for role in ("doctor", "receptionist"):
        while True:
            p = getpass.getpass(f"Set {role} password (8-128 characters): ")
            if 8 <= len(p) <= 128 and p == getpass.getpass("Confirm password: "):
                roles[role] = p
                break
            print("Invalid length or confirmation. Try again.")
    return roles


def main():
    parser = argparse.ArgumentParser(description="CareQ local academic application")
    parser.add_argument(
        "--demo", action="store_true", help="Separate practice database at 10 AM PKT"
    )
    parser.add_argument(
        "--open", action="store_true", help="Open in the default browser"
    )
    parser.add_argument("--port", type=int)
    parser.add_argument(
        "--reset-staff",
        action="store_true",
        help="Set both local staff passwords and end sessions",
    )
    args = parser.parse_args()
    port = args.port or (5051 if args.demo else 5050)
    folder = Path(os.environ.get("CAREQ_HOME", Path.home() / ".careq")) / (
        "demo" if args.demo else "main"
    )
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    dbfile = folder / "careq.sqlite3"
    first = not dbfile.exists()
    if not first:
        db = connect(dbfile)
        try:
            first = (
                not db.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='accounts'"
                ).fetchone()
                or not db.execute(
                    "SELECT 1 FROM accounts WHERE role='doctor'"
                ).fetchone()
            )
        finally:
            db.close()
    staff = passwords() if first or args.reset_staff else None
    app = create_app(folder, args.demo, staff=staff)
    if args.reset_staff and not first:
        from werkzeug.security import generate_password_hash

        db = connect(dbfile)
        try:
            with db:
                db.execute("BEGIN IMMEDIATE")
                for role, value in staff.items():
                    db.execute(
                        "UPDATE accounts SET password_hash=? WHERE role=?",
                        (generate_password_hash(value), role),
                    )
            (folder / "session.key").write_bytes(secrets.token_bytes(32))
        finally:
            db.close()
        print("Passwords changed. Restart CareQ.")
        return
    url = f"http://127.0.0.1:{port}"
    print(
        f"CareQ | {'Practice, 10 AM' if args.demo else 'Pakistan local time'} | {url}"
    )
    print(
        f"Data folder: {folder}\nUse fictional data only. Press Ctrl+C to stop.",
        flush=True,
    )
    if args.open:
        Timer(1.2, webbrowser.open, args=(url,)).start()
    serve(app, host="127.0.0.1", port=port, threads=6, max_request_body_size=32768)


if __name__ == "__main__":
    main()

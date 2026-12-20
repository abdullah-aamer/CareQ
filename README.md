# CareQ | Clinic Appointment and Patient Queue Management

[![CareQ automated tests](https://github.com/abdullah-aamer/CareQ/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/abdullah-aamer/CareQ/actions/workflows/check.yml)

CareQ is a **clinic appointment booking and digital token system** built with Python, Flask and SQLite. It brings booked patients and walk-ins into one live queue. Patients can follow their place in line without asking reception for an update.

[Windows setup](#start-on-windows) · [Terminal setup](#run-from-a-terminal) · [Try a visit](#try-one-complete-visit) · [Requirements PDF](docs/CareQ-SRS.pdf) · [Screenshots](docs/screenshots/)

![CareQ home page showing booking, digital token tracking and patient, receptionist and doctor portals](docs/screenshots/home.png)

## How the queue works

A booking reserves an arrival window. Reception assigns a token at check-in, so a walk-in who arrived first keeps their place. If the doctor calls a patient who is away, reception can return that token to the end of the queue.

| Portal | What you can do |
| --- | --- |
| **Patient** | Book, reschedule or cancel a visit. Track your digital token, people ahead and estimated wait. |
| **Reception** | Find reservations, check in arrivals and issue tokens to walk-ins. |
| **Doctor** | Call the next patient, record a delay, pause the queue and finish a consultation. |
| **Waiting room** | Follow the current token and upcoming turns on a display that omits patient names. |

| [Reception desk](docs/screenshots/reception.png) | [Live queue](docs/screenshots/queue.png) |
| --- | --- |
| ![Reception dashboard with walk-ins and reserved visits](docs/screenshots/reception.png) | ![Public token display with the current and next patients identified by token](docs/screenshots/queue.png) |

**Classroom demonstration.** Use fictional patient details only. CareQ runs locally for a single physician. The facilities listed in the example directory have no booking connection or affiliation with this project.

## Start on Windows

1. Install [Python 3.12](https://www.python.org/downloads/), including the Python launcher. Extract the whole ZIP before running it.
2. Double-click **Start-Windows.bat**. Choose **2** for a classroom demonstration at any hour. Choose **1** to use the current time (UTC+5). Internet access is needed for the first dependency installation.
3. On first launch in each mode, choose and confirm a doctor password, then a receptionist password. Use different passwords of 8–128 characters. Characters are hidden while typing. Keep these local.
4. Keep the terminal open. The browser opens automatically. If needed, use the address below. Press Ctrl+C in the terminal to stop.

| Mode | Address | Clock | Storage under your home folder |
| --- | --- | --- | --- |
| Practice | [127.0.0.1:5051](http://127.0.0.1:5051/) | Today’s date at 10 AM (UTC+5) | `.careq/demo` |
| Standard | [127.0.0.1:5050](http://127.0.0.1:5050/) | Current time (UTC+5) | `.careq/main` |

Practice also saves real changes to its own local SQLite file. Both modes start empty. There are no built-in production passwords or hardcoded live token numbers. Test fixtures are temporary and cannot sign in to your installation.

## Run from a terminal

From the directory containing `run.py`, use a Python 3.12 virtual environment.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py --demo --open
```

**Linux or macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run.py --demo --open
```

Omit `--demo` for standard mode. Use `--port 5052` to choose another port. Run the server from a terminal, not by opening the HTML template. GitHub Pages cannot execute this Python backend.

## Try one complete visit

1. Select **Book appointment**, then **New patient? Create an account**. Use a fictional name and an 11-digit sample mobile such as `03000000001`. Book today and copy the reference.
2. In another browser profile, choose **Receptionist login**. Use the receptionist password from setup. Add a walk-in with a different fictional number, then locate the first reference and confirm **Check in**. These patients should now be A-001 and A-002 on a fresh day.
3. Open a third profile, choose **Doctor login**, then **Call next**. Complete A-001 and call A-002. The patient sees the new status automatically.
4. Try pausing, posting a delay, skipping and rejoining. Use **Live queue** from a signed-out browser to show the public display.

A single browser profile shares a login across tabs. Use separate profiles or browsers to show several roles at once. Alternatively, use the account menu to switch logins sequentially.

## Operating rules

The demo uses Pakistan Standard Time (PKT, UTC+5) and validates Pakistani mobile numbers. The clinic directory contains examples from Rawalpindi. The directory and booking system operate independently.

- Consultations run daily from 10 AM to 3 PM and 6 PM to midnight PKT. The week's selectable dates start today. A 30-minute window can accept three reservations while it remains open.
- One mobile can have one active visit per date. An appointment can be moved or cancelled before check-in. A confirmed arrival takes its position at reception, even if the patient is early or late on the same date.
- The desk can admit a walk-in during consultation hours. Assisted visits are tracked by reference, and remain separate from self-registered accounts.
- Only one patient can be serving. A skipped token keeps its number but rejoins at the tail. Pausing blocks token movement and hides estimates. The desk may continue recording arrivals during a pause.
- The estimate is ten minutes per person ahead, including the current consultation, plus the reported delay. It includes the three-hour break when crossed. Estimates reaching midnight are withheld. Unfinished visits expire on the next PKT date.
- A visible client checks the server every four seconds while idle. New calls are unavailable outside session hours. Public tracking uses today's token or a full reference and omits identifying fields.

## Storage, passwords and recovery

The server binds to 127.0.0.1. Passwords are hashed with Werkzeug. Requests use a signed session cookie and a session-bound CSRF value. A local rate limit covers account operations. SQLite writes are serialized, with additional uniqueness checks for the active visit, daily token and current consultation.

The database is **not encrypted at rest**. Use fictional data only. Mobile ownership is not verified. There is no remote patient password recovery or live connection to a clinic. This release is for local demonstration, not public medical operations.

- To back up, stop the server and copy the entire mode folder to a private location. Restore only while stopped. Do not commit this folder, its database, WAL files, session key, real credentials or local virtual environments.
- If staff passwords are forgotten, stop the server and run `python run.py --demo --reset-staff` from the active environment. Restart normally. Omit `--demo` for the standard database. This rotates the session key and invalidates prior sessions.
- For a separate clean rehearsal, set `CAREQ_HOME` to a new private directory **outside** this repository before starting. This keeps existing records intact.

## Verification

```bash
python -m unittest discover -s tests -v
```

The backend suite runs against temporary databases. For the optional multi-session browser test, install additional testing tools in the virtual environment.

```bash
python -m pip install playwright
python -m playwright install chromium
python tests/browser_flow.py
```

The browser test launches a private temporary Waitress instance. To update the sample PNGs, pass `--capture` explicitly. Set `CHROMIUM` only if you need to use a particular compatible browser executable. The supplied GitHub Actions workflow runs both test suites on push or pull request when enabled.

## Project guide

| File | Purpose |
| --- | --- |
| [SRS in PDF](docs/CareQ-SRS.pdf) · [Editable SRS](docs/CareQ-SRS.docx) | Requirements, architecture, test cases, deployment and a link to the source notes |
| [Presentation and demonstration](docs/Presentation-and-demo.md) | Four-person oral presentation, rehearsal and viva questions |
| [Test evidence](docs/test-results.txt) | Recorded backend, browser and launcher checks |
| [Design diagrams](docs/diagrams/) | Wireframes, architecture, system flow, database design and UML |
| [Screenshots](docs/screenshots/) | Running interface at multiple screen widths |
| [Research and source notes](docs/Research.md) | Provider references, map links, license and limitations |
| [Submission checklist](docs/Submission.md) | Repository and collaborator status |
| [Server](app.py) · [Rules](clinic.py) · [Schema](schema.sql) | Application factory, domain logic and storage |
| [Browser client](static/app.js) · [Styles](static/style.css) | Dashboard interactions, polling and responsive design |

## Team

National University of Technology (NUTECH), Department of Computer Science. Software Engineering, BSCS 25-C, Fall 2026. Instructor **Ms. Saima Yasmeen**.

[Muhammad Abdullah Bin Aamer](https://github.com/abdullah-aamer) · [Muhammad Kabeer Atif](https://github.com/KabeerAtif-7) · Wahab Ali Taimoor · Haseeb Ullah

"use strict";
// CareQ browser client. The server owns all permissions, scheduling and queue order.
const $ = (id) => document.getElementById(id);
const svg = (name) =>
  '<svg aria-hidden="true"><use href="#' + name + '"/></svg>';
const esc = (value) =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const roles = [
  {
    title: "Patient",
    icon: "patient",
    css: "patient",
    copy: "Book appointments and track your token in real time.",
  },
  {
    title: "Receptionist",
    icon: "headset",
    css: "receptionist",
    copy: "Manage bookings, check-ins and walk-in patients.",
  },
  {
    title: "Doctor",
    icon: "scope",
    css: "doctor-role",
    copy: "Call the next patient and manage consultations.",
  },
];
const button = (action, label, style = "primary", disabled = false) =>
  '<button type="button" class="btn ' +
  style +
  '" data-act="' +
  action +
  '" ' +
  (disabled ? "disabled" : "") +
  ">" +
  label +
  "</button>";
const link = (action, label) =>
  '<button type="button" class="link" data-act="' +
  action +
  '">' +
  label +
  "</button>";
const tile = (icon) => '<span class="tile">' + svg(icon) + "</span>";
const badge = (label) => '<span class="tag">' + label + "</span>";
const panel = (label, value, accent = false) =>
  '<div class="panel ' +
  (accent ? "feature" : "") +
  '"><span>' +
  label +
  "</span><b>" +
  value +
  "</b></div>";
const section = (icon, title, desc) =>
  '<div class="entryline">' +
  tile(icon) +
  "<div><strong>" +
  title +
  "</strong><p>" +
  desc +
  "</p></div></div>";
const field = (label, name, value = "", attrs = "") =>
  "<label>" +
  label +
  '<input name="' +
  name +
  '" value="' +
  esc(value) +
  '" required ' +
  attrs +
  "></label>";
const option = (value, text, active = false) =>
  '<option value="' +
  value +
  '" ' +
  (active ? "selected" : "") +
  ">" +
  text +
  "</option>";
const submit = (label) =>
  '<button class="btn primary full" type="submit">' + label + "</button>";
const errorBox = '<p id="error" class="error" role="alert" hidden></p>';
function error(message) {
  $("error").hidden = false;
  $("error").textContent = message;
  $("error").scrollIntoView({ block: "nearest" });
}
const dialog = $("dialog");
$("cards").innerHTML = roles
  .map(
    (r, i) =>
      '<button class="card ' +
      r.css +
      '" data-act="login:' +
      i +
      '">' +
      tile(r.icon) +
      '<span class="details"><strong>' +
      r.title +
      '</strong><span class="desc">' +
      r.copy +
      '</span><span class="access">' +
      r.title +
      " login " +
      svg("login") +
      "</span></span></button>",
  )
  .join("");
function menus(activeMenu = "") {
  $("roles").hidden = activeMenu !== "menu";
  $("navigation").classList.toggle("open", activeMenu === "mobile");
  $("loginMenu").setAttribute("aria-expanded", activeMenu === "menu");
  document
    .querySelector(".hamburger")
    .setAttribute("aria-expanded", activeMenu === "mobile");
}
let state,
  view = "home",
  tracking = "",
  filter = "",
  busy = false,
  polling = false,
  epoch = 0,
  toastTimer;
const role = () => state?.user?.role;
const roleNo = () => roles.findIndex((r) => r.title.toLowerCase() === role());
const today = () => state.queue.day;
const dateText = (day) =>
  new Date(day + "T12:00:00").toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
function hour(t) {
  const h = Math.floor(t / 60) % 24;
  return (
    (h % 12 || 12) +
    ":" +
    String(t % 60).padStart(2, "0") +
    (h < 12 ? " AM" : " PM")
  );
}
const windowText = (t) =>
  t === null ? "Walk-in" : hour(t) + " – " + hour(t + 30);
const when = (v) => dateText(v.day) + " · " + windowText(v.slot);
const board = () => state.queue;
const find = (ref) => state.visits.find((v) => v.ref === ref);
const row = (a, b = "") => '<div class="row">' + a + b + "</div>";
const strip = (...values) =>
  '<div class="metrics">' + values.join("") + "</div>";
const box = (value) => '<div class="sheet stack">' + value + "</div>";
const split = (left, right) =>
  '<div class="desk"><div class="stack">' +
  left +
  '</div><div class="stack">' +
  right +
  "</div></div>";
const empty = (msg) => '<div class="void">' + svg("calendar") + msg + "</div>";
const tag = (label) =>
  '<span class="tag ' +
  ({
    Booked: "blue",
    Skipped: "orange",
    Expired: "gray",
    Cancelled: "gray",
    Completed: "gray",
  }[label] || "") +
  '">' +
  label +
  "</span>";
const external = (url, label, css = "link") =>
  '<a class="' +
  css +
  '" target="_blank" rel="noopener noreferrer" href="' +
  esc(url) +
  '">' +
  label +
  "</a>";
function toast(msg) {
  if (dialog.open && $("error")) return error(msg);
  clearTimeout(toastTimer);
  $("toast").innerText = msg;
  $("toast").hidden = false;
  toastTimer = setTimeout(() => ($("toast").hidden = true), 4500);
}
async function api(action, data) {
  const opts = data
    ? {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": state?.csrf || "",
        },
        body: JSON.stringify(data),
      }
    : {};
  opts.signal = AbortSignal.timeout(12000);
  let res;
  try {
    res = await fetch("/api/" + action, opts);
  } catch {
    throw Error(
      "Server unavailable. Reconnect and check the current status before retrying.",
    );
  }
  const result = await res
    .json()
    .catch(() => ({ error: "Request failed. Please refresh and try again." }));
  if (!res.ok) throw Error(result.error);
  return result;
}
function banner(offline = false) {
  const note = $("notice");
  note.hidden = false;
  note.classList.toggle("bad", offline);
  note.textContent = offline
    ? "Connection lost. Showing the last available information. Retrying…"
    : (state.demo
        ? "Practice mode · 10:00 AM PKT · Separate database"
        : "Academic clinic · Rawalpindi, Pakistan") +
      " · Use fictional details only. No bookings are sent to external clinics.";
}
function hydrate(data, force = false) {
  const old = state;
  state = data;
  banner();
  const q = board(),
    r = roles[roleNo()];
  $("clinicStatus").innerHTML =
    "<i></i>" +
    (q.paused ? "Service paused" : q.open ? "Clinic open" : "Clinic closed");
  $("clinicStatus").classList.toggle("wait", !!q.paused || !q.open);
  $("servingLabel").textContent = q.paused
    ? "Service paused"
    : q.current
      ? "Now serving"
      : "Today’s queue";
  $("serving").textContent =
    q.current || (q.line.length ? q.line.length + " waiting" : "No waitlist");
  $("liveStatus").innerHTML = "<i></i>Live";
  $("loginText").textContent = r ? r.title : "Log in";
  $("portalNav").hidden = !r;
  if (!old || old.user?.id !== data.user?.id || force) {
    $("roles").innerHTML =
      (r
        ? '<button data-act="dashboard">' +
          svg("user") +
          "My dashboard</button>"
        : "") +
      roles
        .map(
          (v, i) =>
            '<button class="' +
            v.css +
            '" data-act="login:' +
            i +
            '">' +
            svg(v.icon) +
            v.title +
            " login</button>",
        )
        .join("") +
      (r
        ? '<button data-act="logout">' + svg("login") + "Log out</button>"
        : "");
  }
  if (old && old.user?.id !== state.user?.id && !force) {
    dialog.close();
    go(r ? "dashboard" : "home");
    return;
  }
  if (
    view !== "home" &&
    view !== "clinic" &&
    (force || JSON.stringify(old) !== JSON.stringify(data))
  )
    render();
}
async function refresh() {
  if (polling || busy || document.hidden) return;
  const rev = epoch;
  polling = true;
  try {
    const data = await api(
      view === "tracking" ? "track" : "state",
      view === "tracking" ? { code: tracking } : null,
    );
    if (epoch === rev) hydrate(data);
  } catch (e) {
    if (epoch !== rev) return;
    if (view === "tracking" && /No match|Session changed/.test(e.message)) {
      go("queue");
      toast(e.message);
      return;
    }
    banner(true);
    $("liveStatus").textContent = "Offline";
  } finally {
    polling = false;
  }
}
function go(next) {
  epoch++;
  menus();
  dialog.close();
  view = next === "dashboard" && !role() ? "home" : next;
  $("home").hidden = view !== "home";
  $("workspace").hidden = view === "home";
  document.querySelectorAll("nav [data-act]").forEach((a) => {
    const selected = a.dataset.act === view;
    a.classList.toggle("current", selected);
    if (selected) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (view !== "home") render();
  window.scrollTo(0, 0);
}
function show(title, icon, body, css = "") {
  $("inside").innerHTML =
    '<div class="top ' +
    css +
    '">' +
    tile(icon) +
    '<h2 tabindex="-1" id="dialogTitle">' +
    title +
    '</h2><button class="close" aria-label="Close" data-act="close">' +
    svg("close") +
    '</button></div><div class="stack">' +
    body +
    '</div><div class="hint">' +
    svg("info") +
    "Academic application · Use fictional details only</div>";
  if (!dialog.open) dialog.showModal();
  $("dialogTitle").focus({ preventScroll: true });
  dialog.scrollTop = 0;
}
function form(title, icon, fields, label, task, after = "", css = "") {
  show(
    title,
    icon,
    '<form id="entryForm">' +
      fields +
      errorBox +
      submit(label) +
      "</form>" +
      after,
    css,
  );
  $("entryForm").onsubmit = async (e) => {
    e.preventDefault();
    if (busy) return;
    const f = e.currentTarget;
    f.querySelector("[type=submit]").disabled = true;
    $("error").hidden = true;
    try {
      await task(Object.fromEntries(new FormData(f)));
    } catch (e) {
      if (dialog.open && $("error")) error(e.message);
      else toast(e.message);
    } finally {
      f.querySelector("[type=submit]").disabled = false;
    }
  };
}
async function write(action, body = {}, success) {
  if (busy) return;
  busy = true;
  if ($("delay")) $("delay").disabled = true;
  epoch++;
  try {
    const data = await api(action, body);
    dialog.close();
    if (["delay", "login", "logout", "signup"].includes(action))
      selectedDelay = null;
    hydrate(data, true);
    if (success) await success(data);
    else go("dashboard");
  } finally {
    busy = false;
    if ($("delay")) $("delay").disabled = false;
  }
}
function auth(i = 0, create = false, thenBook = false) {
  const r = roles[i],
    kind = r.title.toLowerCase();
  if (role() === kind && !create) return go("dashboard");
  const fields =
    (create
      ? field("Full name", "name", "", 'maxlength="60" autocomplete="name"')
      : "") +
    (i === 0
      ? field(
          "Mobile number",
          "login",
          "",
          'type="tel" autocomplete="username" placeholder="03XX XXXXXXX"',
        )
      : '<div class="note">' +
        r.title +
        " access uses the password set at local installation. Staff accounts cannot be created online.</div>") +
    field(
      "Password",
      "password",
      "",
      'type="password" minlength="8" maxlength="128" placeholder="At least 8 characters" autocomplete="' +
        (create ? "new-password" : "current-password") +
        '"',
    ) +
    '<label><input id="reveal" type="checkbox">Show password</label>';
  form(
    create ? "Create patient account" : r.title + " login",
    r.icon,
    fields,
    create ? "Create account" : "Log in as " + kind,
    (data) =>
      write(create ? "signup" : "login", { ...data, role: kind }, async () => {
        filter = "";
        go("dashboard");
        if (thenBook) await booking();
      }),
    i === 0
      ? link(
          (create ? "patientLogin" : "signup") + ":" + Number(thenBook),
          create
            ? "Already registered? Log in"
            : "New patient? Create an account",
        )
      : "",
    r.css,
  );
  $("reveal").onchange = (e) =>
    ($("entryForm").elements.password.type = e.target.checked
      ? "text"
      : "password");
}
async function booking(existing = null, walk = false) {
  if (!role() || role() === "doctor") return auth(0, false, true);
  const desk = role() === "receptionist";
  const days = walk ? {} : (await api("slots")).days;
  const available = Object.keys(days).filter((d) => days[d].length);
  const fields =
    (existing
      ? '<div class="note">' +
        esc(existing.name) +
        " · " +
        when(existing) +
        "</div>"
      : desk
        ? field("Patient name", "name", "", 'maxlength="60"') +
          field(
            "Mobile number",
            "mobile",
            "",
            'type="tel" placeholder="03XX XXXXXXX"',
          )
        : '<div class="note"><strong>' +
          esc(state.user.name) +
          "</strong> · " +
          esc(state.user.login) +
          "</div>") +
    (walk
      ? ""
      : '<label>Visit date<select name="day">' +
        available
          .map((d) =>
            option(
              d,
              (d === today() ? "Today · " : "") + dateText(d),
              existing?.day === d,
            ),
          )
          .join("") +
        '</select></label><label>Arrival window · PKT<select name="slot"></select></label>') +
    '<p class="mini">' +
    (walk
      ? "Confirm the patient is here. They will join the end of the queue."
      : "Your booking reserves an arrival window. Check in at reception for a token. Consultation order follows check-in time.") +
    "</p>";
  form(
    walk ? "Add walk-in" : existing ? "Reschedule visit" : "Book appointment",
    walk ? "patient" : "calendar",
    fields,
    walk ? "Confirm walk-in" : existing ? "Save changes" : "Confirm booking",
    (data) => {
      if (!walk) data.slot = Number(data.slot);
      if (existing) data.ref = existing.ref;
      return write(walk ? "walk" : existing ? "move" : "book", data, (res) => {
        filter = "";
        go("dashboard");
        receipt(
          find(res.changed),
          walk
            ? "Walk-in checked in"
            : existing
              ? "Visit rescheduled"
              : "Booking confirmed",
        );
      });
    },
  );
  if (!walk) {
    const f = $("entryForm").elements;
    const slots = () => {
      f.slot.innerHTML = days[f.day.value]
        .map((t) => option(t, windowText(t), existing?.slot === t))
        .join("");
    };
    slots();
    f.day.onchange = slots;
  }
}
function receipt(v, title) {
  show(
    title,
    "check",
    panel(
      v.token ? "Your token" : "Booking reference",
      v.token || v.ref,
      true,
    ) +
      "<p>" +
      when(v) +
      "</p><p>" +
      (v.token
        ? "Use this token to follow today’s queue."
        : "Keep your reference and check in on the visit date to get a digital token.") +
      "</p>" +
      '<div class="note">CareQ teaching clinic · Rawalpindi. This visit exists only in your local CareQ database.</div>' +
      button("close", "Done"),
  );
}
function confirmVisit(action, ref) {
  const v = find(ref);
  if (!v) throw Error("The visit has changed. Please refresh.");
  const titles = {
    cancel: "Cancel visit",
    checkin: "Confirm arrival",
    complete: "Complete visit",
    skip: "Skip token",
    restore: "Rejoin queue",
  };
  form(
    titles[action],
    "ticket",
    '<div class="note"><strong>' +
      esc(v.name) +
      "</strong><br>" +
      when(v) +
      "<br>" +
      (v.token || v.ref) +
      "</div>" +
      "<p>" +
      {
        cancel: "Release this arrival window?",
        checkin:
          "Is the patient at reception? Check-in assigns the next token.",
        complete: "End this consultation?",
        skip: "Hold this token until the patient returns?",
        restore: "Place this token at the end of the waiting list?",
      }[action] +
      "</p>",
    titles[action],
    () =>
      write(action, { ref }, () => {
        if (action === "checkin") receipt(find(ref), "Token issued");
        else toast("Visit updated.");
      }),
    link("close", "Go back"),
  );
}
function lookup() {
  form(
    "Track your visit",
    "ticket",
    field(
      "Today’s token or booking reference",
      "code",
      "",
      'placeholder="A-001 or CQ-…" maxlength="18" autocomplete="off"',
    ) +
      '<p class="mini">Token numbers restart daily. Your private reference also works for future or past visits.</p>',
    "Check status",
    (data) =>
      write("track", data, () => {
        tracking = data.code;
        go("tracking");
      }),
    link("queue", "View live queue"),
  );
}
function waitNote() {
  const q = board();
  return (
    '<p class="mini">' +
    (q.paused
      ? "Service is paused. Estimates will return when service resumes."
      : !q.open
        ? "Consultations are closed. Check the session hours."
        : "Estimates use " +
          q.duration +
          " minutes per person ahead" +
          (q.delay ? " plus a reported delay of " + q.delay + " minutes" : "") +
          ". Times may change.") +
    "</p>"
  );
}
function statusPanel(v) {
  const q = board();
  const text = {
    Booked: "Check in at reception to get your token.",
    Skipped:
      "You missed your call. Ask reception to rejoin at the end of the queue.",
    Serving: q.paused
      ? "Service is paused. Wait for staff guidance."
      : "It’s your turn. Please go to the consultation room.",
    Completed: "Your consultation is complete.",
    Expired: "The session has ended. Book another visit if needed.",
    Cancelled: "This visit was cancelled.",
  };
  return (
    '<div class="panel feature">' +
    row("<b>" + (v.token || "Appointment") + "</b>", tag(v.status)) +
    "<span>" +
    when(v) +
    "</span>" +
    (v.status === "Waiting"
      ? '<div class="pair">' +
        panel("People ahead", v.ahead) +
        panel("Est. wait", v.wait === null ? "On hold" : v.wait + " min") +
        "</div>" +
        waitNote() +
        (v.overrun
          ? "<p>Expected time reaches closing. Contact the desk about the next session.</p>"
          : v.crosses_break && v.wait !== null
            ? "<p>Includes the 3 PM to 6 PM break.</p>"
            : "")
      : "<p>" + text[v.status] + "</p>") +
    "</div>"
  );
}
function times() {
  return box(
    "<h2>Clinic hours</h2>" +
      section(
        "clock",
        "Daily · Pakistan time",
        "10:00 AM – 3:00 PM<br>6:00 PM – midnight",
      ) +
      section(
        "pin",
        "Rawalpindi, Pakistan",
        "Single-physician teaching clinic",
      ) +
      link("clinic", "Clinic information & directions"),
  );
}
function liveCard() {
  const q = board();
  return (
    '<div class="queueBig"><div class="eyebrow">' +
    svg("signal") +
    (q.paused
      ? "Paused"
      : q.current
        ? "Now serving"
        : q.open
          ? "Queue open"
          : "Outside clinic hours") +
    "</div><strong>" +
    (q.current || "—") +
    "</strong><p>" +
    q.line.length +
    " waiting" +
    (q.delay ? " · " + q.delay + " min delay" : "") +
    "</p>" +
    button("track", svg("ticket") + "Track token") +
    "</div>"
  );
}
function heading(
  title,
  subtitle,
  actions = "",
  eyebrow = "CareQ · Rawalpindi",
) {
  return (
    '<div class="workspaceHead"><div><div class="eyebrow">' +
    eyebrow +
    "</div><h1>" +
    title +
    "</h1><p>" +
    subtitle +
    '</p></div><div class="actions">' +
    actions +
    "</div></div>"
  );
}
function queuePage() {
  const q = board();
  return (
    heading(
      "Live queue",
      dateText(today()) + " · " + q.now + " PKT · Updates every 4 seconds",
      role()
        ? button("dashboard", "My dashboard", "secondary")
        : button("book", "Book appointment"),
    ) +
    split(
      liveCard() +
        box(
          "<h2>Up next</h2>" +
            (q.line.length
              ? '<div class="pillline">' + q.line.map(badge).join("") + "</div>"
              : empty("Nobody is waiting right now.")) +
            waitNote(),
        ),
      times() +
        box(
          "<h2>How the line moves</h2><p>Each arrival joins in check-in order. A missed token can return at the end of the line.</p>",
        ),
    )
  );
}
function visitRow(v, desk = false) {
  const id = v.ref,
    open = v.status === "Booked";
  const controls = open
    ? (desk && v.day === today()
        ? button("checkin:" + id, "Check in", "primary", !board().open)
        : "") +
      link("move:" + id, "Reschedule") +
      button("cancel:" + id, "Cancel", "danger")
    : "";
  return (
    '<div class="record row"><div><strong>' +
    (desk ? esc(v.name) : when(v)) +
    "</strong> " +
    tag(v.status) +
    (desk
      ? '<div class="mini">' + when(v) + " · " + esc(v.mobile) + "</div>"
      : "") +
    '<div class="ref">' +
    id +
    (v.token ? " · " + v.token : "") +
    '</div></div><div class="buttons">' +
    controls +
    "</div></div>"
  );
}
function patientPage() {
  const list = state.visits;
  const upcoming = list
    .filter((v) => v.status === "Booked")
    .sort((a, b) => a.day.localeCompare(b.day));
  const live = list.find((v) =>
    ["Serving", "Waiting", "Skipped"].includes(v.status),
  );
  const history = list.filter((v) =>
    ["Completed", "Cancelled", "Expired"].includes(v.status),
  );
  return (
    heading(
      "Hello, " + esc(state.user.name.split(" ")[0]),
      "Manage your appointments and follow your turn.",
      button("book", svg("calendar") + "Book appointment"),
      "Patient portal",
    ) +
    split(
      (live ? box("<h2>Today’s visit</h2>" + statusPanel(live)) : "") +
        box(
          "<h2>Upcoming appointments</h2><div>" +
            (upcoming.map((v) => visitRow(v)).join("") ||
              empty("No upcoming appointments.")) +
            "</div>",
        ) +
        (history.length
          ? box(
              "<h2>Recent visits</h2><div>" +
                history.map((v) => visitRow(v)).join("") +
                "</div>",
            )
          : ""),
      liveCard() + times(),
    )
  );
}
function matches(v) {
  return [v.ref, v.name, v.mobile]
    .join(" ")
    .toLowerCase()
    .includes(filter.trim().toLowerCase());
}
function scheduled() {
  const list = state.visits.filter((v) => v.status === "Booked" && matches(v));
  return (
    list.map((v) => visitRow(v, true)).join("") ||
    empty("No matching bookings.")
  );
}
function staffPage() {
  const q = board(),
    list = state.visits,
    desk = role() === "receptionist";
  const serving = list.find((v) => v.status === "Serving"),
    waiting = q.line.map((t) =>
      list.find((v) => v.token === t && v.day === today()),
    );
  const skipped = list.filter((v) => v.status === "Skipped");
  const controls = box(
    "<h2>Consultation</h2>" +
      (serving
        ? '<div class="panel feature"><b>' +
          serving.token +
          "</b>" +
          esc(serving.name) +
          "</div>" +
          row(
            button(
              "complete:" + serving.ref,
              "Complete visit",
              "primary",
              q.paused,
            ),
            button("skip:" + serving.ref, "Skip", "secondary", q.paused),
          )
        : "<p>" +
          (waiting.length
            ? "Next in line · " + waiting[0].token
            : "No patient has been called.") +
          "</p>" +
          button(
            "call:" + (waiting[0]?.ref || ""),
            "Call next",
            "primary",
            q.paused || !waiting.length || !q.open,
          )) +
      button(
        q.paused ? "resume" : "pause",
        q.paused ? "Resume service" : "Pause service",
        "soft",
      ) +
      '<div class="delay"><label>Clinic delay<select id="delay">' +
      [0, 10, 15, 30, 45, 60]
        .map((n) =>
          option(n, n ? n + " min" : "None", (selectedDelay ?? q.delay) === n),
        )
        .join("") +
      "</select></label>" +
      button("delay", "Apply", "secondary") +
      "</div>" +
      waitNote(),
  );
  const person = (v, hold = false) =>
    '<div class="record row"><div><strong>' +
    v.token +
    "</strong> · " +
    esc(v.name) +
    "</div>" +
    button(
      (hold ? "restore:" : "skip:") + v.ref,
      hold ? "Rejoin" : "Skip",
      "soft",
      q.paused,
    ) +
    "</div>";
  const queue = box(
    "<h2>Waiting list</h2><div>" +
      (waiting.map((v) => person(v)).join("") ||
        empty("No patients waiting.")) +
      "</div>" +
      (skipped.length
        ? "<h3>Skipped</h3><div>" +
          skipped.map((v) => person(v, true)).join("") +
          "</div>"
        : ""),
  );
  const arrivals = desk
    ? box(
        '<h2>Scheduled arrivals</h2><input id="filter" type="search" aria-label="Find booking" placeholder="Search by reference, mobile or name" value="' +
          esc(filter) +
          '"><div id="bookings">' +
          scheduled() +
          "</div>",
      )
    : "";
  const done = list.filter(
    (v) => ["Completed", "Cancelled"].includes(v.status) && v.day === today(),
  );
  return (
    heading(
      desk ? "Reception desk" : "Doctor dashboard",
      dateText(today()) +
        " · " +
        q.now +
        " PKT · " +
        (q.paused
          ? "Paused"
          : q.open
            ? "In session"
            : "Outside consultation hours"),
      desk
        ? button("walk", "Add walk-in", "secondary", !q.open) +
            button("book", "Book for patient")
        : button("queue", "View public queue", "secondary"),
      "CareQ · " + role(),
    ) +
    strip(
      panel("Now serving", q.current || "—", true),
      panel("Waiting", q.line.length),
      panel("Completed", done.filter((v) => v.status === "Completed").length),
    ) +
    split(
      arrivals +
        queue +
        (done.length
          ? box(
              "<h2>Today’s history</h2><div>" +
                done.map((v) => visitRow(v, true)).join("") +
                "</div>",
            )
          : ""),
      controls + times(),
    )
  );
}
function clinicPage() {
  const w = "https://www.westridgehealthcare.com/";
  const maps = "https://www.google.com/maps/search/?api=1&query=";
  const venues = [
    [
      "Westridge Medical Healthcare",
      "Street 7, Muhalla Kashmirian, Main GT Road, near Chourh Chowk, Chour Harpal",
      "General practice · Daily, 10 AM to 3 PM and 6 PM to midnight.",
      "J264+2C Rawalpindi",
      w + "contact",
    ],
    [
      "Umer Clinic",
      "Inside Bright Star Clinic, N, W 342 Saidpur Road, Block E, Scheme 1",
      "Family medicine and general practice. Check the provider listing for current hours.",
      "Umer Clinic Bright Star Clinic Saidpur Road Rawalpindi",
      "https://oladoc.com/pakistan/rawalpindi/dr/general-physician/asad-ur-rehman-gp/2415382",
    ],
    [
      "Rehman Family Clinic",
      "Hill View Point, Adyala Road, Ali Town, Munawar Colony",
      "Family medicine and general practice. Confirm consultation hours directly.",
      "Rehman Family Clinic Hill View Point Adyala Road Rawalpindi",
      "https://oladoc.com/pakistan/rawalpindi/h/rehman-family-clinic/14718",
    ],
  ];
  const directory = venues
    .map(([name, address, detail, query, source], i) =>
      box(
        '<div class="titleline">' +
          tile("building") +
          "<h2>" +
          name +
          "</h2></div><p>" +
          address +
          ", Rawalpindi</p><p>" +
          detail +
          "</p>" +
          (i === 0
            ? "<p>Public contact · +92 321 7295474<br>Maps Plus Code · J264+2C Rawalpindi</p>"
            : "") +
          row(
            external(
              maps + encodeURIComponent(query),
              svg("pin") + "Google Maps",
              "btn secondary",
            ),
            external(source, i ? "View listing" : "Clinic website"),
          ),
      ),
    )
    .join("");
  return (
    heading(
      "Clinic information",
      "Rawalpindi, Punjab · Pakistan",
      button("book", "Book a teaching visit"),
    ) +
    split(
      box(
        '<div class="venue"><h2>CareQ teaching clinic</h2><p>Our appointments are for one general physician in an academic simulation. They stay in CareQ. For a real visit, contact a clinic directly.</p></div>' +
          "<h3>Local reference directory</h3><p>Independent facilities for location research only. CareQ has no affiliation or booking connection with these providers. Confirm details before travel.</p>",
      ) + directory,
      box(
        "<h2>Teaching clinic hours</h2>" +
          section(
            "clock",
            "Daily · PKT",
            "10:00 AM – 3:00 PM<br>6:00 PM – midnight",
          ) +
          section(
            "scope",
            "Routine consultations",
            "Walk-ins and appointments join the same queue at check-in. We do not offer emergency care.",
          ),
      ) +
        box(
          '<h2>Westridge location</h2><div class="mapFallback" id="map">' +
            svg("pin") +
            '<strong>Main GT Road, Rawalpindi</strong><p class="mini">Load Google Maps to view the reference location. This connects to Google.</p>' +
            button("map", "Load map", "secondary") +
            "</div>" +
            external(
              maps + encodeURIComponent(venues[0][3]),
              "Open location in Google Maps",
            ) +
            external(w + "gallery", "View the clinic’s own photo gallery"),
        ),
    )
  );
}
let selectedDelay = null;
document.addEventListener("change", (event) => {
  if (event.target.id === "delay") selectedDelay = Number(event.target.value);
});
function render() {
  const active = document.activeElement;
  const keep =
    active?.id === "filter"
      ? { start: active.selectionStart, end: active.selectionEnd }
      : null;

  const page =
    view === "clinic"
      ? clinicPage()
      : view === "queue"
        ? queuePage()
        : view === "tracking" && state.tracked
          ? heading(
              "Visit status",
              dateText(today()) + " · Updated every 4 seconds",
              button("track", "Track another", "secondary"),
            ) +
            split(
              box(
                "<h2>Your visit</h2>" +
                  statusPanel(state.tracked) +
                  link("queue", "See the full queue"),
              ),
              liveCard(),
            )
          : role() === "patient"
            ? patientPage()
            : role()
              ? staffPage()
              : queuePage();
  $("workspace").innerHTML = '<div class="wrap">' + page + "</div>";
  if (keep && $("filter")) {
    $("filter").focus({ preventScroll: true });
    $("filter").setSelectionRange(keep.start, keep.end);
  }
}
function how() {
  show(
    "How it works",
    "info",
    section(
      "calendar",
      "Reserve a window",
      "Register as a patient and choose an arrival time. You can reschedule or cancel until check-in.",
    ) +
      section(
        "ticket",
        "Check in at the desk",
        "Bring the reference on the visit date. Reception also admits walk-ins. Late arrivals join at the end of the line.",
      ) +
      section(
        "signal",
        "Follow your token",
        "See who is being served, people ahead and an estimated wait. Missed your call? Ask reception to rejoin.",
      ) +
      button("book", "Book appointment"),
  );
}
document.addEventListener("input", (e) => {
  if (e.target.id === "filter") {
    filter = e.target.value;
    $("bookings").innerHTML = scheduled();
  }
});
dialog.addEventListener("click", (e) => {
  if (e.target === dialog && !busy) dialog.close();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menus();
});
document.addEventListener("click", async (e) => {
  const target = e.target.closest("[data-act]");
  if (!target) {
    menus();
    return;
  }
  e.preventDefault();
  const [action, arg] = target.dataset.act.split(":");
  if (busy) return;
  if (action === "menu") return menus($("roles").hidden ? "menu" : "");
  if (action === "mobile")
    return menus($("navigation").classList.contains("open") ? "" : "mobile");
  menus();
  if (!state) return toast("Waiting for the CareQ server. Try again shortly.");
  try {
    switch (action) {
      case "home":
      case "dashboard":
      case "queue":
      case "clinic":
        return go(action);
      case "login":
        return auth(Number(arg));
      case "signup":
      case "patientLogin":
        return auth(0, action === "signup", arg === "1");
      case "logout":
        filter = "";
        await write("logout", {}, () => go("home"));
        return;
      case "close":
        return dialog.close();
      case "book":
      case "walk":
        await booking(null, action === "walk");
        return;
      case "move":
        await booking(find(arg));
        return;
      case "cancel":
      case "checkin":
      case "complete":
      case "skip":
      case "restore":
        return confirmVisit(action, arg);
      case "pause":
      case "resume":
      case "call":
      case "delay":
        await write(
          action,
          action === "delay"
            ? { minutes: Number($("delay").value) }
            : { ref: arg || "" },
          () => toast("Queue updated."),
        );
        return;
      case "track":
        return lookup();
      case "how":
        return how();
      case "map":
        $("map").outerHTML =
          '<iframe class="maps" title="Westridge location on Google Maps" loading="lazy" src="https://www.google.com/maps?output=embed&amp;q=J264%2B2C+Rawalpindi"></iframe>';
        return;
      case "about":
        return show(
          "About CareQ",
          "info",
          "<p>Software Engineering PBL · BSCS 25-C<br>National University of Technology</p><p>CareQ coordinates arrival windows, check-ins and one daily queue. This is an independent student project for fictional patient records.</p>" +
            button("clinic", "View clinic information"),
        );
    }
  } catch (err) {
    toast(err.message);
  }
});
refresh();
setInterval(refresh, 4000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) refresh();
});

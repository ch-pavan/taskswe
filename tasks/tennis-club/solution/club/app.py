"""The booking app of the tennis club: Flask, with everything stored in data/club.db."""
import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

DATA = Path(__file__).parent / "data"
MANAGER, MANAGER_PASSWORD = "manager", "clubhouse"
HOURS, COURTS = range(8, 22), (1, 2, 3)
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS members (id INTEGER PRIMARY KEY, name TEXT NOT NULL, user TEXT NOT NULL UNIQUE, password TEXT NOT NULL, junior INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS bookings (id INTEGER PRIMARY KEY, member INTEGER NOT NULL REFERENCES members, start TEXT NOT NULL, court INTEGER NOT NULL, price INTEGER NOT NULL, UNIQUE (start, court));
CREATE TABLE IF NOT EXISTS weekly (id INTEGER PRIMARY KEY, title TEXT NOT NULL, court INTEGER NOT NULL, weekday INTEGER NOT NULL, hour INTEGER NOT NULL, first TEXT NOT NULL, last TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS taken (weekly INTEGER NOT NULL REFERENCES weekly ON DELETE CASCADE, start TEXT NOT NULL, court INTEGER NOT NULL, UNIQUE (start, court));
CREATE TABLE IF NOT EXISTS waiting (id INTEGER PRIMARY KEY, member INTEGER NOT NULL REFERENCES members, start TEXT NOT NULL, court INTEGER NOT NULL, guest INTEGER NOT NULL, UNIQUE (member, start, court));
CREATE TABLE IF NOT EXISTS late (id INTEGER PRIMARY KEY, member INTEGER NOT NULL REFERENCES members, start TEXT NOT NULL, court INTEGER NOT NULL, price INTEGER NOT NULL);
"""  # a start looks like 2026-06-03T09, prices are in cents

app = Flask(__name__)


# ---------- time and storage ----------

def now():
    fixed = os.environ.get("CLUB_NOW")
    return datetime.fromisoformat(fixed) if fixed else datetime.now()


def moment(start):
    return datetime.strptime(start, "%Y-%m-%dT%H")


def slot(day, hour):
    return f"{day}T{hour:02}"


def current():
    """starts up to this one have begun"""
    return now().strftime("%Y-%m-%dT%H")


def connect():
    db = sqlite3.connect(DATA / "club.db", timeout=20, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA synchronous = FULL")
    return db


def prepare():
    DATA.mkdir(exist_ok=True)
    db = connect()
    db.executescript(SCHEMA)
    for name, value in (("day", "1200"), ("evening", "1600"), ("guest", "400"), ("key", secrets.token_hex(32)), ("password", generate_password_hash(MANAGER_PASSWORD))):
        db.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (name, value))
    app.secret_key = db.execute("SELECT value FROM settings WHERE name = 'key'").fetchone()[0]
    db.close()


@app.before_request
def begin():
    g.db = connect()
    if request.method == "POST":  # one change at a time, all of it or nothing
        g.db.execute("BEGIN IMMEDIATE")
    who = session.get("who")
    g.manager = who == 0
    g.member = one("SELECT * FROM members WHERE id = ?", who) if who else None


@app.teardown_request
def finish(error):
    db = g.pop("db", None)
    if db:
        if db.in_transaction:
            db.execute("ROLLBACK" if error else "COMMIT")
        db.close()


def rows(sql, *values):
    return g.db.execute(sql, values).fetchall()


def one(sql, *values):
    return g.db.execute(sql, values).fetchone()


def setting(name):
    return one("SELECT value FROM settings WHERE name = ?", name)[0]


# ---------- the rules ----------

class No(Exception):
    """something isn't possible, and why"""


def check_time(member, start):
    """the rules that count for booking and for waiting"""
    when = moment(start)
    if when.hour not in HOURS:
        raise No("The club is closed then.")
    if start <= current():
        raise No("This hour has already started.")
    if when.date() > now().date() + timedelta(days=14):
        raise No("You can only book up to 14 days ahead.")
    if member["junior"] and when.hour >= 18 and when.weekday() < 5:
        raise No("Juniors can't have an hour from 18:00 on from Monday to Friday.")


def check_booking(member, start):
    check_time(member, start)
    mine = [b["start"] for b in rows("SELECT start FROM bookings WHERE member = ? AND start > ?", member["id"], current())]
    if len(mine) >= 2:
        raise No("You already have two bookings.")
    if start in mine:
        raise No("You already have a booking at this hour.")


def price(member, start, guest):
    when = moment(start)
    cents = int(setting("evening" if when.hour >= 17 or when.weekday() >= 5 else "day"))
    if member["junior"]:
        cents = (cents + 1) // 2
    return cents + (int(setting("guest")) if guest else 0)


def is_free(start, court):
    return not one("SELECT 1 FROM bookings WHERE start = ? AND court = ?", start, court) and not one("SELECT 1 FROM taken WHERE start = ? AND court = ?", start, court)


def book(member, start, court, guest):
    if not is_free(start, court):
        raise No("Somebody else already has this hour.")
    check_booking(member, start)
    g.db.execute("INSERT INTO bookings (member, start, court, price) VALUES (?, ?, ?, ?)", (member["id"], start, court, price(member, start, guest)))
    g.db.execute("DELETE FROM waiting WHERE member = ? AND start = ? AND court = ?", (member["id"], start, court))


def give_away(start, court):
    """The hour is free again: the first one on the list who can have it gets it."""
    for w in rows("SELECT * FROM waiting WHERE start = ? AND court = ? ORDER BY id", start, court):
        try:
            book(one("SELECT * FROM members WHERE id = ?", w["member"]), start, court, w["guest"])
            return True
        except No:
            pass
    return False


def cancel(booking):
    if booking["start"] <= current():
        raise No("This hour has already started.")
    g.db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
    taken = give_away(booking["start"], booking["court"])
    if not g.manager and not taken and moment(booking["start"]) - now() < timedelta(hours=24):
        g.db.execute("INSERT INTO late (member, start, court, price) VALUES (?, ?, ?, ?)", (booking["member"], booking["start"], booking["court"], (booking["price"] + 1) // 2))
        return "Your booking is cancelled. You pay half the price, because it's less than 24 hours until the start."
    return "The booking is cancelled."


# ---------- helpers for the pages ----------

def needs(kind):
    def wrap(page):
        @wraps(page)
        def inner(*args, **kw):
            if not (g.member or g.manager):
                return redirect(url_for("login"))
            if kind == "manager" and not g.manager or kind == "member" and not g.member:
                return "This page isn't for you.", 403
            return page(*args, **kw)
        return inner
    return wrap


def day_of(text):
    try:
        return date.fromisoformat(text or "").isoformat()
    except ValueError:
        return now().date().isoformat()


def money(cents):
    return f"{cents // 100}.{cents % 100:02}"


def cents(text, what):
    try:
        whole, _, rest = text.strip().replace(",", ".").partition(".")
        if not (whole.isascii() and whole.isdigit() and len(rest) <= 2 and (rest.isascii() and rest.isdigit() or not rest)):
            raise ValueError
        return int(whole) * 100 + int(rest.ljust(2, "0"))
    except ValueError:
        raise No(f"The {what} has to be an amount like 12.00.")


def form(name):
    return request.form.get(name, "").strip()


@app.errorhandler(No)
def not_possible(reason):
    if g.db.in_transaction:
        g.db.execute("ROLLBACK")
    flash(str(reason))
    return redirect(request.form.get("back") if request.form.get("back", "").startswith("/") and not request.form["back"].startswith("//") else url_for("plan"))


app.jinja_env.globals.update(money=money, clock=lambda hour: f"{hour:02}:00", split=lambda start: (start[:10], start[11:] + ":00"), g=g)


@app.after_request
def not_stored(response):
    response.headers["Cache-Control"] = "no-store"
    return response


# ---------- pages for everybody ----------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user, password = form("user"), request.form.get("password", "")
        member = one("SELECT * FROM members WHERE user = ?", user)
        if user == MANAGER and check_password_hash(setting("password"), password):
            session["who"] = 0
        elif member and check_password_hash(member["password"], password):
            session["who"] = member["id"]
        else:
            flash("The user name or the password is wrong.")
            return redirect(url_for("login"))
        return redirect(url_for("plan"))
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
@needs("anybody")
def plan():
    day = day_of(request.args.get("day"))
    names = {m["id"]: m["name"] for m in rows("SELECT id, name FROM members")} if g.manager else {}
    booked = {(b["start"], b["court"]): b for b in rows("SELECT * FROM bookings WHERE start LIKE ?", day + "T%")}
    weekly = {(t["start"], t["court"]): t for t in rows("SELECT taken.*, title FROM taken JOIN weekly ON weekly.id = weekly WHERE start LIKE ?", day + "T%")}
    waits = {(w["start"], w["court"]) for w in rows("SELECT * FROM waiting WHERE member = ?", g.member["id"])} if g.member else set()
    table = []
    for hour in HOURS:
        start, cells = slot(day, hour), []
        for court in COURTS:
            b, t = booked.get((start, court)), weekly.get((start, court))
            ahead, mine = start > current(), b and g.member and b["member"] == g.member["id"]
            cell = dict(court=court, text=t["title"] if t else "Free" if not b else names[b["member"]] if g.manager else "Mine" if mine else "Taken", buttons=[], booking=None)
            if ahead and b and (g.manager or mine):
                cell.update(buttons=["Cancel"], booking=b["id"])
            elif ahead and t and g.manager:
                cell["buttons"] = ["Skip"]
            elif ahead and g.member:
                cell["buttons"] = ["Leave"] if (start, court) in waits else ["Wait"] if b or t else []
                if not b and not t and possible(check_booking, start):
                    cell["buttons"].insert(0, "Book")
                if "Wait" in cell["buttons"] and not possible(check_time, start):
                    cell["buttons"].remove("Wait")
            cells.append(cell)
        table.append((hour, start, cells))
    return render_template("plan.html", day=day, table=table)


def possible(check, start):
    try:
        check(g.member, start)
        return True
    except No:
        return False


@app.post("/plan")
@needs("anybody")
def change_plan():
    start, court, action = form("start"), int(form("court")), form("action")
    moment(start)
    if court not in COURTS:
        raise No("There's no such court.")
    if action == "Skip" and g.manager:
        t = one("SELECT * FROM taken WHERE start = ? AND court = ?", start, court)
        if not t or start <= current():
            raise No("This can't be skipped any more.")
        g.db.execute("DELETE FROM taken WHERE start = ? AND court = ?", (start, court))
        give_away(start, court)
        flash("Skipped.")
    elif action == "Book" and g.member:
        book(g.member, start, court, bool(form("guest")))
        flash("The court is yours.")
    elif action == "Wait" and g.member:
        check_time(g.member, start)
        if is_free(start, court):
            raise No("This hour is free now.")
        if one("SELECT 1 FROM bookings WHERE start = ? AND court = ? AND member = ?", start, court, g.member["id"]):
            raise No("This hour is yours already.")
        g.db.execute("INSERT OR IGNORE INTO waiting (member, start, court, guest) VALUES (?, ?, ?, ?)", (g.member["id"], start, court, bool(form("guest"))))
        flash("You're on the waiting list.")
    elif action == "Leave" and g.member:
        g.db.execute("DELETE FROM waiting WHERE member = ? AND start = ? AND court = ?", (g.member["id"], start, court))
        flash("You're no longer on the waiting list.")
    return redirect(url_for("plan", day=start[:10]))


@app.post("/cancel")
@needs("anybody")
def cancel_booking():
    b = one("SELECT * FROM bookings WHERE id = ?", form("booking"))
    if not b or not g.manager and b["member"] != g.member["id"]:
        raise No("This booking doesn't exist any more.")
    flash(cancel(b))
    return redirect(form("back") if form("back").startswith("/") and not form("back").startswith("//") else url_for("plan"))


@app.get("/bookings")
@needs("member")
def bookings():
    return render_template("bookings.html", bookings=rows("SELECT * FROM bookings WHERE member = ? AND start > ? ORDER BY start", g.member["id"], current()))


@app.get("/bill")
@needs("anybody")
def bill():
    month = request.args.get("month") or now().strftime("%Y-%m")
    members = rows("SELECT id, name FROM members ORDER BY name") if g.manager else []
    member = request.args.get("member", type=int) or (members[0]["id"] if members else 0) if g.manager else g.member["id"]
    lines = rows("SELECT start, court, price FROM bookings WHERE member = ? AND start <= ? AND substr(start, 1, 7) = ? UNION ALL SELECT start, court, price FROM late WHERE member = ? AND substr(start, 1, 7) = ? ORDER BY start",
                 member, current(), month, member, month)
    return render_template("bill.html", month=month, members=members, chosen=member, lines=lines, total=sum(line["price"] for line in lines))


# ---------- pages for the manager ----------

@app.route("/members", methods=["GET", "POST"])
@needs("manager")
def members():
    if request.method == "POST":
        name, user, password, kind = request.form.get("name", ""), form("user"), request.form.get("password", ""), form("kind")
        if not name.strip() or not user or not password or kind not in ("Adult", "Junior"):
            raise No("A member needs a name, a user name and a password.")
        if user == MANAGER or one("SELECT 1 FROM members WHERE user = ?", user):
            raise No("This user name exists already.")
        g.db.execute("INSERT INTO members (name, user, password, junior) VALUES (?, ?, ?, ?)", (name, user, generate_password_hash(password), kind == "Junior"))
        return redirect(url_for("members"))
    return render_template("members.html", members=rows("SELECT * FROM members ORDER BY name"))


def dates(weekday, first, last):
    d, end = date.fromisoformat(first), date.fromisoformat(last)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    while d <= end:
        yield d.isoformat()
        d += timedelta(days=7)


@app.route("/weekly", methods=["GET", "POST"])
@needs("manager")
def weekly():
    if request.method == "POST":
        title, court, weekday, hour = request.form.get("title", ""), int(form("court")), WEEKDAYS.index(form("weekday")), int(form("hour")[:2])
        try:
            first, last = date.fromisoformat(form("first")).isoformat(), date.fromisoformat(form("last")).isoformat()
        except ValueError:
            raise No("A weekly booking needs a first and a last day.")
        if not title.strip():
            raise No("A weekly booking needs a title.")
        if last < first:
            raise No("The last day is before the first one.")
        if date.fromisoformat(last) - date.fromisoformat(first) > timedelta(days=3660):
            raise No("That's more than ten years.")
        starts = [slot(d, hour) for d in dates(weekday, first, last)]
        for start in starts:
            other = one("SELECT title FROM taken JOIN weekly ON weekly.id = weekly WHERE start = ? AND taken.court = ?", start, court)
            if other:
                raise No(f"{other['title']} is on this court at this hour on {start[:10]}.")
        new = g.db.execute("INSERT INTO weekly (title, court, weekday, hour, first, last) VALUES (?, ?, ?, ?, ?, ?)", (title, court, weekday, hour, first, last)).lastrowid
        for start in starts:
            g.db.execute("INSERT INTO taken VALUES (?, ?, ?)", (new, start, court))
            if start > current():
                g.db.execute("DELETE FROM bookings WHERE start = ? AND court = ?", (start, court))
        return redirect(url_for("weekly"))
    return render_template("weekly.html", weekly=rows("SELECT * FROM weekly ORDER BY weekday, hour, court, first"), weekdays=WEEKDAYS, hours=HOURS, courts=COURTS)


@app.post("/weekly/delete")
@needs("manager")
def delete_weekly():
    coming = rows("SELECT start, court FROM taken WHERE weekly = ? AND start > ? ORDER BY start", form("id"), current())
    g.db.execute("DELETE FROM weekly WHERE id = ?", (form("id"),))
    for t in coming:
        give_away(t["start"], t["court"])
    return redirect(url_for("weekly"))


@app.route("/prices", methods=["GET", "POST"])
@needs("manager")
def prices():
    if request.method == "POST":
        for name in ("day", "evening", "guest"):
            g.db.execute("UPDATE settings SET value = ? WHERE name = ?", (cents(form(name), f"{name} price"), name))
        flash("Saved.")
        return redirect(url_for("prices"))
    return render_template("prices.html", prices={name: int(setting(name)) for name in ("day", "evening", "guest")})


if __name__ == "__main__":
    prepare()
    app.run(host="0.0.0.0", port=8000, threaded=True)

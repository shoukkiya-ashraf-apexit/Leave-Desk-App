"""Leave application demo: employees raise requests, supervisors decide them.

Run with `python app.py`, then open http://127.0.0.1:5000
"""
import os
import secrets
import sqlite3
import sys
import threading
import webbrowser
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

HOST, PORT = "127.0.0.1", 5000

# Working days allowed per calendar year. None means no limit.
LEAVE_TYPES = {"Annual": 20, "Sick": 10, "Personal": 5, "Unpaid": None}
BACKDATED_TYPES = {"Sick"}  # may be raised after the fact
STATUSES = ("Pending", "Approved", "Rejected", "Cancelled")
MAX_TEXT = 500

SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('employee', 'supervisor')),
    supervisor_id INTEGER REFERENCES users(id),
    password_hash TEXT NOT NULL
);
CREATE TABLE leave_requests (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    leave_type TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    days INTEGER NOT NULL,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending', 'Approved', 'Rejected', 'Cancelled')),
    created_at TEXT NOT NULL,
    decided_by INTEGER REFERENCES users(id),
    decided_at TEXT,
    comment TEXT NOT NULL DEFAULT ''
);
"""


# ---------- helpers ----------

def now():
    return datetime.now().isoformat(timespec="seconds")


def working_days(start, end):
    """Monday-Friday days from start to end, inclusive."""
    return sum((start + timedelta(n)).weekday() < 5
               for n in range((end - start).days + 1))


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def balances(db, user_id, year):
    rows = db.execute(
        """SELECT leave_type, status, SUM(days) AS days FROM leave_requests
           WHERE user_id = ? AND substr(start_date, 1, 4) = ?
             AND status IN ('Pending', 'Approved')
           GROUP BY leave_type, status""", (user_id, str(year)))
    used = {(r["leave_type"], r["status"]): r["days"] for r in rows}
    result = []
    for name, total in LEAVE_TYPES.items():
        approved = used.get((name, "Approved"), 0)
        pending = used.get((name, "Pending"), 0)
        result.append({
            "type": name, "total": total, "approved": approved, "pending": pending,
            "left": None if total is None else total - approved - pending,
        })
    return result


def validate_request(db, user_id, form):
    """Return (values, errors) for a submitted leave form."""
    errors = []
    leave_type = form.get("leave_type", "")
    reason = form.get("reason", "").strip()
    if leave_type not in LEAVE_TYPES:
        errors.append("Choose a leave type.")
    if not reason:
        errors.append("Enter a reason.")
    elif len(reason) > MAX_TEXT:
        errors.append(f"Keep the reason under {MAX_TEXT} characters.")
    try:
        start = date.fromisoformat(form.get("start_date", ""))
        end = date.fromisoformat(form.get("end_date", ""))
    except ValueError:
        return None, errors + ["Enter a valid start and end date."]

    today = date.today()
    if end < start:
        return None, errors + ["The end date can't be before the start date."]
    if start.year not in (today.year, today.year + 1) or end.year > today.year + 1:
        return None, errors + ["Leave can only be raised for this year or next year."]
    if start.year != end.year:
        return None, errors + ["Balances reset each year, so raise one request "
                               "per calendar year."]
    if start < today and leave_type not in BACKDATED_TYPES:
        errors.append("Only sick leave can start in the past.")
    days = working_days(start, end)
    if days == 0:
        errors.append("Those dates contain no working days.")
    if errors:
        return None, errors

    clash = db.execute(
        """SELECT 1 FROM leave_requests
           WHERE user_id = ? AND status IN ('Pending', 'Approved')
             AND start_date <= ? AND end_date >= ?""",
        (user_id, end.isoformat(), start.isoformat())).fetchone()
    if clash:
        errors.append("You already have a request covering some of those dates.")
    left = next(b["left"] for b in balances(db, user_id, start.year)
                if b["type"] == leave_type)
    if left is not None and days > left:
        errors.append(f"That needs {days} days, but you have {left} days of "
                      f"{leave_type.lower()} leave left for {start.year}.")
    if errors:
        return None, errors
    return (user_id, leave_type, start.isoformat(), end.isoformat(), days,
            reason, now()), []


# ---------- database setup ----------

def seed(db):
    """Demo users and a few requests, dated relative to today."""
    people = [  # id, username, name, role, supervisor_id, password
        (1, "sara", "Sara Khan", "supervisor", None, "super123"),
        (2, "david", "David Lee", "supervisor", None, "super123"),
        (3, "aisha", "Aisha Patel", "employee", 1, "emp123"),
        (4, "ben", "Ben Carter", "employee", 1, "emp123"),
        (5, "chloe", "Chloe Martin", "employee", 2, "emp123"),
    ]
    db.executemany(
        "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)",
        [(*p[:5], generate_password_hash(p[5])) for p in people])

    monday = date.today() + timedelta(7 - date.today().weekday())

    def add(user, kind, week, length, reason, status, boss=None, comment=""):
        start = monday + timedelta(weeks=week)
        end = start + timedelta(length - 1)
        if start.year != end.year:  # requests never span two years
            start = date(end.year, 1, 1)
        db.execute(
            """INSERT INTO leave_requests (user_id, leave_type, start_date, end_date,
                 days, reason, status, created_at, decided_by, decided_at, comment)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (user, kind, start.isoformat(), end.isoformat(),
             working_days(start, end), reason, status, now(), boss,
             now() if boss else None, comment))

    add(3, "Annual", 2, 5, "Family holiday", "Pending")
    add(3, "Sick", -3, 2, "Flu", "Approved", 1, "Hope you feel better.")
    add(4, "Personal", 1, 1, "Moving house", "Pending")
    add(4, "Annual", 4, 5, "Trip abroad", "Rejected", 1, "Clashes with the release week.")
    add(5, "Annual", 3, 3, "Long weekend", "Pending")


def init_db(path):
    db = connect(path)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'users'").fetchone():
            db.executescript(SCHEMA)
            seed(db)
            db.commit()
    finally:
        db.close()


def load_secret_key(folder):
    """Keep one random key per install so logins survive a restart."""
    path = os.path.join(folder, "secret_key")
    if not os.path.exists(path):
        with open(path, "w", encoding="ascii") as f:
            f.write(secrets.token_hex(32))
    with open(path, encoding="ascii") as f:
        return f.read()


# ---------- application ----------

def create_app(db_path=None):
    app = Flask(__name__)
    os.makedirs(app.instance_path, exist_ok=True)
    app.config.update(
        SECRET_KEY=load_secret_key(app.instance_path),
        DATABASE=db_path or os.path.join(app.instance_path, "leave.db"),
        SESSION_COOKIE_SAMESITE="Lax",
    )
    init_db(app.config["DATABASE"])

    def get_db():
        if "db" not in g:
            g.db = connect(app.config["DATABASE"])
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.before_request
    def load_user_and_check_csrf():
        g.user = None
        if "user_id" in session:
            g.user = get_db().execute("SELECT * FROM users WHERE id = ?",
                                      (session["user_id"],)).fetchone()
        session.setdefault("csrf", secrets.token_hex(16))
        if request.method == "POST" and not secrets.compare_digest(
                request.form.get("csrf", "").encode(), session["csrf"].encode()):
            abort(400, "This form has expired. Go back, refresh the page and try again.")

    @app.template_filter("nice_date")
    def nice_date(value):
        d = datetime.fromisoformat(value)
        return f"{d.day} {d:%b %Y}"

    @app.template_filter("initials")
    def initials(name):
        return "".join(part[0] for part in name.split()[:2]).upper()

    @app.context_processor
    def template_globals():
        return {"user": g.get("user"), "max_text": MAX_TEXT}

    def role_required(role):
        def decorator(view):
            @wraps(view)
            def wrapped(*args, **kwargs):
                if g.user is None:
                    return redirect(url_for("login"))
                if g.user["role"] != role:
                    abort(403, f"Only a {role} can open this page.")
                return view(*args, **kwargs)
            return wrapped
        return decorator

    @app.get("/")
    def index():
        if g.user is None:
            return redirect(url_for("login"))
        return redirect(url_for("team" if g.user["role"] == "supervisor" else "my_leave"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            row = get_db().execute(
                "SELECT * FROM users WHERE username = ?",
                (request.form.get("username", "").strip().lower(),)).fetchone()
            if row and check_password_hash(row["password_hash"],
                                           request.form.get("password", "")):
                session.clear()
                session["user_id"] = row["id"]
                return redirect(url_for("index"))
            flash("Wrong username or password.", "error")
        elif g.user is not None:
            return redirect(url_for("index"))
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    # ----- employee -----

    @app.get("/my-leave")
    @role_required("employee")
    def my_leave():
        this_year = date.today().year
        year = this_year + 1 if request.args.get("year") == str(this_year + 1) else this_year
        rows = get_db().execute(
            """SELECT r.*, s.name AS decided_by_name FROM leave_requests r
               LEFT JOIN users s ON s.id = r.decided_by
               WHERE r.user_id = ? ORDER BY r.start_date DESC, r.id DESC""",
            (g.user["id"],)).fetchall()
        return render_template("my_leave.html", requests=rows, year=year,
                               years=(this_year, this_year + 1),
                               balances=balances(get_db(), g.user["id"], year))

    @app.route("/my-leave/new", methods=["GET", "POST"])
    @role_required("employee")
    def new_request():
        db = get_db()
        if request.method == "POST":
            # Lock first, so two quick submissions can't both pass the checks.
            db.execute("BEGIN IMMEDIATE")
            values, errors = validate_request(db, g.user["id"], request.form)
            if not errors:
                db.execute(
                    """INSERT INTO leave_requests (user_id, leave_type, start_date,
                         end_date, days, reason, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""", values)
                db.commit()
                flash("Leave request sent to your supervisor.", "success")
                return redirect(url_for("my_leave", year=values[2][:4]))
            db.rollback()
            for error in errors:
                flash(error, "error")
        boss = db.execute("SELECT name FROM users WHERE id = ?",
                          (g.user["supervisor_id"],)).fetchone()
        this_year = date.today().year
        left = {year: {b["type"]: b["left"] for b in balances(db, g.user["id"], year)}
                for year in (this_year, this_year + 1)}
        return render_template("new_request.html", leave_types=LEAVE_TYPES, left=left,
                               form=request.form, supervisor=boss)

    @app.post("/my-leave/<int:request_id>/cancel")
    @role_required("employee")
    def cancel_request(request_id):
        db = get_db()
        changed = db.execute(
            """UPDATE leave_requests SET status = 'Cancelled'
               WHERE id = ? AND user_id = ? AND status = 'Pending'""",
            (request_id, g.user["id"])).rowcount
        db.commit()
        if changed:
            flash("Request cancelled.", "success")
        else:
            flash("Only your own pending requests can be cancelled.", "error")
        return redirect(url_for("my_leave"))

    # ----- supervisor -----

    @app.get("/team")
    @role_required("supervisor")
    def team():
        rows = get_db().execute(
            """SELECT r.*, u.name AS employee, s.name AS decided_by_name
               FROM leave_requests r JOIN users u ON u.id = r.user_id
               LEFT JOIN users s ON s.id = r.decided_by
               WHERE u.supervisor_id = ? ORDER BY r.start_date, r.id""",
            (g.user["id"],)).fetchall()
        today = date.today().isoformat()
        pending = []
        for r in rows:
            if r["status"] == "Pending":
                year = r["start_date"][:4]
                balance = next(b for b in balances(get_db(), r["user_id"], year)
                               if b["type"] == r["leave_type"])
                pending.append({**dict(r), "left": balance["left"], "year": year})
        approved = [r for r in rows if r["status"] == "Approved"]
        stats = [
            ("Waiting for you", "inbox", len(pending)),
            ("On leave today", "users", len({r["user_id"] for r in approved
                                             if r["start_date"] <= today <= r["end_date"]})),
            ("Upcoming approved", "calendar", sum(r["start_date"] > today for r in approved)),
        ]
        status = request.args.get("status", "")
        history = [r for r in reversed(rows) if status not in STATUSES
                   or r["status"] == status]
        return render_template("team.html", pending=pending, stats=stats,
                               history=history, status=status, statuses=STATUSES)

    @app.post("/team/<int:request_id>/decide")
    @role_required("supervisor")
    def decide(request_id):
        status = {"approve": "Approved", "reject": "Rejected"}.get(
            request.form.get("decision"))
        if status is None:
            abort(400, "Choose approve or reject.")
        comment = request.form.get("comment", "").strip()[:MAX_TEXT]
        if status == "Rejected" and not comment:
            flash("Add a comment to explain why you're rejecting the request.", "error")
            return redirect(url_for("team"))
        db = get_db()
        # The WHERE clause enforces both "my team only" and "decide only once".
        changed = db.execute(
            """UPDATE leave_requests
               SET status = ?, comment = ?, decided_by = ?, decided_at = ?
               WHERE id = ? AND status = 'Pending'
                 AND user_id IN (SELECT id FROM users WHERE supervisor_id = ?)""",
            (status, comment, g.user["id"], now(), request_id, g.user["id"])).rowcount
        db.commit()
        if changed:
            flash(f"Request {status.lower()}.", "success")
        else:
            flash("That request isn't waiting for your decision.", "error")
        return redirect(url_for("team"))

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    def show_error(error):
        return render_template("error.html", error=error), error.code

    return app


if __name__ == "__main__":
    application = create_app()
    if "--no-browser" not in sys.argv:
        threading.Timer(1, webbrowser.open, [f"http://{HOST}:{PORT}"]).start()
    application.run(host=HOST, port=PORT)

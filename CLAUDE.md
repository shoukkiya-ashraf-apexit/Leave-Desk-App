# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Leave Desk is a local leave-request demo: employees raise requests, supervisors decide them. Python, Flask and SQLite, with server-rendered Jinja templates and plain CSS/JS. There is no build step, linter or front-end tooling.

## Commands

Windows paths, run from the project root:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py                # http://127.0.0.1:5000, opens a browser
.venv\Scripts\python app.py --no-browser

.venv\Scripts\python -m unittest discover tests
.venv\Scripts\python -m unittest tests.test_app.LeaveTests.test_bad_password   # one test
```

`run.bat` does the setup and starts the app. The server runs without debug or auto-reload, so restart it after changing Python or templates.

Demo logins: supervisors `sara` (team: aisha, ben) and `david` (team: chloe) use `super123`; employees `aisha`, `ben` and `chloe` use `emp123`.

## Architecture

All server code is in `app.py`. Module-level functions hold the rules, schema and seed data; routes and request hooks are closures inside `create_app(db_path=None)`. Tests pass a temporary `db_path`.

**Data.** `instance/` (git-ignored) holds `leave.db` and `secret_key`, both created on first start. `create_app()` uses `instance/secret_key` even when given another `db_path`. The schema and demo data are created only if the `users` table is missing. There are no migrations: after changing `SCHEMA`, stop the app and delete `instance\leave.db`, which resets all data to the demo set.

**Balances are derived, never stored.** `balances()` sums the `days` of Pending and Approved requests for the year of `start_date`, so pending requests hold balance. This relies on a request never spanning two calendar years, which `validate_request()` and `seed()` both enforce.

**Request lifecycle.** Pending moves to Approved, Rejected or Cancelled, and all three are final. The `WHERE` clauses of the `UPDATE`s in `cancel_request()` and `decide()` enforce ownership, team membership and "still pending" together; `rowcount` tells whether it worked. `new_request()` takes `BEGIN IMMEDIATE` before validating so that two quick submissions can't both pass the balance and overlap checks.

**Access and CSRF.** `@role_required` allows exactly one role; supervisors cannot open employee pages. A `before_request` hook rejects any POST without a matching `csrf` field, so every POST form needs:

```html
<input type="hidden" name="csrf" value="{{ session.csrf }}">
```

**Rules that live in more than one place:**
- `setUpSummary()` in `static/app.js` previews the working-day count, year and balance rules. `validate_request()` is authoritative; keep the two in step. The preview gets its balances from the `left` map built in `new_request()`.
- A new leave type goes in `LEAVE_TYPES` and also needs an icon under the same name in the `icon` macro in `templates/_macros.html`.
- A new status needs changes to `STATUSES`, the `CHECK` in `SCHEMA`, the `badge` macro and its CSS class.
- Demo accounts are in `seed()`, `templates/login.html` and `README.md`.

**Templates.** `base.html` has two layouts: the signed-in shell (sidebar, top bar, `content` block) and a guest layout (`guest` block, overridden by the login page). Error pages can render in either. Shared UI pieces are macros in `_macros.html`.

**Theming.** Colours are CSS variables using `light-dark()` in `static/style.css`; `[data-theme]` on `<html>` overrides the system setting. Use the variables rather than fixed colours so both modes work. `app.js` is loaded in `<head>` without `defer` on purpose, so that the saved theme applies before the page is drawn.

## Business rules

- Dates must fall in the current or next calendar year. Only `BACKDATED_TYPES` (sick leave) may start in the past.
- Weekends are not counted. Public holidays are not handled.
- A request can't overlap the same person's Pending or Approved requests.
- Rejecting requires a comment.

Demo passwords are shown on the login page by design; this is a test project, not meant to be hosted for real use as is.


## README.md

see @README.md fo the project overview.
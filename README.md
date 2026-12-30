# Leave Desk

A small leave application dashboard that runs on your own computer (Python, Flask, SQLite).

## Run

Double-click `run.bat`, or:

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python app.py

The browser opens at http://127.0.0.1:5000. Press Ctrl+C in the terminal to stop.

## Demo accounts

| Role | Username | Password | Team |
|---|---|---|---|
| Supervisor | sara | super123 | Aisha, Ben |
| Supervisor | david | super123 | Chloe |
| Employee | aisha, ben | emp123 | Sara's |
| Employee | chloe | emp123 | David's |

To be logged in as both roles at once, use a private window for the second one.

## Rules

- Employees raise requests, see their balances, and can cancel while a request is pending.
- Supervisors see and decide only their own team's requests. Rejecting needs a comment.
- Yearly allowance: 20 annual, 10 sick, 5 personal, unpaid unlimited (`LEAVE_TYPES` in `app.py`).
- Weekends are not counted. Public holidays are not handled.
- Pending requests hold balance. Overlapping requests are refused.

## Test and reset

    .venv\Scripts\python -m unittest discover tests

Stop the app and delete `instance\leave.db` to go back to the demo data.

This is a test project: the demo passwords are shown on the login page, so don't host it for real use as is.

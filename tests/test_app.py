import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import connect, create_app, working_days  # noqa: E402

# A Monday next June: always inside the dates the app accepts.
YEAR = date.today().year + 1
MONDAY = next(date(YEAR, 6, d) for d in range(1, 8) if date(YEAR, 6, d).weekday() == 0)


class LeaveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "test.db")
        self.app = create_app(self.path)
        db = connect(self.path)
        db.execute("DELETE FROM leave_requests")
        db.commit()
        db.close()

    def post(self, client, url, **data):
        client.get("/login")
        with client.session_transaction() as s:
            data["csrf"] = s["csrf"]
        return client.post(url, data=data, follow_redirects=True)

    def login(self, name):
        client = self.app.test_client()
        password = "super123" if name in ("sara", "david") else "emp123"
        self.assertIn(b"Log out", self.post(client, "/login", username=name,
                                            password=password).data)
        return client

    def apply(self, client, start=MONDAY, length=5, kind="Annual"):
        return self.post(client, "/my-leave/new", leave_type=kind, reason="Rest",
                         start_date=start.isoformat(),
                         end_date=(start + timedelta(length - 1)).isoformat())

    def rows(self):
        db = connect(self.path)
        try:
            return db.execute("SELECT * FROM leave_requests ORDER BY id").fetchall()
        finally:
            db.close()

    def test_working_days_skip_weekends(self):
        self.assertEqual(working_days(MONDAY, MONDAY + timedelta(7)), 6)

    def test_bad_password(self):
        page = self.post(self.app.test_client(), "/login", username="sara", password="x")
        self.assertIn(b"Wrong username or password", page.data)

    def test_apply_then_approve(self):
        aisha, sara = self.login("aisha"), self.login("sara")
        self.assertIn(b"sent to your supervisor", self.apply(aisha).data)
        self.assertIn(b"Aisha Patel", sara.get("/team").data)
        self.post(sara, "/team/1/decide", decision="approve")
        self.assertEqual(self.rows()[0]["status"], "Approved")
        page = aisha.get(f"/my-leave?year={YEAR}").data
        self.assertIn(b"5 approved, 0 pending", page)
        # A decided request can't be changed again by either side.
        self.post(sara, "/team/1/decide", decision="reject", comment="No")
        self.post(aisha, "/my-leave/1/cancel")
        self.assertEqual(self.rows()[0]["status"], "Approved")

    def test_reject_needs_comment(self):
        aisha, sara = self.login("aisha"), self.login("sara")
        self.apply(aisha)
        self.post(sara, "/team/1/decide", decision="reject")
        self.assertEqual(self.rows()[0]["status"], "Pending")
        self.post(sara, "/team/1/decide", decision="reject", comment="Busy week")
        self.assertEqual(self.rows()[0]["status"], "Rejected")
        self.assertIn(b"Busy week", aisha.get("/my-leave").data)

    def test_roles_and_teams_are_separate(self):
        aisha, ben = self.login("aisha"), self.login("ben")
        sara, david = self.login("sara"), self.login("david")
        self.apply(aisha)
        self.assertEqual(self.post(aisha, "/team/1/decide", decision="approve").status_code, 403)
        self.assertEqual(aisha.get("/team").status_code, 403)
        self.assertEqual(sara.get("/my-leave").status_code, 403)
        self.assertNotIn(b"Aisha", david.get("/team").data)
        self.post(david, "/team/1/decide", decision="approve")
        self.post(ben, "/my-leave/1/cancel")
        self.assertEqual(self.rows()[0]["status"], "Pending")
        self.assertEqual(self.app.test_client().get("/team").location, "/login")

    def test_invalid_requests_are_refused(self):
        aisha = self.login("aisha")
        for page, message in [
            (self.apply(aisha, length=0), b"before the start date"),
            (self.apply(aisha, MONDAY + timedelta(5), 2), b"no working days"),
            (self.apply(aisha, length=8, kind="Personal"), b"you have 5 days"),
            (self.apply(aisha, date(YEAR - 1, 12, 31), 5), b"one request"),
            (self.apply(aisha, kind="Nonsense"), b"Choose a leave type"),
        ]:
            self.assertIn(message, page.data)
        self.assertEqual(self.rows(), [])

    def test_overlap_and_cancel(self):
        aisha = self.login("aisha")
        self.apply(aisha)
        self.assertIn(b"already have a request", self.apply(aisha, length=1, kind="Sick").data)
        self.post(aisha, "/my-leave/1/cancel")
        self.assertIn(b"sent to your supervisor", self.apply(aisha).data)

    def test_csrf_is_required(self):
        aisha = self.login("aisha")
        self.assertEqual(aisha.post("/my-leave/new", data={}).status_code, 400)

    def test_user_text_is_escaped(self):
        aisha, sara = self.login("aisha"), self.login("sara")
        self.post(aisha, "/my-leave/new", leave_type="Sick", reason="<script>x</script>",
                  start_date=MONDAY.isoformat(), end_date=MONDAY.isoformat())
        self.assertNotIn(b"<script>", sara.get("/team").data)


if __name__ == "__main__":
    unittest.main()

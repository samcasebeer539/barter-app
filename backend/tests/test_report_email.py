"""Every report emails the support inbox, and a mail failure never fails
the report (report_email.py)."""
import smtplib

import pytest

import report_email


class FakeSMTP:
    sent, fail = [], False

    def __init__(self, host, port, timeout):
        assert (host, port) == ("smtp.gmail.com", 587)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, username, password):
        assert (username, password) == ("support@example.com", "app-password")

    def send_message(self, message):
        if FakeSMTP.fail:
            raise smtplib.SMTPAuthenticationError(535, b"bad password")
        FakeSMTP.sent.append(message)


@pytest.fixture
def mail(monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail = [], False
    monkeypatch.setattr(report_email.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(report_email, "_in_background", lambda fn: fn())  # send right away
    monkeypatch.setenv("SMTP_USERNAME", "support@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "app-password")
    monkeypatch.delenv("REPORTS_TO", raising=False)
    return FakeSMTP


def test_a_report_emails_support(api, user, post, mail):
    user("alice"), user("bob")
    bob = api.get("/dev/user_data", as_="bob")[1]
    from bson import ObjectId
    lamp = post({"_id": ObjectId(bob["_id"])}, "Shady lamp")
    status, _ = api.post("/dev/report", as_="alice", json={"postId": str(lamp), "reason": "scam", "note": "Asked for cash first"})
    assert status == 201
    [message] = mail.sent
    assert message["To"] == "winwin.app.support@gmail.com"
    assert message["Subject"].startswith("Win-Win report: scam")
    body = message.get_content()
    assert "Shady lamp" in body and "Asked for cash first" in body and bob["_id"] in body


def test_reports_to_can_be_changed(api, user, mail, monkeypatch):
    monkeypatch.setenv("REPORTS_TO", "me@example.com")
    user("alice"), user("bob")
    bob = api.get("/dev/user_data", as_="bob")[1]
    api.post("/dev/report", as_="alice", json={"userId": bob["_id"], "reason": "spam"})
    assert mail.sent[0]["To"] == "me@example.com"


def test_a_mail_failure_still_saves_the_report(api, user, mail, caplog):
    import backend
    mail.fail = True
    user("alice"), user("bob")
    bob = api.get("/dev/user_data", as_="bob")[1]
    status, _ = api.post("/dev/report", as_="alice", json={"userId": bob["_id"], "reason": "harassment"})
    assert status == 201
    assert backend.reports_collection.count_documents({}) == 1
    assert "Couldn't email report" in caplog.text


def test_nothing_is_sent_without_mail_settings(api, user, mail, monkeypatch):
    monkeypatch.delenv("SMTP_PASSWORD")
    user("alice"), user("bob")
    bob = api.get("/dev/user_data", as_="bob")[1]
    assert api.post("/dev/report", as_="alice", json={"userId": bob["_id"], "reason": "spam"})[0] == 201
    assert mail.sent == []

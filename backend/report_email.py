"""Emails the support inbox about each new report, so someone sees it
within the 24 hours the Terms promise (Apple guideline 1.2 asks for
timely action on reports).

Sent from the support Gmail account with an app password:
  SMTP_USERNAME  the Gmail address
  SMTP_PASSWORD  its app password (Google account > Security > App passwords)
  REPORTS_TO     where reports go (defaults to the support address)
With no SMTP_USERNAME/SMTP_PASSWORD (local runs, tests) nothing is sent.

Sending happens on a background thread and never fails the report: the
report is already saved, and a mail error is logged (and so reaches Sentry).
"""
import logging
import os
import smtplib
import threading
from email.message import EmailMessage

SUPPORT_EMAIL = "winwin.app.support@gmail.com"
SMTP_HOST, SMTP_PORT, TIMEOUT = "smtp.gmail.com", 587, 20

log = logging.getLogger(__name__)


def _in_background(fn):
    threading.Thread(target=fn, daemon=True).start()


def _send(message):
    username, password = os.environ.get("SMTP_USERNAME"), os.environ.get("SMTP_PASSWORD")
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=TIMEOUT) as smtp:
            smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(message)
    except Exception:
        log.exception("Couldn't email report %s", message["X-Report-Id"])


def email_report(report_id, reason, note, reporter, reported, post=None):
    """Queue an email about a report. reporter/reported are user docs, post
    an optional post doc."""
    username, password = os.environ.get("SMTP_USERNAME"), os.environ.get("SMTP_PASSWORD")
    if not (username and password):
        return False

    def who(u):
        name = f"{u.get('first_name', '')} {u.get('last_name', '')}".strip() or "(no name)"
        return f"{name} <{u.get('email') or 'no email'}> (id {u['_id']})"

    lines = [
        f"Reason: {reason}",
        f"Reported: {who(reported)}",
        f"Reported by: {who(reporter)}",
    ]
    if post:
        lines.append(f"Post: {post.get('post_title') or '(untitled)'} (id {post['_id']})")
    lines += ["", "Note:", note or "(none)", "",
              f"Report id: {report_id}",
              "The Terms say we aim to act within 24 hours: remove the content or suspend the account if it breaks the rules."]

    message = EmailMessage()
    message["Subject"] = f"Win-Win report: {reason} ({who(reported).split(' <')[0]})"
    message["From"] = username
    message["To"] = os.environ.get("REPORTS_TO") or SUPPORT_EMAIL
    message["X-Report-Id"] = str(report_id)
    message.set_content("\n".join(lines))
    _in_background(lambda: _send(message))
    return True

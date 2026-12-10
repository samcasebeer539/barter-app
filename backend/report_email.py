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
import html
import logging
import os
import smtplib
import threading
from email.message import EmailMessage

import admin_links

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
    an optional post doc. With admin links on (admin_links.py), it ends with
    links to review the report and act on it."""
    username, password = os.environ.get("SMTP_USERNAME"), os.environ.get("SMTP_PASSWORD")
    if not (username and password):
        return False

    def who(u):
        name = f"{u.get('first_name', '')} {u.get('last_name', '')}".strip() or "(no name)"
        return f"{name} <{u.get('email') or 'no email'}> (id {u['_id']})"

    reported_name = who(reported).split(" <")[0]
    title = (post or {}).get("post_title") or "(untitled)"
    description = ((post or {}).get("description") or "").strip()
    photo = next((p for p in (post or {}).get("photos") or [] if isinstance(p, str) and p.startswith("https://")), None)
    links = []
    if admin_links.link_for(report_id):
        links.append(("Review the report", admin_links.link_for(report_id)))
        if post:
            links.append((f"Remove “{title}”", admin_links.link_for(report_id, "remove_post")))
        links.append((f"Ban {reported_name}", admin_links.link_for(report_id, "ban")))
        links.append(("Dismiss", admin_links.link_for(report_id, "dismiss")))

    lines = [
        f"Reason: {reason}",
        f"Reported: {who(reported)}",
        f"Reported by: {who(reporter)}",
    ]
    if post:
        lines.append(f"Post: {title} (id {post['_id']})")
        if description:
            lines.append(f"Description: {description}")
    lines += ["", "Note:", note or "(none)", ""]
    for label, url in links:
        lines.append(f"{label}: {url}")
    lines += ["", f"Report id: {report_id}",
              "The Terms say we aim to act within 24 hours: remove the content or suspend the account if it breaks the rules."]

    message = EmailMessage()
    message["Subject"] = f"Win-Win report: {reason} ({reported_name})"
    message["From"] = username
    message["To"] = os.environ.get("REPORTS_TO") or SUPPORT_EMAIL
    message["X-Report-Id"] = str(report_id)
    message.set_content("\n".join(lines))
    message.add_alternative(_html(reason, note, who(reported), who(reporter), post and title, description, photo, links,
                                  report_id), subtype="html")
    _in_background(lambda: _send(message))
    return True


def _html(reason, note, reported, reporter, title, description, photo, links, report_id):
    e = html.escape
    parts = [
        f"<p><strong>Reason:</strong> {e(reason)}<br><strong>Reported:</strong> {e(reported)}"
        f"<br><strong>Reported by:</strong> {e(reporter)}</p>",
    ]
    if title:
        parts.append(f"<p><strong>Post:</strong> {e(title)}</p>")
        if description:
            parts.append(f"<p style=\"white-space:pre-wrap\">{e(description)}</p>")
        if photo:
            parts.append(f'<p><img src="{e(photo)}" alt="" style="max-width:320px;border-radius:8px"></p>')
    parts.append(f"<p><strong>Note:</strong><br><span style=\"white-space:pre-wrap\">{e(note or '(none)')}</span></p>")
    if links:
        parts.append("<p>" + " &nbsp;·&nbsp; ".join(f'<a href="{e(url)}">{e(label)}</a>' for label, url in links) + "</p>"
                     "<p style=\"color:#888\">The links open a page to review and confirm; nothing happens until you press a button.</p>")
    parts.append(f"<p style=\"color:#888\">Report id {e(str(report_id))}. The Terms say we aim to act within 24 hours.</p>")
    return "<html><body>" + "".join(parts) + "</body></html>"

"""Signed links to a report's review page (routes/admin/route.py), put in
each report email (report_email.py).

A link carries the report's id, signed with ADMIN_SECRET: it can't be
guessed, and changing the id breaks the signature. It works for that one
report only and runs out after LINK_DAYS. Opening it only shows the page;
nothing changes until a button on the page is pressed (email apps open
links on their own to scan them).

Settings (Render):
  ADMIN_SECRET  any long random string (render.yaml has Render make one)
  PUBLIC_URL    optional: the server's address for the links. On Render it
                defaults to the service's own (RENDER_EXTERNAL_URL).
Without a secret and an address, report emails go out without links and
the page is off.
"""
import os
from urllib.parse import urlencode

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

LINK_DAYS = 7
_SALT = "win-win-report-review"


def enabled():
    return bool(os.environ.get("ADMIN_SECRET"))


def _signer():
    return URLSafeTimedSerializer(os.environ["ADMIN_SECRET"], salt=_SALT)


def token_for(report_id):
    return _signer().dumps(str(report_id))


def report_id_from(token):
    """The report id a token was made for, or None if it's forged, for
    another server, or older than LINK_DAYS."""
    if not enabled() or not isinstance(token, str) or not token:
        return None
    try:
        return _signer().loads(token, max_age=LINK_DAYS * 24 * 3600)
    except (BadSignature, SignatureExpired):
        return None


def link_for(report_id, action=None):
    """The review page's address, or None when links are off. action
    (remove_post, ban, dismiss) opens it at that action's button."""
    base = (os.environ.get("PUBLIC_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")
    if not (enabled() and base):
        return None
    query = {"t": token_for(report_id)}
    if action:
        query["do"] = action
    return f"{base}/admin/report?{urlencode(query)}"

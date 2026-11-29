"""Error reporting with Sentry: unexpected server errors are sent to your
Sentry project, so you hear about them before users tell you.

Off unless SENTRY_DSN is set (the tests and local runs send nothing).
What's sent is kept to what's needed to fix the bug: the error and where
it happened, the request's method and path, a few harmless headers, and
the signed-in account's id. Never request bodies (people's messages),
cookies, IP addresses, sign-in tokens or local variables.
"""
import logging
import os

import sentry_sdk
from sentry_sdk.integrations.logging import LoggingIntegration

_PRIVATE_BY_DEFAULT = {
    "user_info": False,                 # no IP address or automatic user details
    "cookies": {"mode": "off"},
    "http_headers": {"request": {"mode": "allowlist", "terms": ["user-agent", "content-type", "content-length"]}},
    "http_bodies": [],                  # never what people wrote
    "url_query_params": {"mode": "denylist"},
    "stack_frame_variables": False,     # local variables can hold user data
    "database_query_data": False,
}


def init_monitoring() -> bool:
    """Start reporting if SENTRY_DSN is set. Returns whether it started."""
    dsn = os.getenv("SENTRY_DSN")
    if not dsn:
        return False
    # Render sets RENDER=true: that's production; anywhere else is development.
    on_render = os.getenv("RENDER") == "true"
    sentry_sdk.init(
        dsn=dsn,
        environment=os.getenv("SENTRY_ENVIRONMENT") or ("production" if on_render else "development"),
        # Render sets RENDER_GIT_COMMIT: errors are tagged with the commit that made them.
        release=os.getenv("RENDER_GIT_COMMIT") or None,
        data_collection=_PRIVATE_BY_DEFAULT,
        # A sample of requests is traced, so an error shows the request around it
        # (traces count toward Sentry's quota: 10% in production, all locally).
        traces_sample_rate=float(os.getenv("SENTRY_TRACES_SAMPLE_RATE") or (0.1 if on_render else 1.0)),
        integrations=[
            # Warnings and errors the server logs go to Sentry with the errors
            # they belong to. Not INFO: gunicorn's access log lines (INFO)
            # hold visitors' IP addresses.
            LoggingIntegration(level=logging.WARNING, event_level=None, breadcrumb_level=logging.WARNING),
        ],
    )
    return True


def report_error(exc=None):
    """Send the error being handled (or exc) to Sentry. Does nothing when
    reporting is off. The app's own error handlers call this, since an
    error they answer for counts as handled and wouldn't be sent otherwise."""
    sentry_sdk.capture_exception(exc)


def set_account(uid):
    """Tag errors in this request with the signed-in account's id (a random
    Firebase id: no name or email)."""
    if uid:
        sentry_sdk.set_user({"id": uid})

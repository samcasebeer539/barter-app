"""Rate limits: how many requests one person can make, so nobody can flood
the server (or spam other users) by accident or on purpose.

Each signed-in user has their own allowance (by their Firebase uid; the
sign-in check runs first, see init.py), and requests without a sign-in are
counted by IP address. Over a limit, the server answers 429 for a while.

Counts live in memory by default, which is per server process: with
several gunicorn workers each keeps its own. For exact limits across
workers and servers, point RATELIMIT_STORAGE_URI at Redis
(redis://host:6379). RATELIMIT_ENABLED=0 turns limits off (the tests).
"""
import os

from flask import g, request
from flask_limiter import Limiter


def _who():
    uid = g.get("uid")
    return f"user:{uid}" if uid else f"ip:{request.remote_addr}"


def by_ip():
    return f"ip:{request.remote_addr}"


limiter = Limiter(
    _who,
    # Plenty for the app (it loads a screen in a few requests), far short of a flood.
    default_limits=["120 per minute", "3000 per hour"],
    storage_uri=os.getenv("RATELIMIT_STORAGE_URI", "memory://"),
    headers_enabled=True,
    # If the limit store (Redis) is down, let requests through rather than fail them.
    swallow_errors=True,
    enabled=os.getenv("RATELIMIT_ENABLED", "1") != "0",
)

# Tighter limits where spam or abuse would land on other people.
SIGN_UP = "10 per hour"            # by IP: new accounts
REPORTS = "20 per hour"
NEW_POSTS = "30 per hour"
MESSAGES = "60 per hour"           # questions and offers

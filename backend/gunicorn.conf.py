# gunicorn (the production web server) settings. Run from backend/:
#   gunicorn -c gunicorn.conf.py init:app
# Flask's own server (python init.py) is for development only.
import logging
import os

# Hosts tell the app which port to listen on in $PORT.
bind = f"0.0.0.0:{os.getenv('PORT', '8000')}"

# The server mostly waits on MongoDB and Firebase, so each worker process
# runs several threads. WEB_CONCURRENCY is the usual setting hosts use for
# the number of processes.
workers = int(os.getenv("WEB_CONCURRENCY", "2"))
worker_class = "gthread"
threads = int(os.getenv("GUNICORN_THREADS", "4"))

# A request that takes longer than this is cut off and its worker restarted.
timeout = 30
graceful_timeout = 20
keepalive = 5

# Restart each worker now and then, so any slow memory growth can't build up.
max_requests = 2000
max_requests_jitter = 200

# Logs to the console, where hosts collect them.
accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info").lower()


class _SkipHealthChecks(logging.Filter):
    """The host checks /health every few seconds; those lines would bury
    the real requests. (Failed checks still show: the app logs why.)"""

    def filter(self, record):
        atoms = record.args if isinstance(record.args, dict) else {}
        return not (atoms.get("U") == "/health" and str(atoms.get("s")) == "200")


def post_worker_init(worker):
    logging.getLogger("gunicorn.access").addFilter(_SkipHealthChecks())
    # Each worker also checks for turns about to run out (turn_reminders.py).
    # Only under gunicorn, so tests and the dev server don't start it.
    from turn_reminders import start_reminder_loop

    start_reminder_loop()

# The host's proxy terminates HTTPS and forwards requests; trust its headers
# (the app's ProxyFix handles X-Forwarded-For, see TRUSTED_PROXIES).
forwarded_allow_ips = os.getenv("FORWARDED_ALLOW_IPS", "*")

# Not preloaded: each worker opens its own MongoDB connection after it
# starts (a MongoClient mustn't be shared across a fork).
preload_app = False

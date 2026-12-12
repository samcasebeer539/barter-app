import logging
import os
from flask import Flask, request, g, jsonify
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from firebase_admin import auth
import backend  # connects to MongoDB and Firebase on import
from helpers import current_user, suspended_response

from routes.dev.create_user.route import create_user_bp
from routes.dev.feed.route import feed_bp
from routes.dev.locations.route import locations_bp
from routes.dev.locations.user_id.route import locations_userid_bp
from routes.dev.post_id.route import postId_bp
from routes.dev.posts.post_id.route import posts_post_id_bp
from routes.dev.posts.route import posts_bp
from routes.dev.trades.offer.route import trades_offer_bp
from routes.dev.trades.query.route import trades_query_bp
from routes.dev.trades.barter.route import trades_barter_bp
from routes.dev.trades.rescind.route import trades_rescind_bp
from routes.dev.trades.stall.route import trades_stall_bp
from routes.dev.trades.close.route import trades_close_bp
from routes.dev.trades.answer.route import trades_answer_bp
from routes.dev.trades.where.route import trades_where_bp
from routes.dev.trades.subtract.route import trades_subtract_bp
from routes.dev.trades.add.route import trades_add_bp
from routes.dev.trades.when.route import trades_when_bp
from routes.dev.trades.review.route import trades_review_bp
from routes.dev.trades.tabs.route import trades_tabs_bp
from routes.dev.profile_page.route import profile_page_bp
from routes.dev.safety.route import safety_bp
from routes.dev.account.route import account_bp
from routes.dev.push_token.route import push_token_bp
from routes.e2e.route import e2e_bp, enabled as e2e_enabled
from routes.admin.route import admin_bp
from routes.share.route import share_bp
from routes.dev.trades.trade_details.accept.route import trades_detail_accept_bp
from routes.dev.trades.trade_details.decline.route import trades_detail_decline_bp
from routes.dev.update_user.route import update_user_bp
from routes.dev.user_data.route import user_data_bp
from routes.dev.user_id.route import userId_bp
from routes.dev.trades.incoming.route import trades_incoming_bp, trades_incoming_queries_bp
from routes.dev.settings.route import settings_bp
from routes.dev.feed.search.route import feed_search_bp


from models.game import GameConflictError
from rate_limits import limiter
from monitoring import init_monitoring, report_error, set_account
from bson.errors import InvalidId
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("win-win")
# Before the app is built, so Sentry's Flask integration hooks in.
init_monitoring()

app = Flask(__name__)
# Requests are small JSON (photos go straight to Firebase Storage), so a
# bigger body is refused (413) before it's read.
app.config["MAX_CONTENT_LENGTH"] = 1 * 1024 * 1024
# Behind the host's HTTPS proxy (Render, Fly, Cloud Run...), trust its
# X-Forwarded-* headers so the client's real address is seen (for rate
# limits). TRUSTED_PROXIES = how many proxies sit in front; 0 locally.
_proxies = int(os.getenv("TRUSTED_PROXIES", "0"))
if _proxies:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=_proxies, x_proto=_proxies, x_host=_proxies)


@app.errorhandler(Exception)
def unhandled_error(e):
    """Anything a route didn't handle: logged in full, and a plain 500 for
    the app (no internals). Flask's own 4xx errors pass through as they are."""
    if isinstance(e, HTTPException):
        return e
    log.exception("Unhandled error in %s %s", request.method, request.path)
    report_error(e)
    return jsonify({"error": "Something went wrong on our end. Please try again."}), 500


@app.route("/health")
@limiter.exempt
def health():
    """For the host's health checks: up and able to reach the database."""
    try:
        backend.db.command("ping")
    except Exception as e:
        log.exception("Health check: database unreachable")
        report_error(e)
        return jsonify({"ok": False}), 503
    return jsonify({"ok": True}), 200


@app.errorhandler(InvalidId)
def invalid_id(e):
    """A malformed id anywhere in a request (ObjectId("nope"))."""
    return jsonify({"error": "Invalid id"}), 400


@app.errorhandler(GameConflictError)
def game_conflict(e):
    """Two moves raced on one game (see Game.save); the later one is refused."""
    return jsonify({"error": str(e)}), 409


@app.before_request
def refuse_oversized_requests():
    """Before anything else (even the sign-in check): too big is too big."""
    if (request.content_length or 0) > app.config["MAX_CONTENT_LENGTH"]:
        return jsonify({"error": "That request is too big"}), 413
    return None


def _has_operator(value, max_nodes: int = 10_000) -> bool:
    """True if any object in a JSON body, at any depth, has a key that starts
    with '$' or contains '.'.

    Those are MongoDB operators ({"$ne": ...}) and field paths ("a.b"), and no
    legitimate request from this app has them. Also True for a body with an
    absurd number of values. Written with a loop instead of recursion so a
    deeply nested body can't overflow the stack.
    """
    stack, seen = [value], 0
    while stack:
        item = stack.pop()
        seen += 1
        if seen > max_nodes:
            return True
        if isinstance(item, dict):
            for key, child in item.items():
                if isinstance(key, str) and (key.startswith("$") or "." in key):
                    return True
                stack.append(child)
        elif isinstance(item, list):
            stack.extend(item)
    return False


@app.before_request
def refuse_database_operators():
    """No request body may carry MongoDB operators ({"$ne": null}, {"$gt": ""}):
    the app never sends them, and one reaching a query could match records it
    shouldn't. Refused before any route sees it (tests/test_injection.py)."""
    if request.is_json and _has_operator(request.get_json(silent=True)):
        return jsonify({"error": "Invalid request"}), 400
    return None


@app.errorhandler(413)
def too_big(e):
    return jsonify({"error": "That request is too big"}), 413


# Paths anyone can reach without signing in.
PUBLIC_PATHS = {"/health", "/dev/create_user", "/dev/user_data", "/dev/account"}


@app.before_request
def require_firebase_token():
    if request.method == "OPTIONS" or request.path in PUBLIC_PATHS:
        return None
    # The end-to-end tests' own routes (test server only) check E2E_TOKEN
    # themselves; they have no app sign-in (routes/e2e/route.py).
    if request.path.startswith("/e2e/") and e2e_enabled():
        return None
    # The report review page: opened from an email, with no app sign-in. Its
    # signed link is checked by the route (admin_links.py).
    if request.path.startswith("/admin/"):
        return None
    # Shared post pages and the universal-links file: for anyone, app or not.
    if request.path.startswith(("/p/", "/.well-known/", "/static/")):
        return None
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return jsonify({"error": "Missing token"}), 401
    try:
        decoded = auth.verify_id_token(header.split(" ", 1)[1])
    except Exception:
        return jsonify({"error": "Invalid or expired token"}), 401
    # Routes read these (helpers.get_uid_from_request / current_user /
    # current_token) instead of verifying the token again.
    g.uid = decoded["uid"]
    g.firebase_token = decoded
    set_account(g.uid)
    if not decoded.get("email_verified") and request.path not in PUBLIC_PATHS:
        return jsonify({"error": "Please verify your email address to continue", "emailNotVerified": True}), 403
    # Banned (moderation.py): refused at once, even with a sign-in that
    # hasn't run out yet.
    user = current_user()
    if user and user.get("banned"):
        return suspended_response()
    return None


# After the sign-in check, so limits count per signed-in user (rate_limits.py).
limiter.init_app(app)


@app.errorhandler(429)
def too_many_requests(e):
    return jsonify({"error": "Too many requests. Wait a moment and try again."}), 429

# Registers a blueprint (like an instance of the app) for each API route
app.register_blueprint(create_user_bp)
app.register_blueprint(feed_bp)
app.register_blueprint(locations_bp)
app.register_blueprint(locations_userid_bp)
app.register_blueprint(postId_bp)
app.register_blueprint(posts_post_id_bp)
app.register_blueprint(posts_bp)
app.register_blueprint(trades_offer_bp)
app.register_blueprint(trades_query_bp)
app.register_blueprint(trades_barter_bp)
app.register_blueprint(trades_detail_accept_bp)
app.register_blueprint(trades_detail_decline_bp)
app.register_blueprint(update_user_bp)
app.register_blueprint(user_data_bp)
app.register_blueprint(userId_bp)
app.register_blueprint(trades_incoming_bp)
app.register_blueprint(trades_incoming_queries_bp)
app.register_blueprint(settings_bp)
app.register_blueprint(feed_search_bp)
app.register_blueprint(trades_rescind_bp)
app.register_blueprint(trades_stall_bp)
app.register_blueprint(trades_close_bp)
app.register_blueprint(trades_answer_bp)
app.register_blueprint(trades_where_bp)
app.register_blueprint(trades_subtract_bp)
app.register_blueprint(trades_add_bp)
app.register_blueprint(trades_when_bp)
app.register_blueprint(trades_review_bp)
app.register_blueprint(trades_tabs_bp)
app.register_blueprint(profile_page_bp)
app.register_blueprint(safety_bp)
app.register_blueprint(account_bp)
app.register_blueprint(push_token_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(share_bp)
# Test-only routes for the end-to-end tests: only on a test server
# (E2E_TOKEN set, not the prod database). See routes/e2e/route.py.
if e2e_enabled():
    app.register_blueprint(e2e_bp)




if __name__ == "__main__":
    # The Werkzeug debugger lets anyone who can reach the server run code on it,
    # so it's opt-in: FLASK_DEBUG=1 python3 backend/init.py
    debug = os.getenv("FLASK_DEBUG") == "1"
    app.run(host="0.0.0.0", port=5001, debug=debug)

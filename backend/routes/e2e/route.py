"""Test-only API for the automated end-to-end tests (.maestro/, docs/E2E_TESTS.md).

The app under test signs up a real account; these routes play "the other
person" it trades with, who has no app or Firebase sign-in:

  POST /e2e/partner        make a partner with posts            {titles?} -> {partnerId, posts}
  POST /e2e/answer         partner answers every open question  {partnerId} -> {answered}
  POST /e2e/verify         mark the test account's email verified, as
                           tapping the emailed link would  {email} -> {verified}
  POST /e2e/cleanup        remove the partner and their trades, and the
                           test account if a run stopped before deleting it
                           {partnerId, testerEmail?}
  GET  /e2e/photo.png      the partner's post photo

Only exists when the server runs with E2E_TOKEN set and a database other
than prod (enabled()); every call must send that token in X-E2E-Token.
Never set E2E_TOKEN on the real server.
"""
import base64
import hmac
import logging
import os
import re
import uuid
from datetime import datetime, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import Blueprint, Response, jsonify, request

import backend
from helpers import TERMS_VERSION

e2e_bp = Blueprint("e2e", __name__)
log = logging.getLogger(__name__)

# The only accounts cleanup may remove: the tests' own sign-ups.
TESTER_EMAIL = re.compile(r"^e2e\+[a-z0-9]+@example\.com$")

# A 1x1 orange PNG.
PHOTO = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/58BAAQAAf+h0QK5AAAAAElFTkSuQmCC"
)


def enabled():
    return bool(os.getenv("E2E_TOKEN")) and os.getenv("MONGO_DB_NAME", "dev") != "prod"


@e2e_bp.before_request
def _check_token():
    if not enabled():
        return jsonify({"error": "Not found"}), 404
    if request.path == "/e2e/photo.png":
        return None
    sent = request.headers.get("X-E2E-Token", "")
    if not hmac.compare_digest(sent, os.environ["E2E_TOKEN"]):
        return jsonify({"error": "Unauthorized"}), 401
    return None


def _partner_id():
    try:
        return ObjectId((request.json or {}).get("partnerId")), None
    except (InvalidId, TypeError):
        return None, (jsonify({"error": "partnerId is required"}), 400)


@e2e_bp.route("/e2e/photo.png", methods=["GET"])
def photo():
    return Response(PHOTO, mimetype="image/png")


@e2e_bp.route("/e2e/partner", methods=["POST"])
def make_partner():
    data = request.json or {}
    run = uuid.uuid4().hex[:6]
    titles = data.get("titles") or [f"E2E Lamp {run}", f"E2E Guitar {run}"]
    now = datetime.now(timezone.utc)
    partner = {
        "firebase_uid": f"e2e-partner-{run}",
        "email": f"e2e-partner-{run}@example.com",
        "first_name": data.get("firstName") or "Pat",
        "last_name": "Partner",
        "bio": "",
        "pronouns": "",
        "phone": "",
        "profile_photo": "",
        "posts": [],
        "locations": [{"id": "e2e", "name": "E2E Library", "description": "",
                       "latitude": 37.7749, "longitude": -122.4194}],
        "terms_version": TERMS_VERSION,
        "terms_accepted_at": now,
        "is_notifications_allowed": False,
    }
    partner_id = backend.user_data_collection.insert_one(partner).inserted_id
    photo_url = request.host_url.rstrip("/") + "/e2e/photo.png"
    posts = []
    for title in titles:
        post_id = backend.posts_collection.insert_one({
            "user_id": partner_id,
            "post_title": title,
            "description": "Made by the end-to-end tests.",
            "photos": [photo_url],
            "date_posted": now,
        }).inserted_id
        posts.append({"id": str(post_id), "title": title})
    backend.user_data_collection.update_one(
        {"_id": partner_id}, {"$set": {"posts": [ObjectId(p["id"]) for p in posts]}})
    return jsonify({"partnerId": str(partner_id), "firstName": partner["first_name"], "posts": posts}), 201


@e2e_bp.route("/e2e/answer", methods=["POST"])
def answer_questions():
    partner_id, err = _partner_id()
    if err:
        return err
    games = [g["_id"] for g in backend.games_collection.find(
        {"$or": [{"initiator_user_id": partner_id}, {"receiver_user_id": partner_id}]}, {"_id": 1})]
    now = datetime.now(timezone.utc)
    result = backend.trades_collection.update_many(
        {"game_id": {"$in": games}, "type": "query", "actor_id": {"$ne": partner_id}, "answered_at": None},
        {"$set": {"answered_at": now},
         "$push": {"messages": {"sender_id": partner_id, "message": "Yes, it works great.", "created_at": now}}},
    )
    return jsonify({"answered": result.modified_count}), 200


def _remove_user(user_id):
    games = [g["_id"] for g in backend.games_collection.find(
        {"$or": [{"initiator_user_id": user_id}, {"receiver_user_id": user_id}]}, {"_id": 1})]
    backend.trades_collection.delete_many({"game_id": {"$in": games}})
    backend.games_collection.delete_many({"_id": {"$in": games}})
    backend.posts_collection.delete_many({"user_id": user_id})
    backend.user_data_collection.update_many({}, {"$pull": {"blocked_user_ids": user_id}})
    backend.reports_collection.delete_many(
        {"$or": [{"reported_user_id": user_id}, {"reporter_id": user_id}]})
    backend.user_data_collection.delete_one({"_id": user_id})


def _remove_tester(email):
    """A test sign-up the run didn't get to delete: its data, and its
    Firebase sign-in. Only the tests' own addresses (TESTER_EMAIL)."""
    if not isinstance(email, str) or not TESTER_EMAIL.match(email):
        return False
    user = backend.user_data_collection.find_one({"email": email}, {"_id": 1})
    if user:
        _remove_user(user["_id"])
    try:
        from firebase_admin import auth as firebase_auth

        firebase_auth.delete_user(firebase_auth.get_user_by_email(email).uid)
    except Exception:
        log.info("No Firebase sign-in to remove for %s", email)
    return True


@e2e_bp.route("/e2e/verify", methods=["POST"])
def verify_email():
    """Stands in for tapping the link in the verification email (sent to
    an example.com address nobody reads). Only the tests' own addresses."""
    email = (request.json or {}).get("email")
    if not isinstance(email, str) or not TESTER_EMAIL.match(email):
        return jsonify({"error": "Not a test account"}), 400
    from firebase_admin import auth as firebase_auth

    try:
        uid = firebase_auth.get_user_by_email(email).uid
    except Exception:
        return jsonify({"error": "No such account"}), 404
    firebase_auth.update_user(uid, email_verified=True)
    return jsonify({"verified": True}), 200


@e2e_bp.route("/e2e/cleanup", methods=["POST"])
def cleanup():
    partner_id, err = _partner_id()
    if err:
        return err
    _remove_user(partner_id)
    tester_email = (request.json or {}).get("testerEmail")
    removed = _remove_tester(tester_email) if tester_email else False
    return jsonify({"success": True, "removedTester": removed}), 200

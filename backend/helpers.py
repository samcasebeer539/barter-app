import hashlib
import json
import logging
import os
import re
from urllib.parse import urlparse, unquote

from content_filter import is_objectionable
from flask import jsonify, request, Response, g, abort, make_response
from werkzeug.exceptions import HTTPException
from bson.errors import InvalidId
from firebase_admin import auth as firebase_auth
from bson import ObjectId
import math
from datetime import datetime
from backend import games_collection, user_data_collection, trades_collection, posts_collection


def clean(obj):
    if isinstance(obj, ObjectId):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, list):
        return [clean(i) for i in obj]
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    return obj

def serialize_post(post):
    return clean(post)


# ── "Unchanged" answers for the app's background checks ──────────────────
def version_of(data) -> str:
    """A short fingerprint of a response body: same data, same version."""
    body = json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha1(body.encode()).hexdigest()[:16]


def json_with_version(data):
    """Send `data` with its version in the X-Version header. If the app
    already has that version (X-Known-Version), answer 204 with no body,
    so an unchanged list costs almost nothing to send or read."""
    version = version_of(data)
    if request.headers.get("X-Known-Version") == version:
        return Response(status=204, headers={"X-Version": version})
    resp = jsonify(data)
    resp.headers["X-Version"] = version
    return resp


# ── Distance between players ───────────────────────────────────────────────

_EARTH_RADIUS_MI = 3958.8


def _coords(locations):
    """(lat, lon) pairs from a saved-locations list, skipping bad entries."""
    out = []
    for loc in locations or []:
        try:
            out.append((float(loc["latitude"]), float(loc["longitude"])))
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _haversine_mi(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * _EARTH_RADIUS_MI * math.asin(math.sqrt(min(1.0, h)))


def nearest_distance_mi(my_locations, their_locations):
    """Shortest straight-line distance in miles between any of my saved
    locations and any of theirs, or None if either side has none."""
    mine, theirs = _coords(my_locations), _coords(their_locations)
    if not mine or not theirs:
        return None
    return min(_haversine_mi(a, b) for a in mine for b in theirs)


def with_distances(posts, me):
    """Serialize feed posts, adding distance_mi (nearest distance between the
    caller's saved locations and the poster's; None if either has none).
    Looks up all the posters in one query."""
    my_locations = (me or {}).get("locations", [])
    poster_ids = list({p.get("user_id") for p in posts if p.get("user_id")})
    poster_locations = {
        u["_id"]: u.get("locations", [])
        for u in user_data_collection.find({"_id": {"$in": poster_ids}}, {"locations": 1})
    } if poster_ids else {}
    out = []
    for p in posts:
        d = nearest_distance_mi(my_locations, poster_locations.get(p.get("user_id"), []))
        s = serialize_post(p)
        s["distance_mi"] = None if d is None else round(d, 2)
        out.append(s)
    return out

def current_token():
    """The caller's verified Firebase token (decoded). init.py's
    before_request verifies it once per request; this only verifies here if
    that didn't run (e.g. a script calling a route directly)."""
    token = g.get("firebase_token")
    if token is None:
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None
        token = firebase_auth.verify_id_token(auth_header.split(" ", 1)[1])
        g.firebase_token = token
        g.uid = token["uid"]
    return token


def get_uid_from_request():
    """(uid, None), or (None, error response) if there's no token."""
    token = current_token()
    if token is None:
        return None, (jsonify({"error": "Missing token"}), 401)
    return token["uid"], None


def blocked_ids_for(user):
    """Everyone this user has blocked or been blocked by. Neither side sees
    the other's posts, and neither can send the other offers or questions."""
    if not user:
        return set()
    ids = set(user.get("blocked_user_ids", []))
    for u in user_data_collection.find({"blocked_user_ids": user["_id"]}, {"_id": 1}):
        ids.add(u["_id"])
    return ids


# ── Text length limits (the app's text fields use the same numbers) ──────
TEXT_LIMITS = {
    "first_name": 40,
    "last_name": 40,
    "post_title": 60,
    "description": 1000,   # post description
    "bio": 300,
    "pronouns": 30,
    "phone": 20,
    "location_name": 40,
    "location_description": 200,
    "message": 500,        # questions and answers
}

_LABELS = {
    "first_name": "First name", "last_name": "Last name", "post_title": "Title",
    "description": "Description", "bio": "Bio", "pronouns": "Pronouns", "phone": "Phone",
    "location_name": "Location name", "location_description": "Location description",
    "message": "Message",
}


# Text others see that goes through the objectionable-language filter
# (content_filter.py). Phone numbers aren't words.
_NOT_FILTERED = {"phone"}

OBJECTIONABLE_MESSAGE = "contains language that isn't allowed on Win-Win"


def text_too_long(fields):
    """An error response if any {limit_key: value} is a string longer than
    its limit, isn't text at all, or contains objectionable language
    (content_filter.py), else None. Every route that takes text people
    write checks it through here."""
    _HIDDEN_CHARS = re.compile("[\u200b\u2060\ufeff\u202a-\u202e\u2066-\u2069\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
    for key, value in fields.items():
        if value is None:
            continue
        label = _LABELS.get(key, key)
        if not isinstance(value, str):
            return jsonify({"error": f"{label} must be text"}), 400
        if len(value) > TEXT_LIMITS[key]:
            return jsonify({"error": f"{label} is too long (max {TEXT_LIMITS[key]} characters)"}), 400
        if _HIDDEN_CHARS.search(value):
            return jsonify({"error": f"{label} contains characters that aren't allowed"}), 400
        if key not in _NOT_FILTERED and is_objectionable(value):
            return jsonify({"error": f"{label} {OBJECTIONABLE_MESSAGE}"}), 400
    return None


_NO_USER = object()

def current_user():
    """The caller's user record, looked up once per request (None if they
    have no account yet)."""
    user = g.get("current_user", _NO_USER)
    if user is _NO_USER:
        token = current_token()
        user = user_data_collection.find_one({"firebase_uid": token["uid"]}) if token else None
        g.current_user = user
    return user

# Never sent to anyone but the account owner.
# push_tokens: anyone holding one could send that person notifications.
_PRIVATE_USER_FIELDS = {"firebase_uid", "email", "phone", "blocked_user_ids", "push_tokens"}


def public_user(user):
    """A user record as other players may see it: firebase_uid is always
    removed, and email/phone only appear if the owner made them visible."""
    if not user:
        return None
    out = {k: v for k, v in user.items() if k not in _PRIVATE_USER_FIELDS}
    if user.get("email_visible"):
        out["email"] = user.get("email", "")
    if user.get("phone_visible"):
        out["phone"] = user.get("phone", "")
    return clean(out)


def serialize_trade(trade):
    return clean(trade)


MAX_POST_PHOTOS = 10
# The Terms and Privacy Policy version people must agree to at sign-up. The
# same number as "version" in config/legal.json (a test checks they match).
TERMS_VERSION = 2
# Add to a posts query for lists of other people's posts (feed, search,
# profiles): posts in an agreed or completed deal are spoken for, and posts
# taken down after a report (removed, or their owner banned: moderation.py)
# are gone.
NOT_TRADED = {"traded": {"$ne": True}, "removed": {"$ne": True}, "owner_banned": {"$ne": True}}


def is_unavailable(post):
    """A post nobody should be shown any more (as NOT_TRADED leaves out)."""
    return bool(post.get("traded") or post.get("removed") or post.get("owner_banned"))


SUSPENDED = {"error": "This account has been suspended. Contact winwin.app.support@gmail.com.", "suspended": True}


def suspended_response():
    return jsonify(SUSPENDED), 403
# Posts per account (the app turns ADD POST off at the same number,
# config/limits.ts).
MAX_POSTS = 99


# ── photos in Firebase Storage ───────────────────────────────────────────────
#
# The app uploads photos to this project's Storage bucket and saves their
# download URLs, which look like
#   https://firebasestorage.googleapis.com/v0/b/<bucket>/o/<path, URL-encoded>?alt=media&token=…
# Only those are accepted, and only for your own files, so a post or profile
# can't point at some other site or at someone else's photo.

STORAGE_HOST = "firebasestorage.googleapis.com"
_DOWNLOAD_PATH = re.compile(r"/v0/b/([^/]+)/o/([^/]+)")


def storage_path(url):
    """The Storage path (e.g. "post_photos/<uid>/<post>/1_0") of a download
    URL from this app's bucket, or None if it's anything else."""
    if not isinstance(url, str) or len(url) > 2000:
        return None
    try:
        u = urlparse(url)
    except ValueError:
        return None
    m = _DOWNLOAD_PATH.fullmatch(u.path)
    bucket = os.getenv("FIREBASE_STORAGE_BUCKET")
    if u.scheme != "https" or u.hostname != STORAGE_HOST or not m or not bucket or m.group(1) != bucket:
        return None
    path = unquote(m.group(2))
    return None if ".." in path.split("/") else path


def post_photo_prefix(uid, post_id):
    return f"post_photos/{uid}/{post_id}/"


def profile_photo_prefix(uid):
    # The app saves profile_photos/<uid>.<extension>; the dot keeps "alice."
    # from matching "alicex.jpg".
    return f"profile_photos/{uid}."


def is_own_profile_photo(url, uid):
    path = storage_path(url)
    return bool(path) and re.fullmatch(re.escape(profile_photo_prefix(uid)) + r"\w+", path) is not None


log = logging.getLogger(__name__)


def server_error():
    """The answer to an error nobody planned for: logged in full on the
    server (it's in an except block), and only a plain message for the app,
    so internals (paths, database errors) never reach users."""
    log.exception("Unhandled error in %s %s", request.method, request.path)
    from monitoring import report_error  # here: helpers is imported before monitoring is set up
    report_error()
    return jsonify({"error": "Something went wrong on our end. Please try again."}), 500


def delete_storage_files(prefix, keep=()):
    """Delete the files under `prefix` except the paths in `keep`. Storage
    trouble never fails the request: at worst a file is left behind."""
    try:
        from firebase_admin import storage as firebase_storage
        for blob in firebase_storage.bucket().list_blobs(prefix=prefix):
            if blob.name not in keep:
                blob.delete()
    except Exception as e:
        log.warning("Storage cleanup failed (%s): %s", prefix, e)


def bad_post_fields(data, uid, post_id, current_photos=()):
    """A 400 if photos / is_good have the wrong shape, else None. photos must
    be a list of this post's own uploads (see storage_path), so a broken or
    borrowed photo can't reach anyone's feed. Photos the post already has
    are kept as they are, so older posts can still be edited."""
    if "photos" in data:
        photos = data["photos"]
        prefix = post_photo_prefix(uid, post_id)
        if not isinstance(photos, list) or not all(
            (isinstance(p, str) and p in current_photos) or (storage_path(p) or "").startswith(prefix)
            for p in photos
        ):
            return jsonify({"error": "photos must be a list of this post's uploaded photos"}), 400
        if len(photos) > MAX_POST_PHOTOS:
            return jsonify({"error": f"Posts can have up to {MAX_POST_PHOTOS} photos"}), 400
    if "is_good" in data and not isinstance(data["is_good"], bool):
        return jsonify({"error": "is_good must be true or false"}), 400
    return None


# Errors a route's catch-all `except Exception` must re-raise rather than
# turn into a 500: Flask's own 4xx (e.g. no JSON body), malformed ids
# (InvalidId -> 400, see init.py) and racing moves (GameConflictError -> 409).
def pass_through_errors():
    from models.game import GameConflictError
    return (HTTPException, InvalidId, GameConflictError)


def game_histories(game_ids, user):
    """Each game's whole history, for the open tab's decks:
    {game_id: {"turns": [...] oldest first, "my_id", "partner_name",
               "turn_posts": [{_id, post_title}] for every post the turns name}}.
    Games, turns, partners and posts are each one query for all the games."""
    if not game_ids:
        return {}
    my_id = user["_id"]
    games = {g["_id"]: g for g in games_collection.find({"_id": {"$in": list(game_ids)}})}
    turns = {gid: [] for gid in games}
    for t in trades_collection.find({"game_id": {"$in": list(games)}}).sort("created_at", 1):
        turns[t["game_id"]].append(t)

    def partner_of(g):
        return g["receiver_user_id"] if g["initiator_user_id"] == my_id else g["initiator_user_id"]
    names = {u["_id"]: u.get("first_name", "") for u in user_data_collection.find(
        {"_id": {"$in": list({partner_of(g) for g in games.values()})}}, {"first_name": 1})}

    def named_posts(ts):
        ids = set()
        for t in ts:
            for key in ("target_post_id", "post_id"):
                if t.get(key):
                    ids.add(t[key])
            ids.update(t.get("selected_post_ids") or [])
        return ids
    all_ids = set().union(*(named_posts(ts) for ts in turns.values()))
    titles = {p["_id"]: p.get("post_title", "") for p in posts_collection.find(
        {"_id": {"$in": list(all_ids)}}, {"post_title": 1})} if all_ids else {}

    return {
        gid: {
            "turns": [serialize_trade(t) for t in turns[gid]],
            "my_id": str(my_id),
            "partner_name": names.get(partner_of(g), ""),
            "turn_posts": [{"_id": str(i), "post_title": titles[i]} for i in named_posts(turns[gid]) if i in titles],
        }
        for gid, g in games.items()
    }

# ── reading request values safely ────────────────────────────────────────────
# A value of the wrong type (an object or list where an id or text should
# be) gets a plain 400, never a crash or a database query built from it.

def bad_request(message):
    """Stop the request with a 400 and this message."""
    abort(make_response(jsonify({"error": message}), 400))


def object_id(value, name="id"):
    """An ObjectId from a request value, or a 400 if it isn't one."""
    if isinstance(value, ObjectId):
        return value
    if not isinstance(value, str) or not ObjectId.is_valid(value):
        bad_request(f"Invalid {name}")
    return ObjectId(value)


def text_arg(data, key):
    """data[key] as text ("" if missing or null), or a 400 if it isn't text."""
    value = data.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        bad_request(f"{key} must be text")
    return value


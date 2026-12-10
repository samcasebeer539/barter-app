"""The report review page, opened from the links in a report email
(admin_links.py makes them; there's no sign-in, the signed link is the key).

  GET  /admin/report?t=<token>[&do=<action>]  the report, the post (text and
       photos), the reported person (profile, posts, past reports) and what
       they and the reporter said to each other in trades, with buttons
  POST /admin/report  t=<token>&action=<action>  does it, then shows the
       page again with what was done

Actions (moderation.py): remove_post, restore_post, ban, unban, dismiss.
Everything is shown even after a post is removed or its owner banned, so
it can be undone.
"""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from bson.objectid import ObjectId
from flask import Blueprint, abort, make_response, redirect, render_template_string, request, url_for

import admin_links
import moderation
from backend import games_collection, posts_collection, reports_collection, trades_collection, user_data_collection
from models.game import Game

admin_bp = Blueprint("admin", __name__)

MAX_POSTS_SHOWN = 30
MAX_MESSAGES_SHOWN = 40

ACTION_LABELS = {
    "remove_post": "Remove post",
    "restore_post": "Restore post",
    "ban": "Ban",
    "unban": "Unban",
    "dismiss": "Dismiss",
}
DONE = {
    "remove_post": "Post removed. Its trades ended as the owner's decline.",
    "restore_post": "Post restored.",
    "ban": "Account banned: signed out, posts hidden, trades ended.",
    "unban": "Account unbanned: they can sign in again and their posts are back.",
    "dismiss": "Report dismissed.",
}


def _report_from(token):
    report_id = admin_links.report_id_from(token)
    if not report_id or not ObjectId.is_valid(report_id):
        abort(404)
    report = reports_collection.find_one({"_id": ObjectId(report_id)})
    if not report:
        abort(404)
    return report


def _name(user):
    if not user:
        return "(deleted account)"
    return f"{user.get('first_name', '')} {user.get('last_name', '')}".strip() or "(no name)"


# Times on the page, in the team's own time zone.
try:
    PACIFIC = ZoneInfo("America/Los_Angeles")  # tzdata in requirements.txt
except Exception:
    PACIFIC = timezone.utc


def _when(value):
    if not isinstance(value, datetime):
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(PACIFIC).strftime("%b %-d, %Y %-I:%M %p %Z")


def _post_view(post):
    return {
        "id": str(post["_id"]),
        "title": post.get("post_title") or "(untitled)",
        "description": post.get("description") or "",
        "kind": "Service" if post.get("is_good") is False else "Good",
        "photos": [p for p in post.get("photos") or [] if isinstance(p, str) and p.startswith("https://")],
        "posted": _when(post.get("date_posted")),
        "removed": bool(post.get("removed")),
        "hidden_by_ban": bool(post.get("owner_banned")),
        "traded": bool(post.get("traded")),
    }


def _messages_between(a, b, names):
    """What two people said to each other in their trades: questions and
    answers, oldest first (the newest MAX_MESSAGES_SHOWN)."""
    game_ids = [g["_id"] for g in games_collection.find({"$or": [
        {"initiator_user_id": a, "receiver_user_id": b},
        {"initiator_user_id": b, "receiver_user_id": a},
    ]}, {"_id": 1})]
    if not game_ids:
        return []
    found = []
    for move in trades_collection.find({"game_id": {"$in": game_ids}, "messages.0": {"$exists": True}}):
        for m in move.get("messages") or []:
            if isinstance(m, dict) and m.get("message"):
                found.append({
                    "who": names.get(m.get("sender_id"), "?"),
                    "at": m.get("created_at"),
                    "text": m["message"],
                })
    found.sort(key=lambda m: m["at"] or datetime.min.replace(tzinfo=timezone.utc))
    return [{**m, "at": _when(m["at"])} for m in found[-MAX_MESSAGES_SHOWN:]]


def _page(report, chosen=None, done=None):
    reporter = user_data_collection.find_one({"_id": report.get("reporter_id")})
    reported = user_data_collection.find_one({"_id": report.get("reported_user_id")})
    post = posts_collection.find_one({"_id": report["post_id"]}) if report.get("post_id") else None
    reported_id = report.get("reported_user_id")

    their_posts = list(posts_collection.find({"user_id": reported_id}).sort("date_posted", -1).limit(MAX_POSTS_SHOWN))
    post_count = posts_collection.count_documents({"user_id": reported_id})
    past_reports = reports_collection.count_documents({"reported_user_id": reported_id, "_id": {"$ne": report["_id"]}})
    open_trades_of_post = games_collection.count_documents({
        **Game._posts_query([post["_id"]]), "phase": {"$nin": Game.CLOSED_PHASES}}) if post else 0
    open_trades_of_user = games_collection.count_documents({
        "$or": [{"initiator_user_id": reported_id}, {"receiver_user_id": reported_id}],
        "phase": {"$nin": Game.CLOSED_PHASES}})
    names = {u["_id"]: _name(u) for u in (reporter, reported) if u}

    actions = []
    if post:
        actions.append("restore_post" if post.get("removed") else "remove_post")
    if reported:
        actions.append("unban" if reported.get("banned") else "ban")
    if report.get("status", "open") == "open":
        actions.append("dismiss")

    html = render_template_string(
        PAGE,
        token=request.values.get("t"),
        report={
            "reason": report.get("reason", ""),
            "note": report.get("note") or "",
            "status": report.get("status", "open"),
            "at": _when(report.get("created_at")),
            "log": [{"label": ACTION_LABELS.get(a.get("action"), a.get("action")), "at": _when(a.get("at"))}
                    for a in report.get("actions") or []],
        },
        reporter={"name": _name(reporter), "email": (reporter or {}).get("email", "")},
        user={
            "name": _name(reported),
            "email": (reported or {}).get("email", ""),
            "photo": (reported or {}).get("profile_photo") if str((reported or {}).get("profile_photo", "")).startswith("https://") else None,
            "bio": (reported or {}).get("bio") or "",
            "rating": (reported or {}).get("rating"),
            "joined": _when((reported or {}).get("created_at")),
            "banned": bool((reported or {}).get("banned")),
            "post_count": post_count,
            "past_reports": past_reports,
            "open_trades": open_trades_of_user,
        } if reported else None,
        post=dict(_post_view(post), open_trades=open_trades_of_post) if post else None,
        their_posts=[_post_view(p) for p in their_posts if not post or p["_id"] != post["_id"]],
        messages=_messages_between(report.get("reporter_id"), reported_id, names) if reporter and reported else [],
        actions=actions,
        labels=ACTION_LABELS,
        chosen=chosen if chosen in actions else None,
        done=DONE.get(done),
    )
    response = make_response(html)
    # The link is the key: keep it out of caches, search engines, and the
    # Referer sent when photos load from Firebase.
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; img-src https:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
    return response


@admin_bp.route("/admin/report", methods=["GET"])
def review():
    if not admin_links.enabled():
        abort(404)
    report = _report_from(request.args.get("t"))
    return _page(report, chosen=request.args.get("do"), done=request.args.get("done"))


@admin_bp.route("/admin/report", methods=["POST"])
def act():
    if not admin_links.enabled():
        abort(404)
    token = request.form.get("t")
    report = _report_from(token)
    action = request.form.get("action")
    rid = report["_id"]
    if action == "remove_post" and report.get("post_id"):
        moderation.remove_post(report["post_id"], rid)
    elif action == "restore_post" and report.get("post_id"):
        moderation.restore_post(report["post_id"], rid)
    elif action == "ban" and report.get("reported_user_id"):
        moderation.ban(report["reported_user_id"], rid)
    elif action == "unban" and report.get("reported_user_id"):
        moderation.unban(report["reported_user_id"], rid)
    elif action == "dismiss":
        moderation.dismiss(rid)
    else:
        abort(400)
    # Back to the page (so reloading it doesn't do it again).
    return redirect(url_for(request.endpoint, t=token, done=action), code=303)


PAGE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Win-Win report</title>
<style>
body { margin: 0; background: #000; color: #eee; font: 16px/1.5 -apple-system, system-ui, sans-serif; }
main { max-width: 680px; margin: 0 auto; padding: 16px; }
h1 { font-size: 22px; margin: 8px 0; } h2 { font-size: 18px; margin: 28px 0 8px; color: #fff; }
.muted { color: #999; } .card { background: #1c1c1e; border-radius: 12px; padding: 14px 16px; margin: 8px 0; }
.tag { display: inline-block; font-size: 13px; padding: 2px 8px; border-radius: 99px; background: #333; margin-right: 4px; }
.red { background: #5a1a22; color: #ffb3bd; } .green { background: #173d26; color: #a8e6bf; }
.photos img { width: 100%; border-radius: 8px; margin: 6px 0; display: block; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; }
.grid img { width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 8px; display: block; }
.avatar { width: 64px; height: 64px; border-radius: 50%; object-fit: cover; float: right; margin-left: 12px; }
.msg { border-left: 3px solid #333; padding-left: 10px; margin: 8px 0; white-space: pre-wrap; }
.done { background: #173d26; color: #a8e6bf; padding: 12px 16px; border-radius: 12px; }
.ask { background: #3d2c0a; color: #ffd98a; padding: 12px 16px; border-radius: 12px; }
form { display: inline; } .actions { margin: 16px 0 40px; display: flex; flex-wrap: wrap; gap: 8px; }
button { font: inherit; font-weight: 600; border: 0; border-radius: 10px; padding: 12px 18px; cursor: pointer; background: #333; color: #fff; }
button.danger { background: #c62d42; } button.chosen { outline: 3px solid #ffd98a; }
p.text { white-space: pre-wrap; margin: 6px 0; }
</style></head>
<body><main>
{% if done %}<p class="done">{{ done }}</p>{% endif %}
{% if chosen %}<p class="ask">Confirm below: {{ labels[chosen] }}.</p>{% endif %}

<h1>Report: {{ report.reason }}</h1>
<p class="muted">{{ report.at }} · from {{ reporter.name }} {% if reporter.email %}({{ reporter.email }}){% endif %}
 · <span class="tag {{ 'green' if report.status != 'open' else '' }}">{{ report.status }}</span></p>
<div class="card"><strong>Their note</strong><p class="text">{{ report.note or "(none)" }}</p></div>

{% if post %}
<h2>The post</h2>
<div class="card">
  <p>{% if post.removed %}<span class="tag red">removed</span>{% endif %}
     {% if post.hidden_by_ban %}<span class="tag red">hidden: owner banned</span>{% endif %}
     {% if post.traded %}<span class="tag">traded</span>{% endif %}
     <span class="tag">{{ post.kind }}</span>
     <span class="tag">{{ post.open_trades }} open trade{{ '' if post.open_trades == 1 else 's' }}</span></p>
  <h1>{{ post.title }}</h1>
  <p class="text">{{ post.description or "(no description)" }}</p>
  <p class="muted">Posted {{ post.posted }}</p>
  <div class="photos">{% for src in post.photos %}<img src="{{ src }}" alt="Photo {{ loop.index }}">{% else %}<p class="muted">No photos</p>{% endfor %}</div>
</div>
{% endif %}

{% if user %}
<h2>The person reported</h2>
<div class="card">
  {% if user.photo %}<img class="avatar" src="{{ user.photo }}" alt="">{% endif %}
  <strong>{{ user.name }}</strong> {% if user.banned %}<span class="tag red">banned</span>{% endif %}<br>
  <span class="muted">{{ user.email }}</span><br>
  {% if user.rating is not none %}Rating {{ user.rating }} · {% endif %}{{ user.post_count }} post{{ '' if user.post_count == 1 else 's' }} · {{ user.open_trades }} open trade{{ '' if user.open_trades == 1 else 's' }}<br>
  <span class="{{ 'tag red' if user.past_reports else 'muted' }}">{{ user.past_reports }} other report{{ '' if user.past_reports == 1 else 's' }} about them</span>
  {% if user.joined %}<br><span class="muted">Joined {{ user.joined }}</span>{% endif %}
  {% if user.bio %}<p class="text">{{ user.bio }}</p>{% endif %}
</div>
{% if their_posts %}
<h2>{{ 'Their other posts' if post else 'Their posts' }}</h2>
<div class="grid">{% for p in their_posts %}
  <div class="card" style="margin:0;padding:8px">
    {% if p.photos %}<img src="{{ p.photos[0] }}" alt="">{% endif %}
    <strong>{{ p.title }}</strong>{% if p.removed %} <span class="tag red">removed</span>{% endif %}
    <p class="text muted" style="font-size:14px">{{ p.description[:160] }}</p>
  </div>{% endfor %}
</div>
{% endif %}
{% endif %}

{% if messages %}
<h2>What they said to each other in trades</h2>
<div class="card">{% for m in messages %}
  <div class="msg"><strong>{{ m.who }}</strong> <span class="muted">{{ m.at }}</span><br>{{ m.text }}</div>{% endfor %}
</div>
{% endif %}

{% if report.log %}
<h2>Done so far</h2>
<div class="card">{% for a in report.log %}{{ a.label }} <span class="muted">{{ a.at }}</span><br>{% endfor %}</div>
{% endif %}

<h2>Act</h2>
<div class="actions">{% for a in actions %}
  <form method="post"><input type="hidden" name="t" value="{{ token }}"><input type="hidden" name="action" value="{{ a }}">
  <button class="{{ 'danger' if a in ('remove_post', 'ban') else '' }} {{ 'chosen' if a == chosen else '' }}">{{ labels[a] }}{% if a == 'remove_post' and post %} “{{ post.title }}”{% endif %}{% if a == 'ban' and user %} {{ user.name }}{% endif %}</button></form>{% endfor %}
</div>
{% macro trades(n) %}{{ n }} open trade{{ ' ends' if n == 1 else 's end' }}{% endmacro %}
<p class="muted">{% if post %}Remove post: hidden everywhere; its {{ trades(post.open_trades) }} as the owner's decline. {% endif %}{% if user %}Ban: signed out and can't sign back in, posts hidden, {{ trades(user.open_trades) }} as if they left Win-Win. {% endif %}Both can be undone here.</p>
</main></body></html>"""

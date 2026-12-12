"""Shared post links: https://<SHARE_HOST>/p/<post_id>, from the share
button on a post card.

  GET /p/<post_id>  a page anyone can open: the post's photo, title and
      description and the poster's first name, with link previews (Open
      Graph) for Messages and other apps, and buttons to open it in Win-Win
      or get the app. A post that's gone (deleted, traded, removed after a
      report, or its owner banned or gone) says it's no longer available.
      Nothing private: no location, no last name, no contact details.
  GET /.well-known/apple-app-site-association  tells iOS that Win-Win opens
      /p/ links itself (universal links), so with the app installed a shared
      link opens straight in the app, not this page.

No sign-in: these are for people who may not have the app. The custom
domain (SHARE_HOST, e.g. winwin.samart.digital) points at this server.

Settings: APPLE_TEAM_ID (for the association file), APP_STORE_URL
(optional: the "Get Win-Win" button; hidden until the app is listed).
"""
import os

from bson.objectid import ObjectId
from flask import Blueprint, abort, jsonify, make_response, render_template_string, request

from backend import posts_collection, user_data_collection
from helpers import is_unavailable

share_bp = Blueprint("share", __name__)

BUNDLE_ID = "digital.samart.winwin"
APP_SCHEME = "barterapp"
DESCRIPTION_PREVIEW = 300


@share_bp.route("/.well-known/apple-app-site-association", methods=["GET"])
def apple_app_site_association():
    team = os.environ.get("APPLE_TEAM_ID")
    if not team:
        abort(404)
    response = jsonify({
        "applinks": {
            "details": [{"appIDs": [f"{team}.{BUNDLE_ID}"], "components": [{"/": "/p/*"}]}],
        },
    })
    response.headers["Cache-Control"] = "public, max-age=3600"
    return response


def _post_view(post_id):
    """What the page shows, or None if the post is gone."""
    if not ObjectId.is_valid(post_id):
        return None
    post = posts_collection.find_one({"_id": ObjectId(post_id)})
    if not post or is_unavailable(post):
        return None
    owner = user_data_collection.find_one({"_id": post.get("user_id")}, {"first_name": 1, "banned": 1})
    if not owner or owner.get("banned"):
        return None
    photos = [p for p in post.get("photos") or [] if isinstance(p, str) and p.startswith("https://")]
    description = (post.get("description") or "").strip()
    return {
        "title": post.get("post_title") or "An item",
        "description": description[:DESCRIPTION_PREVIEW] + ("…" if len(description) > DESCRIPTION_PREVIEW else ""),
        "photo": photos[0] if photos else None,
        "photos": photos,
        "first_name": owner.get("first_name") or "Someone",
    }


@share_bp.route("/p/<post_id>", methods=["GET"])
def shared_post(post_id):
    post = _post_view(post_id)
    html = render_template_string(
        PAGE,
        post=post,
        url=request.base_url,
        open_url=f"{APP_SCHEME}://p/{post_id}",
        store_url=os.environ.get("APP_STORE_URL"),
    )
    response = make_response(html, 200 if post else 404)
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; img-src https:; style-src 'unsafe-inline'; frame-ancestors 'none'")
    return response


PAGE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{% if post %}
<title>{{ post.title }} on Win-Win</title>
<meta property="og:title" content="{{ post.title }}">
<meta property="og:description" content="{{ post.first_name }} is trading this on Win-Win{% if post.description %}: {{ post.description[:140] }}{% endif %}">
{% if post.photo %}<meta property="og:image" content="{{ post.photo }}"><meta name="twitter:card" content="summary_large_image">{% endif %}
{% else %}
<title>Win-Win</title>
<meta property="og:title" content="No longer available">
<meta property="og:description" content="This item isn't on Win-Win any more.">
{% endif %}
<meta property="og:site_name" content="Win-Win">
<meta property="og:url" content="{{ url }}">
<meta property="og:type" content="website">
<style>
body { margin: 0; background: #000; color: #fff; font: 17px/1.5 -apple-system, system-ui, sans-serif; }
main { max-width: 520px; margin: 0 auto; padding: 24px 16px 48px; }
.brand { color: #9084ec; font-weight: 700; letter-spacing: .04em; margin-bottom: 16px; }
.card { background: #fff; color: #000; border-radius: 12px; overflow: hidden; }
.card img { width: 100%; aspect-ratio: 1; object-fit: cover; display: block; background: #f1effd; }
.card .body { padding: 14px 16px 18px; }
h1 { font-size: 24px; margin: 0 0 4px; line-height: 1.25; }
.who { color: #6553e8; font-weight: 600; margin: 0 0 10px; }
.desc { white-space: pre-wrap; margin: 0; }
.buttons { display: flex; flex-direction: column; gap: 8px; margin-top: 16px; }
a.button { display: block; text-align: center; text-decoration: none; font-weight: 700; padding: 14px; border-radius: 12px; background: #372788; color: #fff; }
a.button.primary { background: #ff3a86; color: #000; }
.muted { color: #9084ec; text-align: center; margin-top: 16px; }
</style></head>
<body><main>
<div class="brand">WIN-WIN</div>
{% if post %}
<div class="card">
  {% if post.photo %}<img src="{{ post.photo }}" alt="{{ post.title }}">{% endif %}
  <div class="body">
    <h1>{{ post.title }}</h1>
    <p class="who">{{ post.first_name }} is trading this</p>
    {% if post.description %}<p class="desc">{{ post.description }}</p>{% endif %}
  </div>
</div>
<div class="buttons">
  <a class="button primary" href="{{ open_url }}">Open in Win-Win</a>
  {% if store_url %}<a class="button" href="{{ store_url }}">Get Win-Win</a>{% endif %}
</div>
<p class="muted">Win-Win: trade what you have for what you want, with people nearby. No money needed.</p>
{% else %}
<div class="card"><div class="body">
  <h1>No longer available</h1>
  <p class="desc">This item isn't on Win-Win any more. It may have been traded or taken down.</p>
</div></div>
{% if store_url %}<div class="buttons"><a class="button" href="{{ store_url }}">Get Win-Win</a></div>{% endif %}
{% endif %}
</main></body></html>"""

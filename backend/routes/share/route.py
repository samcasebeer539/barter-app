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
import secrets
from datetime import datetime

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
        "description": description,
        "preview": description[:DESCRIPTION_PREVIEW] + ("…" if len(description) > DESCRIPTION_PREVIEW else ""),
        "photo": photos[0] if photos else None,
        "photos": photos,
        "first_name": owner.get("first_name") or "Someone",
        "date": _card_date(post.get("date_posted")),
    }


def _card_date(value):
    """As the post card shows it: M/D/YY."""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return ""
    if not isinstance(value, datetime):
        return ""
    return f"{value.month}/{value.day}/{str(value.year)[-2:]}"


@share_bp.route("/p/<post_id>", methods=["GET"])
def shared_post(post_id):
    post = _post_view(post_id)
    nonce = secrets.token_urlsafe(16)
    html = render_template_string(
        PAGE,
        post=post,
        url=request.base_url,
        open_url=f"{APP_SCHEME}://p/{post_id}",
        store_url=os.environ.get("APP_STORE_URL"),
        nonce=nonce,
    )
    response = make_response(html, 200 if post else 404)
    response.headers["Cache-Control"] = "public, max-age=300"
    response.headers["Content-Security-Policy"] = (
        f"default-src 'none'; img-src https:; style-src 'unsafe-inline'; font-src 'self'; "
        f"script-src 'nonce-{nonce}'; frame-ancestors 'none'")
    return response


# The page shows the post as the app's post card does (components/CardItem.tsx):
# a white 2.5:3.5 card, a 48px title row (Roboto Condensed SemiBold 18) with
# the arrows icon, the photo inset 16px (tap or swipe for the next one, with
# dots), a two-line description (tap to open it up), and the date. Same sizes
# and colors (styles/globalStyles.ts); fonts from backend/static/fonts.
PAGE = """<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{% if post %}
<title>{{ post.title }} on Win-Win</title>
<meta property="og:title" content="{{ post.title }}">
<meta property="og:description" content="{{ post.first_name }} is trading this on Win-Win{% if post.preview %}: {{ post.preview[:140] }}{% endif %}">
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
@font-face { font-family: Roboto; src: url(/static/fonts/Roboto-Regular.ttf); font-display: swap; }
@font-face { font-family: RobotoCondensed; src: url(/static/fonts/RobotoCondensed-SemiBold.ttf); font-display: swap; }
:root {
  --secondary: #372788; --grey: #9084ec; --card-secondary: #7161eb; --card-disabled: #c0b9f7;
  --card-placeholder: #f1effd; --trade: #ff3a86;
  /* the card's bottom zone: 8 gap, 24 dots, 8 gap, 2 lines, 8 gap, 20 date, 16 padding */
  --zone: 124px;
}
* { box-sizing: border-box; }
body { margin: 0; background: #000; color: #fff; font: 16px/1.4 Roboto, -apple-system, system-ui, sans-serif; }
main { width: min(100vw - 64px, 400px); margin: 0 auto; padding: 32px 0 48px; }
.brand { font: 20px RobotoCondensed, sans-serif; color: var(--grey); letter-spacing: .02em; margin: 0 0 16px; }

.card { position: relative; width: 100%; aspect-ratio: 2.5 / 3.5; background: #fff; border-radius: 2px; overflow: hidden; color: #000; }
.header { height: 48px; padding: 0 16px; display: flex; align-items: center; gap: 6px; }
.title { flex: 1; font: 18px/22px RobotoCondensed, sans-serif; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin: 0; }
.icon { width: 24px; height: 24px; flex-shrink: 0; color: var(--card-secondary); }
.photos { position: absolute; top: 48px; left: 16px; right: 16px; bottom: var(--zone); border-radius: 2px; overflow: hidden;
  display: flex; overflow-x: auto; scroll-snap-type: x mandatory; scrollbar-width: none; background: var(--card-placeholder);
  transition: bottom .25s ease; }
.photos::-webkit-scrollbar { display: none; }
.photos img { flex: 0 0 100%; width: 100%; height: 100%; object-fit: cover; scroll-snap-align: start; display: block; }
.zone { position: absolute; left: 0; right: 0; bottom: 0; height: var(--zone); padding: 8px 16px 0; background: #fff; transition: height .25s ease; }
.dots { height: 24px; display: flex; justify-content: center; align-items: center; gap: 6px; margin-bottom: 8px; }
.dot { width: 6px; height: 6px; border-radius: 3px; background: var(--card-disabled); transition: transform .2s, background .2s; }
.dot.on { background: var(--card-secondary); transform: scale(1.4); }
.desc { margin: 0; font: 16px/20px Roboto, sans-serif; white-space: pre-wrap; overflow: hidden;
  display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; cursor: pointer; }
.card.open .desc { -webkit-line-clamp: 10; }
.date { position: absolute; left: 16px; bottom: 16px; height: 20px; font: 16px/20px Roboto, sans-serif; color: var(--card-secondary); }

.who { color: var(--grey); margin: 12px 0 0; }
.buttons { display: flex; flex-direction: column; gap: 4px; margin-top: 16px; }
a.button { display: flex; align-items: center; justify-content: center; height: 44px; text-decoration: none;
  font: 20px RobotoCondensed, sans-serif; border-radius: 2px; background: var(--secondary); color: #fff; }
a.button.primary { background: var(--trade); color: #000; }
.about { color: var(--grey); margin-top: 24px; }
</style></head>
<body><main>
<p class="brand">WIN-WIN</p>
{% if post %}
<div class="card" id="card">
  <div class="header">
    <h1 class="title">{{ post.title }}</h1>
    <!-- arrows-rotate, Font Awesome Free 6 (fontawesome.com), CC BY 4.0: the app's icon -->
    <svg class="icon" viewBox="0 0 512 512" fill="currentColor" aria-hidden="true"><path d="M105.1 202.6c7.7-21.8 20.2-42.3 37.8-59.8c62.5-62.5 163.8-62.5 226.3 0L386.3 160 352 160c-17.7 0-32 14.3-32 32s14.3 32 32 32l111.5 0c0 0 0 0 0 0l.4 0c17.7 0 32-14.3 32-32l0-112c0-17.7-14.3-32-32-32s-32 14.3-32 32l0 35.2L414.4 97.6c-87.5-87.5-229.3-87.5-316.8 0C73.2 122 55.6 150.7 44.8 181.4c-5.9 16.7 2.9 34.9 19.5 40.8s34.9-2.9 40.8-19.5zM39 289.3c-5 1.5-9.8 4.2-13.7 8.2c-4 4-6.7 8.8-8.1 14c-.3 1.2-.6 2.5-.8 3.8c-.3 1.7-.4 3.4-.4 5.1L16 432c0 17.7 14.3 32 32 32s32-14.3 32-32l0-35.1 17.6 17.5c0 0 0 0 0 0c87.5 87.4 229.3 87.4 316.7 0c24.4-24.4 42.1-53.1 52.9-83.8c5.9-16.7-2.9-34.9-19.5-40.8s-34.9 2.9-40.8 19.5c-7.7 21.8-20.2 42.3-37.8 59.8c-62.5 62.5-163.8 62.5-226.3 0l-.1-.1L125.6 352l34.4 0c17.7 0 32-14.3 32-32s-14.3-32-32-32L48.4 288c-1.6 0-3.2 .1-4.8 .3s-3.1 .5-4.6 1z"/></svg>
  </div>
  <div class="photos" id="photos">
    {% for src in post.photos %}<img src="{{ src }}" alt="{{ post.title }}{% if post.photos|length > 1 %}, photo {{ loop.index }}{% endif %}">{% endfor %}
  </div>
  <div class="zone">
    <div class="dots" id="dots">{% if post.photos|length > 1 %}{% for src in post.photos %}<span class="dot{{ ' on' if loop.first }}"></span>{% endfor %}{% endif %}</div>
    {% if post.description %}<p class="desc" id="desc">{{ post.description }}</p>{% endif %}
  </div>
  {% if post.date %}<span class="date">{{ post.date }}</span>{% endif %}
</div>
<p class="who">{{ post.first_name }} is trading this on Win-Win.</p>
<div class="buttons">
  <a class="button primary" href="{{ open_url }}">OPEN IN WIN-WIN</a>
  {% if store_url %}<a class="button" href="{{ store_url }}">GET WIN-WIN</a>{% endif %}
</div>
<p class="about">Win-Win: trade what you have for what you want, with people nearby. No money needed.</p>
<script nonce="{{ nonce }}">
(function () {
  var card = document.getElementById('card'), photos = document.getElementById('photos');
  var dots = document.querySelectorAll('#dots .dot'), desc = document.getElementById('desc');
  // Opened, the bottom zone grows to fit the text (up to 10 lines) and the photo gives way.
  if (desc) desc.addEventListener('click', function () {
    var open = card.classList.toggle('open');
    card.style.setProperty('--zone', open ? (desc.offsetTop + desc.scrollHeight + 44) + 'px' : '');
  });
  if (dots.length < 2) return;
  function shown() { return Math.round(photos.scrollLeft / photos.clientWidth); }
  photos.addEventListener('scroll', function () {
    var i = shown();
    dots.forEach(function (d, j) { d.classList.toggle('on', i === j); });
  });
  // A tap shows the next photo, as in the app (back to the first after the last).
  photos.addEventListener('click', function () {
    var next = (shown() + 1) % dots.length;
    photos.scrollTo({ left: next * photos.clientWidth, behavior: 'smooth' });
  });
})();
</script>
{% else %}
<div class="card">
  <div class="header"><h1 class="title">No longer available</h1></div>
  <div class="photos"></div>
  <div class="zone"><p class="desc">This item isn't on Win-Win any more. It may have been traded or taken down.</p></div>
</div>
{% if store_url %}<div class="buttons"><a class="button" href="{{ store_url }}">GET WIN-WIN</a></div>{% endif %}
{% endif %}
</main></body></html>"""

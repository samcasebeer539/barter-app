"""Shared post links (routes/share/route.py): the public page and the
universal-links file."""
import pytest
from bson import ObjectId


@pytest.fixture
def client():
    from init import app
    return app.test_client()


def test_a_shared_post_shows_its_photo_title_and_first_name_only(client, user, post):
    bob = user("bob", last_name="Smith", email="bob@example.com")
    lamp = post(bob, "Brass <lamp>", description="Works great", photos=["https://img.example/lamp.jpg"])
    response = client.get(f"/p/{lamp}")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert '<meta property="og:title" content="Brass &lt;lamp&gt;">' in html  # escaped
    assert '<meta property="og:image" content="https://img.example/lamp.jpg">' in html
    assert "Bob is trading this" in html and "Works great" in html
    assert "Smith" not in html and "bob@example.com" not in html  # nothing private
    assert f'href="barterapp://p/{lamp}"' in html
    assert "Get Win-Win" not in html  # no store link until APP_STORE_URL is set


def test_no_sign_in_needed(client, user, post):
    lamp = post(user("bob"), "Lamp")
    assert client.get(f"/p/{lamp}").status_code == 200  # no Authorization header


@pytest.mark.parametrize("gone", [{"traded": True}, {"removed": True}, {"owner_banned": True}])
def test_a_post_thats_gone_says_so(client, user, post, db, gone):
    lamp = post(user("bob"), "Lamp")
    db.posts_collection.update_one({"_id": lamp}, {"$set": gone})
    response = client.get(f"/p/{lamp}")
    assert response.status_code == 404
    html = response.get_data(as_text=True)
    assert "No longer available" in html and "Lamp" not in html


def test_missing_or_malformed_ids_and_banned_owners(client, user, post, db):
    assert client.get(f"/p/{ObjectId()}").status_code == 404
    assert client.get("/p/not-an-id").status_code == 404
    bob = user("bob")
    lamp = post(bob, "Lamp")
    db.user_data_collection.update_one({"_id": bob["_id"]}, {"$set": {"banned": True}})
    assert client.get(f"/p/{lamp}").status_code == 404


def test_the_store_button_once_listed(client, user, post, monkeypatch):
    monkeypatch.setenv("APP_STORE_URL", "https://apps.apple.com/app/id123")
    lamp = post(user("bob"), "Lamp")
    assert 'href="https://apps.apple.com/app/id123">Get Win-Win' in client.get(f"/p/{lamp}").get_data(as_text=True)


def test_the_universal_links_file(client, monkeypatch):
    monkeypatch.delenv("APPLE_TEAM_ID", raising=False)
    assert client.get("/.well-known/apple-app-site-association").status_code == 404
    monkeypatch.setenv("APPLE_TEAM_ID", "4N99H93357")
    response = client.get("/.well-known/apple-app-site-association")
    assert response.status_code == 200 and response.mimetype == "application/json"
    assert response.get_json() == {"applinks": {"details": [
        {"appIDs": ["4N99H93357.digital.samart.winwin"], "components": [{"/": "/p/*"}]}]}}


def test_opening_a_post_says_whether_its_yours(api, user, post):
    # A shared link to your own post opens your profile in the app.
    user("alice")
    lamp = post(user("bob"), "Lamp")
    assert api.get(f"/dev/feed/{lamp}", as_="bob")[1]["mine"] is True
    assert api.get(f"/dev/feed/{lamp}", as_="alice")[1]["mine"] is False

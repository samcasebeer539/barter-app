"""Accounts whose email isn't verified yet can sign up, read their own profile
and delete themselves. Everything else is refused until they verify."""
import pytest

import conftest
from helpers import TERMS_VERSION


@pytest.fixture(autouse=True)
def _everyone_verified_again():
    yield
    conftest.unverified_uids.clear()


def test_an_unverified_account_can_make_its_profile(api, db):
    conftest.unverified_uids.add("newbie")
    status, _ = api.post("/dev/create_user", as_="newbie",
                         json={"firstName": "Ana", "lastName": "Ruiz", "acceptedTermsVersion": TERMS_VERSION})
    assert status == 201
    assert db.user_data_collection.count_documents({"firebase_uid": "newbie"}) == 1


def test_an_unverified_account_can_read_its_own_profile(api, user):
    user("alice")
    conftest.unverified_uids.add("alice")
    assert api.get("/dev/user_data", as_="alice")[0] == 200


@pytest.mark.parametrize("path", ["/dev/feed", "/dev/posts", "/dev/profile_page",
                                  "/dev/trades/open_tab", "/dev/trades/incoming_queries"])
def test_an_unverified_account_is_refused_everywhere_else(api, user, path):
    user("alice")
    conftest.unverified_uids.add("alice")
    status, body = api.get(path, as_="alice")
    assert status == 403
    assert body["emailNotVerified"] is True  # the app can tell this apart from other 403s


def test_an_unverified_account_cant_send_anything_either(api, user):
    user("alice")
    conftest.unverified_uids.add("alice")
    status, body = api.post("/dev/trades/query", as_="alice", json={})
    assert status == 403 and body["emailNotVerified"] is True  # refused before the body is even looked at


def test_an_unverified_account_can_still_delete_itself(api, user, db):
    alice = user("alice")
    conftest.unverified_uids.add("alice")
    assert api.delete("/dev/account", as_="alice")[0] == 200
    assert db.user_data_collection.find_one({"_id": alice["_id"]}) is None


def test_verifying_opens_everything_up(api, user):
    user("alice")
    conftest.unverified_uids.add("alice")
    assert api.get("/dev/feed", as_="alice")[0] == 403
    conftest.unverified_uids.discard("alice")  # the link was tapped and the token refreshed
    assert api.get("/dev/feed", as_="alice")[0] == 200


def test_a_request_with_no_token_is_still_401_not_403(api):
    assert api.get("/dev/feed", as_=None)[0] == 401

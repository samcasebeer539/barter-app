"""create_user input checks that go beyond the basics: the body must be a JSON
object, names can't hide characters, and ordinary names are kept as typed."""
import pytest

from helpers import TERMS_VERSION


def sign_up(api, **fields):
    body = {"firstName": "Ana", "lastName": "Ruiz", "acceptedTermsVersion": TERMS_VERSION, **fields}
    return api.post("/dev/create_user", as_="newbie", json=body)


def no_account(db):
    return db.user_data_collection.count_documents({"firebase_uid": "newbie"}) == 0


@pytest.mark.parametrize("body", [[], ["Ana"], "Ana", 7])
def test_body_must_be_a_json_object(api, db, body):
    assert api.post("/dev/create_user", as_="newbie", json=body)[0] == 400
    assert no_account(db)


@pytest.mark.parametrize("value", [{"$ne": ""}, ["Ana"], 42, True])
@pytest.mark.parametrize("field", ["firstName", "lastName"])
def test_names_must_be_text(api, db, field, value):
    assert sign_up(api, **{field: value})[0] == 400
    assert no_account(db)


@pytest.mark.parametrize("name", [
    "Ana\x00",          # NUL
    "Ana\x07",          # bell
    "A\u202ena",        # right-to-left override
    "An\u200ba",        # zero-width space (also a way to sneak a word past the language filter)
    "\ufeffAna",        # byte-order mark
])
def test_names_with_hidden_characters_are_refused(api, db, name):
    assert sign_up(api, firstName=name)[0] == 400
    assert no_account(db)


@pytest.mark.parametrize("raw, stored", [
    ("José", "José"),
    ("  Zoë   Quinn ", "Zoë Quinn"),      # extra spaces collapsed
    ("Ana\tMaría", "Ana María"),          # a tab becomes a space
    ("李小龍", "李小龍"),
    ("O'Brien", "O'Brien"),
    ("Anne-Marie", "Anne-Marie"),
    ("$mith", "$mith"),                   # a "$" inside a string value is harmless
])
def test_ordinary_names_are_kept(api, db, raw, stored):
    assert sign_up(api, firstName=raw)[0] == 201
    assert db.user_data_collection.find_one({"firebase_uid": "newbie"})["first_name"] == stored


def test_extra_fields_in_the_body_are_never_stored(api, db):
    status, _ = sign_up(api, is_admin=True, rating=5, firebase_uid="someone-else")
    assert status == 201
    doc = db.user_data_collection.find_one({"firebase_uid": "newbie"})
    assert doc.get("is_admin") is None and doc.get("rating") is None
    assert doc["firebase_uid"] == "newbie"


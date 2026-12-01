"""Traded posts: who can still see or touch them, and two deals racing for
the same post."""
from models.game import Game

ACCEPT = "/dev/trades/trade_details/accept"


def _ready_to_close(game, turn, initiator, receiver, target, **kw):
    gid = game(initiator, receiver, target, phase="close", turn=receiver, **kw)
    turn(gid, "where", initiator, location={"id": "x", "name": "Library"})
    turn(gid, "when", initiator, proposed_at=None, proposed_time="Sat")
    return gid


# ── questions ────────────────────────────────────────────────────────────────

def test_you_cant_ask_about_a_post_thats_been_traded(api, user, post, game, db):
    alice, bob, _cara = user("alice"), user("bob"), user("cara")
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    deal = game(bob, alice, lamp, phase="agreed", initiator_cards=[chair])
    Game.get(deal).claim_cards()
    status, body = api.post("/dev/trades/query", as_="cara", json={"targetPostId": str(lamp), "message": "Still there?"})
    assert status == 409 and "traded" in body["error"]
    assert db.games_collection.count_documents({"target_post_id": lamp}) == 1   # no new game


# ── two deals, one post ──────────────────────────────────────────────────────

def test_only_one_deal_can_claim_a_post(user, post, game, db):
    alice, bob, cara = user("alice"), user("bob"), user("cara")
    lamp, chair, rug = post(alice, "Lamp"), post(bob, "Chair"), post(cara, "Rug")
    a = Game.get(game(bob, alice, lamp, phase="close", initiator_cards=[chair]))
    b = Game.get(game(cara, alice, lamp, phase="close", initiator_cards=[rug]))
    assert a.claim_cards() is True
    assert b.claim_cards() is False          # the lamp is a's
    posts = {p["_id"]: p for p in db.posts_collection.find()}
    assert posts[lamp]["traded_in"] == a._id and posts[chair]["traded_in"] == a._id
    assert "traded" not in posts[rug]        # b let go of what it had claimed

    b.release_cards()                        # calling b off never frees a's posts
    assert db.posts_collection.find_one({"_id": lamp})["traded_in"] == a._id
    a.release_cards()
    assert db.posts_collection.count_documents({"traded": True}) == 0


def test_posts_marked_before_traded_in_existed_are_still_released(user, post, game, db):
    alice, bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp", traded=True)  # old-style mark, no traded_in
    deal = Game.get(game(bob, alice, lamp, phase="agreed"))
    deal.release_cards()
    assert "traded" not in db.posts_collection.find_one({"_id": lamp})


def test_the_deal_that_agrees_second_is_refused_and_takes_nothing(api, user, post, game, turn, db, phase_of):
    # Another deal took the lamp a moment ago (its "decline everyone else"
    # step hasn't reached this game yet).
    alice, bob, cara = user("alice"), user("bob"), user("cara")
    lamp, chair, rug = post(alice, "Lamp"), post(bob, "Chair"), post(cara, "Rug")
    winner = game(bob, alice, lamp, phase="agreed", initiator_cards=[chair])
    Game.get(winner).claim_cards()
    loser = _ready_to_close(game, turn, cara, alice, lamp, initiator_cards=[rug])
    assert api.post(ACCEPT, as_="alice", json={"gameId": str(loser)})[0] == 200   # first accept: no claim yet
    status, body = api.post(ACCEPT, as_="cara", json={"gameId": str(loser)})
    assert status == 409 and "just traded" in body["error"]
    assert phase_of(loser) == "close"
    assert db.posts_collection.find_one({"_id": lamp})["traded_in"] == winner
    assert "traded" not in db.posts_collection.find_one({"_id": rug})


def test_a_deal_called_off_after_agreeing_frees_its_posts(api, user, post, game, turn, db):
    alice, bob = user("alice"), user("bob")
    lamp, chair = post(alice, "Lamp"), post(bob, "Chair")
    gid = _ready_to_close(game, turn, bob, alice, lamp, initiator_cards=[chair])
    assert api.post(ACCEPT, as_="alice", json={"gameId": str(gid)})[0] == 200
    assert api.post(ACCEPT, as_="bob", json={"gameId": str(gid)})[0] == 200
    assert db.posts_collection.count_documents({"traded_in": gid}) == 2
    assert api.post("/dev/block", as_="alice", json={"userId": str(bob["_id"])})[0] in (200, 201)
    assert db.posts_collection.count_documents({"traded": True}) == 0


# ── on your own profile ──────────────────────────────────────────────────────

def test_completed_trades_leave_your_profile_but_stay_in_history(api, user, post, game, db):
    alice, bob = user("alice"), user("bob")
    lamp, vase, chair = post(alice, "Lamp"), post(alice, "Vase"), post(bob, "Chair")
    post(alice, "Desk")
    done = game(bob, alice, lamp, phase="completed", initiator_cards=[chair])
    game(bob, alice, vase, phase="agreed")       # meetup still to come: stays, locked
    mine = {p["post_title"]: p for p in api.get("/dev/posts", as_="alice")[1]}
    assert set(mine) == {"Vase", "Desk"}
    assert (mine["Vase"]["in_trade"], mine["Desk"]["in_trade"]) == (True, False)
    page = api.get("/dev/profile_page", as_="alice")[1]
    assert {p["post_title"] for p in page["posts"]} == {"Vase", "Desk"}
    # Still can't be edited or deleted (by id).
    assert api.patch(f"/dev/posts/{lamp}", as_="alice", json={"post_title": "x"})[0] == 409
    assert api.delete(f"/dev/posts/{lamp}", as_="alice")[0] == 409
    # ACCEPTED TRADES still shows it.
    tab = api.get("/dev/trades/close_tab?history=1", as_="alice")[1]
    [accepted] = tab["completed"]
    assert accepted["gameId"] == str(done)
    assert "Lamp" in {p["name"] for p in accepted["player"]["posts"]}


def test_traded_posts_dont_count_toward_the_post_limit(api, user, post, game, db, monkeypatch):
    import routes.dev.posts.route as route
    monkeypatch.setattr(route, "MAX_POSTS", 2)
    alice, bob = user("alice"), user("bob")
    lamp = post(alice, "Lamp")
    post(alice, "Vase")
    assert api.post("/dev/posts", as_="alice", json={"post_title": "Third"})[0] == 400
    game(bob, alice, lamp, phase="completed")
    assert api.post("/dev/posts", as_="alice", json={"post_title": "Third"})[0] == 201


def test_a_post_marked_traded_is_locked_even_without_a_game_saying_so(api, user, post):
    alice = user("alice")
    lamp = post(alice, "Lamp", traded=True)
    assert api.get("/dev/posts", as_="alice")[1][0]["in_trade"] is True
    assert api.delete(f"/dev/posts/{lamp}", as_="alice")[0] == 409
    assert api.patch(f"/dev/posts/{lamp}", as_="alice", json={"post_title": "x"})[0] == 409

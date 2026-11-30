"""Rate limits (rate_limits.py): per signed-in user, tighter for spam-prone
moves, by IP for sign-up, and never for the health check."""
import pytest

from rate_limits import limiter


@pytest.fixture(autouse=True)
def limits_on():
    limiter.enabled = True
    limiter.reset()
    yield
    limiter.reset()
    limiter.enabled = False


def test_each_signed_in_user_has_their_own_allowance(api, user):
    _alice, _bob, eve = user("alice"), user("bob"), user("eve")
    report = {"userId": str(eve["_id"]), "reason": "spam"}
    # REPORTS is 20 an hour: the 21st from Alice is refused...
    codes = [api.post("/dev/report", as_="alice", json=report)[0] for _ in range(21)]
    assert codes[:20] == [codes[0]] * 20 and codes[0] < 400
    status, body = api.post("/dev/report", as_="alice", json=report)
    assert status == 429 and "Too many requests" in body["error"]
    # ...but Bob's are counted separately.
    assert api.post("/dev/report", as_="bob", json=report)[0] < 400


def test_the_429_is_json_with_retry_headers(api, user):
    user("alice")
    for _ in range(30):
        api.post("/dev/posts", as_="alice", json={"post_title": "x"})
    status, body = api.post("/dev/posts", as_="alice", json={"post_title": "x"})
    assert status == 429 and body == {"error": "Too many requests. Wait a moment and try again."}
    assert "Retry-After" in api.last.headers


def test_everyday_reads_have_lots_of_room(api, user):
    user("alice")
    assert all(api.get("/dev/posts", as_="alice")[0] == 200 for _ in range(100))


def test_sign_ups_are_counted_by_ip(api):
    codes = [api.post("/dev/create_user", as_=f"new{i}", json={"firstName": "A", "lastName": "B", "acceptedTermsVersion": 2})[0] for i in range(11)]
    assert codes[:10].count(429) == 0 and codes[10] == 429   # 10 an hour from one address


def test_the_health_check_is_never_limited(api):
    assert all(api.get("/health")[0] == 200 for _ in range(150))


def test_behind_cloudflare_sign_ups_are_counted_by_the_visitors_address(api, monkeypatch):
    import rate_limits
    monkeypatch.setattr(rate_limits, "CLIENT_IP_HEADER", "CF-Connecting-IP")

    def sign_up(i, ip):
        return api.client.post(
            "/dev/create_user",
            json={"firstName": "A", "lastName": "B", "acceptedTermsVersion": 2},
            headers={"Authorization": f"Bearer new{ip}-{i}", "CF-Connecting-IP": ip},
        ).status_code

    # Everyone arrives from the same Cloudflare server (the connection), but
    # each visitor has their own allowance.
    assert [sign_up(i, "203.0.113.1") for i in range(11)][-1] == 429
    assert sign_up(0, "203.0.113.2") == 201

import pytest
from sqlalchemy import select

from app.config import Settings
from app.models import OtpCode, RefreshToken
from app.phones import normalize_phone

PHONE = "01012345678"


@pytest.mark.parametrize("raw", ["01012345678", "+201012345678", "00201012345678", "201012345678",
                                 "010 1234 5678", "٠١٠١٢٣٤٥٦٧٨"])
def test_phone_normalized(raw):
    assert normalize_phone(raw) == PHONE


@pytest.mark.parametrize("raw", ["", "01312345678", "0101234567", "010123456789", "+9661012345678", "abc"])
def test_phone_rejected(raw):
    assert normalize_phone(raw) is None


async def _request(client, phone=PHONE):
    return await client.post("/auth/otp/request", json={"phone": phone})


async def _verify(client, code):
    return await client.post("/auth/otp/verify", json={"phone": PHONE, "code": code})


def _wrong(code):
    return "000000" if code != "000000" else "111111"


async def test_login_stores_hashes_only_and_code_is_single_use(app, client):
    assert (await _request(client, "+201012345678")).status_code == 204
    phone, code = app.state.v2.sent_otps[-1]
    assert phone == PHONE and len(code) == 6 and code.isdigit()
    first = (await _verify(client, code)).json()
    assert first["is_new"] is True
    assert (await _verify(client, code)).status_code == 400
    async with app.state.sessionmaker() as db:
        assert (await db.scalar(select(OtpCode.code_hash))) != code
        assert (await db.scalar(select(RefreshToken.token_hash))) != first["refresh_token"]
    await _request(client)
    assert (await _verify(client, app.state.v2.sent_otps[-1][1])).json()["is_new"] is False


async def test_invalid_phone_message_is_arabic(client):
    r = await _request(client, "123")
    assert r.status_code == 422 and "الموبايل" in r.json()["detail"]


async def test_code_expires(app, client, time):
    await _request(client)
    time.advance(minutes=5, seconds=1)
    assert (await _verify(client, app.state.v2.sent_otps[-1][1])).status_code == 400


async def test_five_attempts(app, client):
    await _request(client)
    code = app.state.v2.sent_otps[-1][1]
    for _ in range(5):
        assert (await _verify(client, _wrong(code))).status_code == 400
    assert (await _verify(client, code)).status_code == 429


async def test_three_sends_per_window(client, time):
    for _ in range(3):
        assert (await _request(client)).status_code == 204
    assert (await _request(client, "+201012345678")).status_code == 429
    assert (await _request(client, "01112345678")).status_code == 204
    time.advance(minutes=15, seconds=1)
    assert (await _request(client)).status_code == 204


async def test_failed_send_does_not_count(app, client):
    app.state.v2.fail = True
    for _ in range(4):
        assert (await _request(client)).status_code == 502
    app.state.v2.fail = False
    assert (await _request(client)).status_code == 204


async def test_refresh_rotates_and_logout_revokes(user, client, time):
    old = user.tokens["refresh_token"]
    new = (await client.post("/auth/refresh", json={"refresh_token": old})).json()["refresh_token"]
    assert new != old
    time.advance(seconds=61)
    assert (await client.post("/auth/refresh", json={"refresh_token": old})).status_code == 401
    assert (await client.post("/auth/logout", json={"refresh_token": new})).status_code == 204
    assert (await client.post("/auth/refresh", json={"refresh_token": new})).status_code == 401


async def test_refresh_reply_lost_works_again_for_a_minute(user, client, time):
    old = {"refresh_token": user.tokens["refresh_token"]}
    assert (await client.post("/auth/refresh", json=old)).status_code == 200
    time.advance(seconds=40)
    again = await client.post("/auth/refresh", json=old)
    assert again.status_code == 200
    assert (await client.post("/auth/refresh", json={
        "refresh_token": again.json()["refresh_token"]})).status_code == 200
    time.advance(seconds=21)  # the second use did not extend the minute
    assert (await client.post("/auth/refresh", json=old)).status_code == 401


async def test_refresh_and_access_expiry(user, client, time):
    time.advance(minutes=31)
    assert (await user.call("GET", "/me")).status_code == 401
    time.advance(days=60)
    r = await client.post("/auth/refresh", json={"refresh_token": user.tokens["refresh_token"]})
    assert r.status_code == 401


REVIEW = {"review_phone": "+201900000000", "review_otp": "482913"}


def _enable_review(app, **values):
    config = app.state.settings
    app.state.settings = Settings(_env_file=None, **{**config.model_dump(), **values})


async def test_review_login_sends_nothing_and_accepts_only_its_code(app, client, caplog):
    _enable_review(app, **REVIEW)
    phone = "01900000000"
    assert (await _request(client, phone)).status_code == 204
    assert app.state.v2.sent_otps == []

    def verify(code):
        return client.post("/auth/otp/verify", json={"phone": phone, "code": code})

    assert (await verify("000000")).status_code == 400
    assert (await verify("482913")).status_code == 200
    assert (await verify("482913")).status_code == 400  # single use, like any code
    assert "store review login: code accepted" in caplog.text
    assert "482913" not in caplog.text


async def test_review_login_is_rate_limited(app, client):
    _enable_review(app, **REVIEW)
    phone = "01900000000"
    await _request(client, phone)
    for _ in range(5):
        r = await client.post("/auth/otp/verify", json={"phone": phone, "code": "000000"})
        assert r.status_code == 400
    r = await client.post("/auth/otp/verify", json={"phone": phone, "code": "482913"})
    assert r.status_code == 429
    for expected in (204, 204, 429):
        assert (await _request(client, phone)).status_code == expected


async def test_review_login_leaves_other_phones_alone(app, client):
    _enable_review(app, **REVIEW)
    await _request(client)
    assert app.state.v2.sent_otps[-1][0] == PHONE
    # Other made-up numbers stay invalid.
    assert (await _request(client, "01900000001")).status_code == 422


@pytest.mark.parametrize("values", [{}, {"review_phone": "01900000000"}, {"review_otp": "482913"}])
async def test_review_login_needs_both_settings(app, client, values):
    _enable_review(app, **values)
    assert (await _request(client, "01900000000")).status_code == 422
    assert app.state.v2.sent_otps == []


@pytest.mark.parametrize("values", [{"review_phone": "123"}, {"review_phone": "01012345678"}, {"review_otp": "12345"}, {"review_otp": "abcdef"}])
def test_review_settings_are_validated(values):
    with pytest.raises(ValueError):
        Settings(_env_file=None, jwt_secret="x" * 40, **values)

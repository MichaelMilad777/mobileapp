from sqlalchemy import select

from app import profiles
from app.models import ProfileVersion

from .conftest import PROFILE


async def test_consent_required_first_time_only(user):
    r = await user.call("PUT", "/me/profile", json={**PROFILE, "health_consent": False})
    assert r.status_code == 400
    first = await user.profile()
    second = await user.profile(health_consent=False, weight_kg=78)
    assert second["data"]["health_consent_at"] == first["data"]["health_consent_at"]


async def test_versions_are_appended_and_revert_copies(app, user):
    await user.profile()
    await user.profile(weight_kg=75)
    history = (await user.call("GET", "/me/profile/history")).json()
    assert [h["version"] for h in history] == [2, 1]
    assert history[0]["changed_fields"] == ["weight_kg"]
    assert history[0]["changes"]["weight_kg"] == {"old": 80, "new": 75}

    async with app.state.sessionmaker() as db:
        row = await profiles.revert_to(db, user.id, 1, changed_by=9)
        await db.commit()
        assert (row.version, row.source, row.changed_by, row.data["weight_kg"]) == (3, "crm", 9, 80)
        rows = list(await db.scalars(select(ProfileVersion).order_by(ProfileVersion.version)))
        assert [r.data["weight_kg"] for r in rows] == [80, 75, 80]
        assert [r.is_current for r in rows] == [False, False, True]
    assert (await user.call("GET", "/me")).json()["profile"]["version"] == 3


async def test_male_fields_cleared_and_pregnancy_needs_month(user):
    saved = await user.profile(gender="male", pregnant=True, pregnancy_month=3)
    assert saved["data"]["pregnant"] is False and saved["data"]["pregnancy_month"] is None
    r = await user.call("PUT", "/me/profile", json={**PROFILE, "pregnant": True})
    assert r.status_code == 422


async def test_tracking_summary(user, time):
    await user.profile()
    await user.call("POST", "/tracking/water", json={"ml": 250})
    r = await user.call("POST", "/tracking/water", json={"ml": 500})
    assert r.json()["ml"] == 750
    today = r.json()["day"]
    for steps, source in ((1000, "health"), (4000, "health"), (3000, "manual")):
        await user.call("POST", "/tracking/steps/sync",
                        json={"days": [{"day": today, "steps": steps}], "source": source})
    assert (await user.call("POST", "/tracking/weight", json={"weight_kg": 79})).status_code == 201
    summary = (await user.call("GET", "/tracking/summary")).json()
    assert summary["water_today_ml"] == 750 and summary["steps_today"] == 4000
    assert summary["last_weight"]["weight_kg"] == 79 and summary["bmi"] == 29.0
    assert len((await user.call("GET", f"/tracking/weight?from={today}&to={today}")).json()) == 1

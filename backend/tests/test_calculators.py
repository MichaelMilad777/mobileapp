from app import calculators as calc
from app.models import Food

from .conftest import PROFILE


def test_formulas():
    assert calc.bmi(80, 165) == 29.4
    ideal = calc.ideal_weight(180, "male")
    assert (ideal["min_kg"], ideal["max_kg"], ideal["devine_kg"]) == (59.9, 80.7, 75.0)
    result = calc.daily_calories(30, "male", 80, 180, 1.55)
    assert result == {"bmr": 1780, "daily_need": 2759, "weight_loss_target": 2259}


def test_calorie_floor():
    assert calc.daily_calories(60, "female", 45, 150, 1.2)["weight_loss_target"] == 1200
    assert calc.daily_calories(80, "male", 50, 155, 1.2)["weight_loss_target"] == 1500


def test_caution_note():
    assert calc.caution_note() is None
    assert calc.caution_note(diseases="  ") is None
    assert calc.caution_note(diseases="لا يوجد") is None
    assert calc.caution_note(diseases="لا يوجد", daily_medications="x") == calc.CAUTION_NOTE
    for kw in ({"pregnant": True}, {"breastfeeding": True}, {"diseases": "سكر"}, {"daily_medications": "x"}):
        assert calc.caution_note(**kw) == calc.CAUTION_NOTE


async def test_endpoints(app, user):
    body = {"age": 30, "gender": "female", "weight_kg": 80, "height_cm": 165, "activity_factor": 1.2}
    r = await user.call("POST", "/calc/daily-calories", json=body)
    assert r.status_code == 200 and r.json()["caution_note"] is None
    assert (await user.call("POST", "/calc/daily-calories", json={**body, "activity_factor": 2})).status_code == 422
    await user.profile(diseases="لا يوجد")
    r = await user.call("POST", "/calc/bmi", json={"weight_kg": 80, "height_cm": PROFILE["height_cm"]})
    assert r.json()["caution_note"] is None
    # A health flag in the saved profile is enough.
    await user.profile(diseases="ضغط")
    r = await user.call("POST", "/calc/bmi", json={"weight_kg": 80, "height_cm": PROFILE["height_cm"]})
    assert r.json()["caution_note"] == calc.CAUTION_NOTE

    async with app.state.sessionmaker() as db:
        db.add(Food(id=1, name_ar="رز", category="نشويات", serving_grams=150, calories=200, protein_g=4))
        await db.commit()
    r = await user.call("POST", "/calc/food-calories", json={"items": [{"food_id": 1, "grams": 300}]})
    assert r.json()["totals"]["calories"] == 400 and r.json()["totals"]["protein_g"] == 8
    r = await user.call("POST", "/calc/food-calories", json={"items": [{"food_id": 2, "grams": 1}]})
    assert r.status_code == 404
    assert (await user.call("GET", "/foods?q=رز")).json()[0]["name_ar"] == "رز"
    assert (await user.call("GET", "/foods?q=%25")).json() == []

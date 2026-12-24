"""Pure functions. Results are guidance only."""

ACTIVITY_FACTORS = (1.2, 1.375, 1.55, 1.725, 1.9)
NO_DISEASES = "لا يوجد"  # what the app sends when the user picks "no diseases"
CAUTION_NOTE = "الحساب ده استرشادي، ولحالتك يُفضَّل الرجوع لمختص قبل أي نظام."


def caution_note(*, pregnant: bool = False, breastfeeding: bool = False,
                 diseases: str | None = None, daily_medications: str | None = None) -> str | None:
    has_disease = (diseases or "").strip() not in ("", NO_DISEASES)
    if pregnant or breastfeeding or has_disease or (daily_medications or "").strip():
        return CAUTION_NOTE
    return None


def bmi(weight_kg: float, height_cm: float) -> float:
    return round(weight_kg / (height_cm / 100) ** 2, 1)


def bmi_category(value: float) -> str:
    if value < 18.5:
        return "أقل من الطبيعي"
    if value < 25:
        return "وزن طبيعي"
    if value < 30:
        return "وزن زائد"
    return "سمنة"


def ideal_weight(height_cm: float, gender: str) -> dict:
    squared = (height_cm / 100) ** 2
    inches_over_5ft = height_cm / 2.54 - 60
    devine = (50 if gender == "male" else 45.5) + 2.3 * inches_over_5ft
    return {"min_kg": round(18.5 * squared, 1), "max_kg": round(24.9 * squared, 1),
            "devine_kg": round(devine, 1)}


def daily_calories(age: int, gender: str, weight_kg: float, height_cm: float, activity_factor: float) -> dict:
    """Mifflin-St Jeor."""
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if gender == "male" else -161)
    need = bmr * activity_factor
    floor = 1500 if gender == "male" else 1200
    return {"bmr": round(bmr), "daily_need": round(need), "weight_loss_target": round(max(need - 500, floor))}


def food_calories(items: list[tuple[dict, float]]) -> dict:
    """items: (food values per serving_grams, or per 100 g when empty; grams eaten)."""
    keys = ("calories", "protein_g", "carbs_g", "fat_g", "fiber_g")
    totals = dict.fromkeys(keys, 0.0)
    lines = []
    for food, grams in items:
        factor = grams / (food.get("serving_grams") or 100)
        for key in keys:
            totals[key] += (food.get(key) or 0) * factor
        lines.append({"food_id": food["id"], "name_ar": food["name_ar"], "grams": grams,
                      "calories": round(food["calories"] * factor, 1)})
    return {"items": lines, "totals": {k: round(v, 1) for k, v in totals.items()}}

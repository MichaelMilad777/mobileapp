from datetime import date


def insight(last_period_start: date, cycle_length: int, period_length: int, today: date) -> dict:
    elapsed = max((today - last_period_start).days, 0)
    day = elapsed % cycle_length + 1
    ovulation = cycle_length - 14
    if day <= period_length:
        phase, level, text = ("menstrual", "medium",
                              "أيام الدورة: ممكن يكون في احتباس مياه بيقل تدريجياً، فمتقلقيش من رقم الميزان.")
    elif day > cycle_length - 7:
        phase, level, text = ("premenstrual", "high",
                              "الأسبوع اللي قبل الدورة: متوقع احتباس مياه وزيادة مؤقتة في الوزن، ودي مش دهون.")
    elif abs(day - ovulation) <= 1:
        phase, level, text = ("ovulation", "medium",
                              "أيام التبويض: ممكن تلاحظي احتباس مياه خفيف.")
    elif day < ovulation:
        phase, level, text = ("follicular", "low",
                              "بعد الدورة: احتباس المياه قليل، وده وقت مناسب لمتابعة وزنك.")
    else:
        phase, level, text = ("luteal", "medium",
                              "بعد التبويض: ممكن احتباس المياه يزيد شوية بالتدريج.")
    return {"phase": phase, "cycle_day": day, "water_retention": level, "text": text,
            "days_to_next_period": cycle_length - day + 1}

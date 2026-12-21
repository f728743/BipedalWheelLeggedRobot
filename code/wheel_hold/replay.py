"""Проверка вклада Ki по записанной траектории, без подключения оборудования."""
import json
from pathlib import Path
from statistics import mean


def replay(log):
    rows = log["samples"]
    if log["mode"] != 3 or len(rows) < 2:
        raise ValueError("Нужна запись удержания")
    kp, _, ki = log["gains"]
    goal = rows[0]["goal"]
    integral = rows[0]["integral"]
    predicted = []
    observed = []
    for r in rows:
        if r["goal"] != goal or any(r["errors"]) or r["state"] != 8:
            raise ValueError("Изменение цели, ошибка или смена состояния")
    for a, b in zip(rows, rows[1:]):
        dt = b["t"] - a["t"]
        if not 0 < dt < .065:
            raise ValueError("Пропуск данных")
        # Интеграл скорости равен перемещению. Цель фиксирована.
        integral += ki*(kp*(goal-(a["pos"]+b["pos"])/2)*dt - (b["pos"]-a["pos"]))
        predicted.append(integral)
        observed.append(b["integral"])
    def rms(errors):
        return mean(e*e for e in errors)**.5
    return (rms(x-y for x, y in zip(predicted, observed)),
            rms(rows[0]["integral"]-y for y in observed))


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("Integral.json").read_text())
    print("СКО модели и постоянной добавки, Н·м", *replay(data))

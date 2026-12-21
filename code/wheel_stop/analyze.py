"""Анализ файлов без подключения платы. Время в секундах, угол в оборотах ротора."""
import csv
import json
from math import ceil, floor, isclose
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parents[2] / "docs/wheel-repeat"
cfg = json.loads((root / "Before.json").read_text())
with (root / "Single.csv").open() as f:
    rows = list(csv.DictReader(f))
after = json.loads((root / "After.json").read_text())["samples"]
zero = [float(r["pos"]) for r in rows if r["phase"] == "zero"][-10:]
base = mean(zero)
points = [(float(r["t"]), float(r["pos"])-base) for r in rows if r["phase"] != "zero"]
assert [r["phase"] for r in rows[-5:]] == ["pulse250"]*3 + ["rest250"]*2
assert len(points) == 5 and len(zero) == 10
assert all(r["state"] == 1 for r in after)
limit = .8 * cfg["axis0.controller.config.vel_limit_tolerance"]
hz = 168000000 / (2 * 3500 * 3)
step = cfg["axis0.encoder.config.bandwidth"]**2 / hz / cfg["axis0.encoder.config.cpr"]
print("Порог, шаг оценки, первая ступень выше порога, об/с", limit, step, (floor(limit/step)+1)*step)
assert all(isclose(float(r["vel"])/step, round(float(r["vel"])/step), abs_tol=1e-5) for r in rows)

(t1, p1), (t2, p2) = points[1:3]
threshold = .003
assert p1 < threshold < p2
speed = (p2-p1)/(t2-t1)
cross = t1 + (threshold-p1)/speed
end = mean(r["pos"] for r in after)-base
print("Интервал, мс / средняя скорость, об/с / задержка по интерполяции, мс",
      1000*(t2-t1), speed, 1000*(t2-cross))
print("Смещение сверх порога, после первого нулевого отсчёта, градусы",
      360*(p2-threshold), 360*(end-points[3][1]))
# Сценарий: постоянная скорость до снятия команды, затем постоянное замедление.
def stop(v, delay, coast):
    return 360*(threshold + v*(delay + coast/2))

assert isclose(stop(speed, t2-cross, 0), 360*p2)
print("Конечный угол, градусы. Столбцы — торможение за 0, 20, 40 мс")
for ms in (0, 5, 10, 15):
    print(ms, *(round(stop(speed, ms/1000, coast/1000), 3) for coast in (0, 20, 40)))

# Синтетическая оценка скорости, не реконструкция движения. Перебор фаз опроса.
period = round((t2-t1)*hz)
for width in (1, 8, 24):
    trace = [step*ceil(limit/step)]*width + [0.]*(period-width)
    missed = sum(max(trace[phase::period]) <= limit for phase in range(period))
    assert missed == period-width
    print("Пик, мс / фазы без регистрации / всего", width*1000/hz, missed, period)

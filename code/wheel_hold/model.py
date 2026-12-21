"""Офлайн. Положение ротора в оборотах, момент в Н·м, время в секундах."""
import json
import math
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parents[2] / "docs/wheel-restart"
logs = [json.loads((root / name).read_text()) for name in ("First.json", "Second.json")]
cfg = logs[0]["config"]
assert cfg == logs[1]["config"]
kp, kv, ki = (cfg["axis0.controller.config." + key]
              for key in ("pos_gain", "vel_gain", "vel_integrator_gain"))
kt = cfg["axis0.motor.config.torque_constant"]


def observe(rows):
    x = [r["pos"] - r["input_pos"] for r in rows]
    crossings = [i for i in range(1, len(x)) if x[i-1]*x[i] < 0]
    # Три отсчёта в начале и конце каждого полного полупериода.
    pairs = []
    for a, b in zip(crossings, crossings[1:]):
        assert b-a >= 6
        sign = -math.copysign(1, x[a])
        pairs.append(tuple(mean(sign*r["iq"] for r in group)
                           for group in (rows[a:a+3], rows[b-3:b])))
    return pairs


def simulate(gain, inertia, static, sliding, dt):
    x, v, integral = 2.6/360, 0., 0.
    tail = []
    for n in range(round(6/dt)):
        error = -kp*x - v
        torque = kv*error + integral
        integral += gain * error * dt
        if v == 0 and abs(torque) <= static:
            new_v = 0.
        else:
            friction = math.copysign(sliding, v or torque)
            new_v = v + dt*(torque-friction)/(2*math.pi*inertia)
            if new_v*v < 0:
                new_v = 0.
        v = new_v
        x += v*dt
        if n*dt >= 3:
            tail.append(360*x)
    return max(tail)-min(tail), mean(map(abs, tail))


if __name__ == "__main__":
    pairs = [p for log in logs for p in observe(log["samples"])]
    print("Iq к цели, начало и конец, А", [(round(a,3),round(b,3)) for a,b in pairs])
    print("Средние", *map(mean, zip(*pairs)))
    for j in (0.00005, 0.0002, 0.0005):
        for ratio in (0.25, 0.75):
            for gain in (ki, 0.):
                print(j, ratio, round(gain,2), [tuple(round(y,3) for y in
                      simulate(gain,j,.01,.01*ratio,dt)) for dt in (.0001,.00005)])

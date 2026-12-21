"""Только симуляция. Обороты ротора, секунды, Н·м. Нет интерфейса к плате."""
from dataclasses import dataclass
from math import copysign, tau
from itertools import product
import csv
import sys


@dataclass(frozen=True)
class Case:
    inertia: float = .00005
    friction: float = .0025
    loss_ms: int = -1  # -1 означает исправную связь
    other_feed: bool = False
    ki: float = .2
    hold: bool = False
    error_deg: float = 0.
    initial_integral: float = 0.
    static: float = .008


def run(c, hz=8000):
    """Идеальная оценка скорости. Ограничения из Single, а не штатные настройки."""
    if hz % 8000 or hz <= 0:
        raise ValueError("Шаг должен делить период 125 мкс")
    x = v = peak = max_i = max_v = 0.
    goal = c.error_deg / 360
    integral = c.initial_integral
    period = 106 * (hz // 8000)
    expiry = hz // 5
    reason, cut, at_cut = "active", None, None
    deadline = (5 if c.hold else 1) * hz
    for tick in range(deadline):
        connected = c.loss_ms < 0 or tick*1000 < c.loss_ms*hz
        if reason == "active":
            if c.other_feed and tick % (hz//10) == 0:
                expiry = tick + hz//5
            if abs(v) > .96:
                reason = "overspeed"
            elif tick >= expiry:
                reason = "watchdog"
            elif connected and tick % period == 0:
                if abs(v) >= .8 or (c.hold and abs(x) >= .003):
                    reason = "guard"
                elif not c.hold and (x >= .003 or tick >= .135*hz):
                    reason = "zero"
                else:
                    expiry = tick + hz//5
            if reason != "active":
                cut, at_cut = tick/hz, x*360
        torque = 0.
        if reason == "active":
            if c.hold:
                err = max(-.8, min(.8, 30*(goal-x))) - v
                raw = .02*err + integral
                torque = max(-.012, min(.012, raw))
                if torque == raw:
                    integral += c.ki*err/hz
                else:
                    integral *= .99
            else:
                torque = max((-.8-v)*.02, min(.010, (.8-v)*.02))
                torque = max(-.012, min(.012, torque))
        max_i = max(max_i, abs(torque)/.04)
        if v == 0 and abs(torque) <= c.static:
            if reason != "active":
                break
            continue
        drag = copysign(c.friction, v or torque)
        new_v = v + (torque-drag)/(tau*c.inertia*hz)
        if new_v*v < 0:
            new_v = 0.
        x += (v+new_v)/(2*hz)
        v = new_v
        peak = max(peak, abs(x)*360)
        max_v = max(max_v, abs(v))
    return dict(reason=reason, cut_s=cut, cut_deg=at_cut, peak_deg=peak,
                final_error_deg=(goal-x)*360, max_iq_cmd=max_i, max_rps=max_v,
                moving=v != 0)


def cases():
    for j, f in product((.00005,.0002,.0005), (.0025,.0075)):
        for loss in (-1, 0, 10, 20, 40):
            for feed in ([False] if loss < 0 else [False, True]):
                yield Case(j, f, loss, feed)
        for ki, error in product((.2, 0.), (0., .12, 2.6)):
            yield Case(j, f, ki=ki, hold=True, error_deg=error)


if __name__ == "__main__":
    writer = None
    for case in cases():
        row = {**vars(case), **run(case)}
        if writer is None:
            writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)

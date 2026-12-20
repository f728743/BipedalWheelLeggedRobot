"""Read-only comparison of a saved ODrive JSON with another dump or odrv0."""
import argparse
import json
import math
from pathlib import Path

FIELDS = (
    "config.can_node_id", "config.startup_closed_loop_control",
    "config.startup_encoder_offset_calibration", "config.enable_watchdog",
    "motor.config.pole_pairs", "motor.config.current_lim",
    "motor.config.current_lim_margin", "motor.config.torque_constant",
    "motor.config.direction", "encoder.config.cpr", "encoder.config.mode",
    "encoder.config.offset", "encoder.config.offset_float",
    "controller.config.control_mode", "controller.config.input_mode",
    "controller.config.vel_limit", "controller.config.enable_overspeed_error",
    "trap_traj.config.vel_limit", "trap_traj.config.accel_limit",
    "trap_traj.config.decel_limit",
)
GLOBAL = ("can.config.baud_rate", "config.dc_bus_undervoltage_trip_level",
          "config.dc_bus_overvoltage_trip_level", "config.dc_max_positive_current",
          "config.dc_max_negative_current", "config.brake_resistance")
MISSING = object()


def read(obj, key):
    if isinstance(obj, dict):
        return obj.get(key, MISSING)
    try:
        for part in key.split("."):
            obj = getattr(obj, part)
        return obj
    except AttributeError:
        return MISSING


def show(value):
    return "нет данных" if value is MISSING else str(value)


def compare(reference, actual):
    config = json.loads(Path(reference).read_text())
    if not isinstance(config, dict) or "axis0.config.can_node_id" not in config:
        raise ValueError("Ожидается плоский JSON из MotorConfig")
    if not isinstance(actual, dict):
        print("FW", ".".join(show(read(actual, "fw_version_" + k))
                             for k in ("major", "minor", "revision")))
    keys = list(GLOBAL)
    for axis in ("axis0", "axis1"):
        print(axis, "CAN ID", show(read(actual, axis + ".config.can_node_id")),
              "input_mode", show(read(actual, axis + ".controller.config.input_mode")))
        keys.extend(axis + "." + name for name in FIELDS)
    differences = 0
    for key in keys:
        a, b = read(config, key), read(actual, key)
        if a is not MISSING and b is not MISSING:
            if a == b or (isinstance(a, float) and isinstance(b, (float, int))
                          and math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-8)):
                continue
        differences += 1
        print(key, "файл:", show(a), "проверка:", show(b))
    print("Проверено полей:", len(keys), "расхождений или пропусков:", differences)
    return differences


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference", type=Path)
    cli.add_argument("snapshot", type=Path)
    args = cli.parse_args()
    raise SystemExit(int(bool(compare(args.reference, json.loads(args.snapshot.read_text())))))

"""Материалы синтетической проверки. Запись только в новый каталог."""
import csv
import hashlib
from pathlib import Path
import subprocess
import sys

from analyze import analyze
from test_telemetry import GEN, SCENARIOS, generate


def experiment(out):
    out.mkdir()
    with (out/'scenarios.csv').open('x', newline='') as dest:
        writer = csv.writer(dest, lineterminator='\n')
        writer.writerow(['mode', 'saved', 'skipped', 'dropped', 'late', 'first', 'first_us',
                         'inputs_ok', 'pitch_checked', 'max_error_rad', 'sha256'])
        for mode, expected in SCENARIOS.items():
            data = generate(mode)
            info = analyze(data)
            if (info['first'], info['inputs_ok']) != expected:
                raise ValueError(mode)
            writer.writerow([mode, info['saved'], info['skipped'], info['dropped'], info['late'],
                             info['first'], info['first_us'], info['inputs_ok'], info['pitch_checked'],
                             info['pitch_max_error_rad'], hashlib.sha256(data).hexdigest()])
            if mode == 'normal':
                (out/'normal.bin').write_bytes(data)
    (out/'bench.csv').write_bytes(subprocess.check_output([GEN, 'bench']))


if __name__ == '__main__':
    experiment(Path(sys.argv[1]))

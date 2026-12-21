"""Два звуковых ориентира для пассивной записи удержания. Нет команд движения."""
import datetime
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / 'docs/wheel-startup'))
from record import SERIAL, capture


def make_wave(path):
    rate = 48000
    with wave.open(str(path), 'wb') as f:
        f.setparams((1, 2, rate, 0, 'NONE', ''))
        for index, freq in enumerate((1200, 2400)):
            if index:
                f.writeframes(bytes(2*(6*rate-rate//10)))
            for i in range(rate//10):
                value = 6000 * math.sin(math.tau*freq*i/rate) * min(1, i/240, (4800-i)/240)
                f.writeframesraw(struct.pack('<h', round(value)))


def main():
    import odrive
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp)/'cue.wav'
        make_wave(audio)
        binary = Path(tmp)/'cue'
        subprocess.run(['swiftc', '-module-cache-path', str(Path(tmp)/'cache'),
                        str(ROOT/'cue.swift'), '-o', str(binary)], check=True)
        b = odrive.find_any(serial_number=SERIAL, timeout=5)
        if b.serial_number != int(SERIAL, 16) or b.axis0.config.can_node_id != 1:
            raise ValueError('Неверная плата')
        a = b.axis0
        if a.current_state != 8 or any([a.error, a.encoder.error, a.motor.error, a.controller.error]):
            raise ValueError('Проверить состояние и ошибки')
        now = datetime.datetime.now().astimezone()
        path = ROOT / now.strftime('sync-%Y%m%d-%H%M%S.jsonl')
        with path.open('x', buffering=1) as f:
            def write(row):
                print(json.dumps(row), file=f)
                if 'event' in row:
                    print(row, flush=True)

            with subprocess.Popen([str(binary), str(audio)], stdout=subprocess.PIPE,
                                  text=True) as proc:
                cue = int(proc.stdout.readline())
                start = time.monotonic_ns()
                offset = (cue-start)*1e-9
                write(dict(event='start', serial=SERIAL, date=now.isoformat(),
                           scheduled_s=[offset, offset+6]))
                def clock():
                    return (time.monotonic_ns()-start)*1e-9
                origin = []
                def relative_clock():
                    t = clock()
                    if not origin:
                        origin.append(t)
                        write(dict(event='origin', capture_offset_s=t))
                    return t
                result = capture(b, write, clock=relative_clock)
                write(dict(event='end', result=result, audio_exit=proc.wait()))


if __name__ == '__main__':
    if sys.argv[1:] != ['--record']:
        raise SystemExit('Для записи с сигналами требуется --record')
    main()

"""Инвентаризация повреждённых потоков TL1. Выборки не восстанавливаются."""
from pathlib import Path
import json
import sys
import hashlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analyze import END, FRAME, SLOTS, verify, require


def inventory(path):
    data = path.read_bytes()
    end = verify(data[-END.size:], END, b'TLE1')
    require(end[0] == SLOTS, 'Неполная запись на плате')
    pos = 0
    valid = set()
    while (pos := data.find(b'TLR1', pos)) >= 0:
        try:
            tick = verify(data[pos:pos+FRAME.size], FRAME, b'TLR1')[0]
        except ValueError:
            pos += 1
            continue
        require(tick < SLOTS and tick not in valid, 'Неверный или повторный кадр')
        valid.add(tick)
        pos += FRAME.size
    return dict(file=path.name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                missing_bytes=SLOTS*FRAME.size+END.size-len(data), valid=len(valid),
                missing=sorted(set(range(SLOTS))-valid), peak_us=end[4], faults=end[-1])


if __name__ == '__main__':
    print(json.dumps([inventory(p) for p in sorted(Path(sys.argv[1]).glob('*.partial'))], indent=2))

"""Сводка сохранённой серии read_left.py или read_right.py. USB не открывает."""
import json
from pathlib import Path
import sys

BOARDS = {'385935803235': ('left', 1), '346437783235': ('right', 2)}


def summarize(folder):
    def load(name):
        return json.loads((folder/name).read_text())

    board = load('board.json')
    side, node = BOARDS[board['serial']]
    cfg = load('backup.json')
    if cfg['axis0.config.can_node_id'] != node:
        raise ValueError('Не совпадают серийный номер и CAN ID')
    path = Path(__file__).resolve().parents[2]/'MotorConfig'/f'{side}_wheel_config.json'
    ref = json.loads(path.read_text())
    diff = {k: [ref.get(k), cfg.get(k)] for k in sorted(ref.keys() | cfg.keys())
            if k not in ref or k not in cfg or ref[k] != cfg[k]}
    rows = [json.loads(line) for line in (folder/'samples.jsonl').read_text().splitlines()]
    if not rows or any(a['t'] >= b['t'] for a, b in zip(rows, rows[1:])):
        raise ValueError('Нет данных или нарушен порядок опросов')
    samples = [load('initial.json')] + rows
    errors = next((r for r in samples if any(r['errors'])), None)
    ranges = {}
    for key in ('vbus', 'pos', 'goal', 'vel', 'iq', 'input_vel', 'input_torque'):
        values = [r[key] for r in rows]
        ranges[key] = [min(values), max(values)]
    return dict(node=node, settings=len(cfg), changed=diff, samples=len(rows),
                duration_s=rows[-1]['t']-rows[0]['t'],
                states=sorted({r['state'] for r in samples}), first_error=errors,
                ranges=ranges, encoder_span_deg=360*(ranges['pos'][1]-ranges['pos'][0]))


if __name__ == '__main__':
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2, allow_nan=False))

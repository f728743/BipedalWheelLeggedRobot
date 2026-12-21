"""Read archived CSVs only. Run from this directory."""
import csv
import json
from pathlib import Path
import numpy as np

def extract():
    docs = Path('../../../docs')
    snapshots = []
    data = []
    for name, folder, prefix in [('Slow','slow','Slow'), ('One','one','One'), ('VT','vt','VT')]:
        root = docs / ('wheel-' + folder)
        snapshots.append(json.loads((root / (prefix + '-before.json')).read_text()))
        file = 'VT-velocity.csv' if name == 'VT' else prefix + '.csv'
        with (root / file).open() as f:
            rows = list(csv.DictReader(f))
        phase = 'pulse' if name == 'VT' else 'forward'
        active = [r for r in rows if r['phase'] == phase]
        rest = [r for r in rows if r['phase'] == 'zero']
        print(name, len(active), 'rest span deg', np.ptp([float(r['pos']) for r in rest])*360)
        for r in active:
            data.append([name, r['t'], r['input_vel'], r['pos'], r['iq_ref'], r['iq']])
    assert snapshots[0] == snapshots[1] == snapshots[2]
    for key, value in [('motor.config.torque_constant',.04), ('controller.config.vel_gain',.02),
                       ('controller.config.vel_integrator_gain',.2)]:
        assert np.isclose(snapshots[0]['axis0.' + key], value)
    with open('inputs.csv','w') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['trial','t','ref','pos','iq_ref','iq'])
        writer.writerows(data)

if __name__ == '__main__':
    extract()

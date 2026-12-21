"""Optional replay of local USB records, from repository root."""
import csv
from model import simulate, HZ, MM

for path in ('one/One','slow/Slow'):
    with open('docs/wheel-'+path+'.csv') as f:
        rows = [r for r in csv.DictReader(f) if r['phase']=='forward']
    t = [round((float(r['t'])-float(rows[0]['t']))*HZ) for r in rows]
    refs = [float(r['input_vel']) for r,a,b in zip(rows,t,t[1:]) for _ in range(b-a)]
    measured = float(rows[-1]['pos'])-float(rows[0]['pos'])
    predicted = list(simulate(refs,.2))[-1][3]
    print(path,len(refs)/HZ,measured*MM,predicted*MM,float(rows[-1]['planned'])-measured)

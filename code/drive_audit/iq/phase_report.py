"""Offline checks for the two 20:07 USB recordings."""
from investigate import AUDIT, json, np, save


def load(file):
    rows = [json.loads(s) for s in file.read_text().splitlines()]
    return {k:np.array([r[k] for r in rows if 'state' in r]) for k in rows[-1]}


def analyse():
    source = AUDIT/'20261221-200730'
    old, new = [json.loads((d/'backup.json').read_text())
                for d in (AUDIT/'20261221-195316',source)]
    assert len(new)==307 and new.keys()==old.keys()
    assert {k for k in new if new[k]!=old[k]}=={
        'axis0.encoder.config.offset','axis0.encoder.config.offset_float'}
    diag = json.loads((source/'current_fields.json').read_text())
    fields = {k:v['value'] for k,v in diag['readings'].items()}
    reverse = fields['motor.phase_current_rev_gain']
    assert np.isclose(1/reverse,80)
    assert fields['current_control.I_measured_report_filter_k']==1
    assert np.isclose(1.35*reverse/fields['current_control.overcurrent_trip_level'],.0005)
    assert np.isclose(1.215*reverse/fields['current_control.max_allowed_current'],.0005)
    first = load(source/'samples.jsonl')
    second = load(AUDIT/'phases-20261221-200753.jsonl')
    assert len(first['t'])==738 and len(second['t'])==661
    assert np.ptp(first['goal'])==0 and not first['input_vel'].any() and not first['input_torque'].any()
    rows = []
    for label,a in [('hold',first),('phase',second)]:
        assert np.all(a['state']==8) and not a['errors'].any()
        assert np.all(np.diff(a['t'])>0)
        rows.append(dict(series=label,n=len(a['t']),duration_s=np.ptp(a['t']),
                         span_deg=360*np.ptp(a['pos']),mean_ref=a['ref'].mean(),
                         mean_iq=a['iq'].mean(),peak_iq=max(abs(a['iq'])),
                         min_V=min(a['vbus']),max_V=max(a['vbus'])))
    save('passive.csv',rows)
    rows = []
    for phase in 'bc':
        z0,z1,i = [second[k] for k in (phase+'0',phase+'1','i'+phase)]
        z = (z0+z1)/2
        for shunt in (500,675):
            step = 3.3/4096*reverse/(shunt*1e-6)
            counts = (i+z)/step
            dist = abs(counts-np.rint(counts))
            rows.append(dict(phase=phase,shunt_uOhm=shunt,step_A=step,
                             mean_offset_A=z.mean(),offset_span_A=np.ptp(z),
                             mean_phase_A=i.mean(),p95_counts=np.percentile(dist,95),
                             max_counts=max(dist)))
    save('phase_grid.csv',rows)
    assert all(r['max_counts']<.01 if r['shunt_uOhm']==500 else r['p95_counts']>.3 for r in rows)


if __name__ == '__main__':
    analyse()

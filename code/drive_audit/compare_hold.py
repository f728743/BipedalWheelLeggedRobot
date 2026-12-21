"""One-off bench run. Requires attended fixture and independent power cutoff."""
from pathlib import Path
import datetime, importlib.util, json, sys, time


def run(which):
    import odrive
    from odrive.utils import backup_config
    path = Path('../../docs') / ('wheel-ki-'+which) / 'hold.py'
    spec = importlib.util.spec_from_file_location('bench',path)
    bench = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bench)
    require = bench.require
    ref = json.loads(Path('20261221-195316/backup.json').read_text())
    folder = Path('hold-'+which)
    if which == 'control':
        require(json.loads(Path('hold-zero/status.json').read_text())['success'], 'no zero trial')
    folder.mkdir()
    b = odrive.find_any(serial_number=bench.SERIAL,timeout=5)
    require(b is not None and b.serial_number==int(bench.SERIAL,16),'serial')
    a = b.axis0
    start = time.monotonic()
    with (folder/'run.jsonl').open('x',buffering=1) as out:
        def log(phase):
            r = dict(phase=phase,t=time.monotonic()-start,**bench.sample(b))
            print(json.dumps(r),file=out)
            if phase not in ('hold','idle'):
                print(r,flush=True)
            return r
        print(json.dumps(dict(date=datetime.datetime.now().astimezone().isoformat(),
                              serial=bench.SERIAL,axis=0)),file=out)
        first = log('initial')
        cfg = backup_config(b)
        (folder/'before.json').write_text(json.dumps(cfg,indent=2))
        require(len(cfg)==307 and cfg==ref and a.config.can_node_id==1,'config')
        require(a.motor.config.direction==1 and a.encoder.config.cpr==16384
                and a.encoder.is_ready and a.motor.is_calibrated,'axis')
        state = 8 if which=='zero' else 1
        bench.check(first,state)
        time.sleep(5)
        require(backup_config(b)==cfg,'changed')
        last = log('precheck')
        bench.check(last,state)
        require(first['goal']==last['goal'],'external command')
        success = False
        try:
            if state==8:
                a.requested_state=1
                time.sleep(.4)
            bench.check(log('released'),1)
            bench.hold(b,log)
            success = True
        finally:
            last = log('final')
            after = backup_config(b)
            (folder/'after.json').write_text(json.dumps(after,indent=2))
            require(cfg==after,'configuration mismatch')
            bench.check(last,1)
            (folder/'status.json').write_text(json.dumps(dict(success=success,idle=True,matched=True)))


if __name__ == '__main__':
    if sys.argv[1:] not in (['--attended','zero'],['--attended','control']):
        raise SystemExit('Explicit bench selection required')
    run(sys.argv[2])

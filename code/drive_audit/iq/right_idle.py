"""Attended right wheel, request IDLE once. Never enters closed loop."""
from idle_read import run, datetime, Path, sys, json

if __name__=='__main__' and sys.argv[1:]==['--attended-idle']:
    import odrive
    from odrive.utils import backup_config
    serial='346437783235'
    expected=json.loads(Path('../right-20261221-201443/backup.json').read_text())
    run(odrive.find_any(serial_number=serial,timeout=5),backup_config,
        Path(datetime.datetime.now().strftime('right-idle-%Y%m%d-%H%M%S')),serial,expected)

"""Optional extraction from the local archive. Reads CSV only."""
import csv
from pathlib import Path

docs = Path(__file__).resolve().parents[3] / 'docs'
fields = ['phase', 't', 'input_torque', 'iq_ref', 'pos', 'iq']
with (docs/'wheel-breakaway/Break.csv').open() as source:
    rows = list(csv.DictReader(source))
with Path('break.csv').open('w') as dest:
    out = csv.DictWriter(dest, fields, extrasaction='ignore', lineterminator='\n')
    out.writeheader()
    out.writerows(rows)

import csv
import subprocess
import tempfile
from pathlib import Path

def run(root):
    with open(root/'docs/wheel-vt/VT-velocity.csv') as f:
        samples = [r['vel'] for r in csv.DictReader(f) if r['phase']=='zero']
    with tempfile.TemporaryDirectory() as d:
        exe = Path(d)/'sweep'
        subprocess.run(['clang++','-std=c++17','-O3','sweep.cpp','-o',exe],check=True)
        data = subprocess.check_output([exe],input='\n'.join(samples).encode())
    Path('raw.csv').write_bytes(data)

if __name__ == '__main__':
    run(Path(__file__).resolve().parents[3])

import csv
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

def run(root, tau=False):
    with open(root/'docs/wheel-vt/VT-velocity.csv') as f:
        samples=[r['vel'] for r in csv.DictReader(f) if r['phase']=='zero']
    with tempfile.TemporaryDirectory() as d:
        exe=Path(d)/'sine'
        subprocess.run(['clang++','-std=c++17','-O3','sine.cpp','-o',exe],check=True)
        def trial(seed):
            return subprocess.check_output([exe,str(seed)]+(['--tau'] if tau else []),input='\n'.join(samples).encode())
        with ThreadPoolExecutor(4) as pool, open('tau/raw.csv' if tau else 'raw.csv','wb') as out:
            if tau:
                out.write(b'play_min,tau_ms,')
            out.write(b'hz,actual,rpm,policy,plant,seed,gain,lag,rotor,rmse,jerk,impact,energy,saturation,overspeed,residual,miss\n')
            for data in pool.map(trial,range(4)):
                out.write(data)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--tau',action='store_true')
    run(Path(__file__).resolve().parents[3],parser.parse_args().tau)

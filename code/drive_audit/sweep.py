import subprocess
import tempfile
from audit import np, Path, save

with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp)/'audit'
    subprocess.run(['clang++','-std=c++17','-O3','sweep.cpp','-o',exe],check=True)
    data = subprocess.check_output([exe]).decode().splitlines()
a = np.genfromtxt(data,delimiter=',',names=True,dtype=None,encoding='utf8')
assert len(a)==4320
rows=[]
for noise in (0,2):
    for freq in (0,1,2):
        for case in np.unique(a['case']):
            b=a[(a['noise']==noise)&(a['hz']==freq)&(a['case']==case)]
            assert len(b)==72
            rows.append(dict(noise=noise,hz=freq,case=case,
                             span95_deg=np.percentile(b['rotor_span_deg'],95),
                             ref_rms_A=np.median(b['ref_rms_A']),
                             rmse_rpm=np.median(b['wheel_rmse_rpm']),
                             over_count=int(b['over'].sum()),limited_pct=np.median(b['limited_pct'])))
save('sweep',rows)

import csv,glob,itertools
for f in glob.glob('outputs/VT-*.csv'):
 a=list(csv.DictReader(open(f)))
 print(f)
 b=float(a[0]['pos'])
 for name,g in itertools.groupby(a,key=lambda r:r['phase']):
  rows=list(g)
  print(name,len(rows),[(round(min(x),5),round(max(x),5),round(x[-1],5)) for x in [[float(r[k])-(b if k=='pos' else 0) for r in rows] for k in ['t','pos','iq_ref','iq','vel']]])

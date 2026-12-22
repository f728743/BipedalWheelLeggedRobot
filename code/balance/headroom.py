"""Разделение потери максимума и нелинейности около нуля для Molicel."""
import csv
from imperfections import simulate, metrics, model, gain, mix

m = model(4.512,.18)
k = gain(m)
with open('headroom.csv','w',newline='') as f:
    out = csv.writer(f,lineterminator='\n')
    out.writerow(['mode','seed','result','end_s','tail_deg','tail_m','tail_mps','sat_fraction'])
    for mode in ('limit','rescale'):
        for seed in range(30):
            out.writerow([mode,seed,*metrics(simulate(m,k,mix,seed,mode=mode))])

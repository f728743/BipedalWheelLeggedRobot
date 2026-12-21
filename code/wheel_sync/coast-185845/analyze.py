import json,statistics as st,math,datetime
from pathlib import Path
rows=[json.loads(l) for l in Path(__file__).with_name('trial.jsonl').read_text().splitlines()]
a,c,r=([x for x in rows if x.get('phase')==k] for k in ('active','coast','rest'))
e={x['event']:x for x in rows if 'event' in x}
print(e,datetime.datetime.fromtimestamp(e['start']['date']))
t=e['idle_request']['t']
def stamp(x): return (x['t']+x['pos_end'])/2
def pos(x):return x['pos']*360
def avg(data):return st.mean(map(pos,data))
base=avg([x for x in a if 2<x['t']<3])
end=pos(a[-1])
print('samples',len(a),len(c),len(r),'states',set(x['state'] for x in c))
gap=[1000*(stamp(y)-stamp(x)) for x,y in zip(c,c[1:])]
print('ms request width, first pos after request, transition gap, median max',1000*(e['idle_request']['end']-t),1000*(stamp(c[0])-t),1000*(stamp(c[0])-stamp(a[-1])),st.median(gap),max(gap))
print('first idle',1000*(next(x for x in c if x['state']==1)['end']-t))
for name,d in [('base',[x for x in a if 2<x['t']<3]),('active',[x for x in a if 3<x['t']]),('last100',[x for x in a if t-.1<x['t']]),('last',[a[-1]]),('first',[c[0]]),('coast',c),('late',[x for x in c if x['t']>t+.45]),('rest',r)]:
 print(name,'avg-base, avg-last, p-p, min-max vs last (t ms)',*[round(v,5) for v in (avg(d)-base,avg(d)-end,max(map(pos,d))-min(map(pos,d)))],[(round(pos(x)-end,4),round(1000*(stamp(x)-t),2)) for x in (min(d,key=pos),max(d,key=pos))])
print('peak Iq,ref',*[max(abs(x[k]) for x in a) for k in ['iq','ref']])
for i in range(0,120,5):
 d=[x for x in c if i<=1000*(stamp(x)-t)<i+5]
 if d:print(i,round(avg(d)-end,3),len(d))
pre=avg([x for x in a if t-.1<x['t']])
def summary(d):
 return tuple(round(v-pre,4) for v in (min(d),st.mean(d),max(d)))
for win in (.005,.01,.02):
 lst=[]
 for i in range(int(.85/win)):
  d=[x for x in c if i*win<=stamp(x)-t<(i+1)*win]
  if d: lst.append(avg(d))
 print(win, 'first 5', [round(v-pre,4) for v in lst[:5]],'after 100ms',summary(lst[round(.1/win):]))
print('commanded',360*(a[-1]['goal']-a[0]['goal']),'bounds',min(x['vbus'] for x in a), max(x['vbus'] for x in a))

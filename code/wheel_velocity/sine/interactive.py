import json
import numpy as np
from pathlib import Path

a=np.genfromtxt('summary.csv',names=True,delimiter=',').reshape(20,20,5)
keys='gain lag delay_ms rmse miss_pct jerk_95 impact_95 energy_95 saturation over_pct rotor'.split()
data=np.stack([a[k] for k in keys],axis=-1).round(5)
html="""<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Частотный отклик колеса</title>
<style>
body{font:16px system-ui;color:#192f45;background:#f4f6fa;max-width:950px;margin:auto;padding:3vw}
h1{font-size:clamp(23px,4vw,36px);margin:0}p{line-height:1.55}section{background:white;border-radius:20px;padding:2vw}
header{display:flex;flex-wrap:wrap;gap:14px;align-items:center}select{font:inherit;padding:8px;max-width:100%}
input{vertical-align:middle;accent-color:#008372}svg{width:100%;font-size:14px;touch-action:pan-y}th,td{text-align:right;padding:8px;border-bottom:1px solid #e8edf3}
th:first-child,td:first-child{text-align:left}table{width:100%;font-variant-numeric:tabular-nums}small{color:#546781}#warn{color:#a34825}
</style>
<h1>Частотный отклик колеса</h1><p>Модель 8:1 · 19 вариантов механики · 4 записи синтетического шума на вариант</p>
<section><header><label>Амплитуда <input id="amp" type="range" min="1" max="20" value="2"> <b id="val"></b></label><select id="metric"></select></header>
<p id="warn"></p><svg viewBox="0 0 840 298" id="chart"></svg>
<header><label>Частота <input type="range" min="1" max="20" id="freq" value="4"> <b id="hz"></b></label></header>
<div style="overflow:auto"><table id="readout"></table></div></section>
<p>Линии показывают медианы или указанный процентиль. Отклик 1 означает совпадение амплитуд первой гармоники колеса и исходного задания. Серая линия отмечает выбранную частоту. Там, где отклик слишком мал, фаза не показана.</p>
<small>Модель продолжает расчёт после превышения порога. Задание ограничено ±6 об/мин. Энергия отражает потери при неупругом контакте. Пиковая сила неизвестна.</small>
<script>
const data=DATA, el=id=>document.getElementById(id);
const labels=['Отклик колеса, доля','Отставание, °','Фазовая задержка, мс','Ошибка RMS, об/мин','Пропуски, %','Рывок P95, м/с³','Контакт P95, мм/с','Потери P95, мкДж/цикл','Насыщение момента, %','Прогоны выше порога, %','Отклик ротора, доля'];
const names=['PI','На нуле','При смене знака','При встречном моменте','Без I'],colors=['#324059','#b47500','#b13d68','#008372','#806bc2'];
el('metric').innerHTML=labels.map((v,i)=>`<option value="${i}">${v}</option>`).join('');
const fmt=x=>x==null?'—':x.toLocaleString('ru',{maximumFractionDigits:3});
function draw(){
 const a=+el('amp').value,f=+el('freq').value,k=+el('metric').value,d=data[a-1],r=d[f-1];
 el('val').textContent='±'+a+' об/мин';el('hz').textContent=fmt(f/2)+' Гц';
 el('warn').textContent=(a>6?'Вершины синуса обрезаны. ':'')+(r.some(p=>p[9]>0)?'Есть превышения порога оценки скорости 0,96 об/с ротора.':'');
 const v=d.flat().map(p=>p[k]).filter(z=>z!=null),lo=Math.min(0,...v),hi=Math.max(.01,...v)*1.04;
 const X=i=>70+39*i,Y=z=>258-235*(z-lo)/(hi-lo);
 let s='';
 for(let i=0;i<6;i++){let z=lo+(hi-lo)*i/5;s+=`<path d="M70 ${Y(z)}H811" stroke="#e0e5e9"/><text x="64" y="${Y(z)+5}" text-anchor="end">${fmt(z)}</text>`;}
 for(let i=0;i<20;i++)s+=`<text x="${X(i)}" y="284" text-anchor="middle">${fmt((i+1)/2)}</text>`;
 s+=`<path d="M${X(f-1)} 20V258" stroke="#8895a4"/>`;
 names.forEach((name,j)=>{let path='',move=true;d.forEach((group,i)=>{const z=group[j][k];if(z==null){move=true;return;}path+=(move?'M':'L')+X(i)+' '+Y(z);move=false;});
 s+=`<path d="${path}" fill="none" stroke="${colors[j]}" stroke-width="3" stroke-dasharray="${j===1?'6 5':'none'}"/>`;});
 el('chart').innerHTML=s;
 const cols=[...new Set([k,0,1,3,7])];
 el('readout').innerHTML='<tr><th>Алгоритм</th>'+cols.map(c=>'<th>'+labels[c]+'</th>').join('')+'</tr>'+r.map((p,j)=>`<tr><td style="color:${colors[j]}">${names[j]}</td>`+cols.map(c=>'<td>'+fmt(p[c])+'</td>').join('')+'</tr>').join('');
}
document.querySelectorAll('input,select').forEach(e=>e.oninput=draw);
el('chart').onclick=e=>{let b=el('chart').getBoundingClientRect();el('freq').value=1+Math.round(((e.clientX-b.left)*840/b.width-70)/39);draw();};draw();
</script></html>"""
Path('response.html').write_text(html.replace('DATA',json.dumps(data.tolist(),separators=(',',':')).replace('NaN','null')))

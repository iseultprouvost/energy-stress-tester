// 1. Open https://fred.stlouisfed.org in a browser. 2. Paste engine.js in the console, then this file.
// Indices are read and used inside the page. Only estimates are printed, in the format of results.txt.
// Nasdaq series are copyrighted: FRED allows personal or educational non-commercial use only.
(async()=>{const S={},U={NQEU60T:1,NQFR60T:1,NQGB60T:1,NQNO60T:1,NQEU65T:1,NQFR65T:1,NQIT65T:1,NQES65T:1,CX65GI:1,CX601020GI:1,NQUSB60T:0,NQUSB60101030T:0,NQASPA60T:0,NQMEA60T:0,NQUSB65T:0,NQUSB601020T:0,GWETR:0,CEXX:0,QGDX:0},K=Object.keys(U),LAST='2026-12-18';
const EV=['2019-09-16','2020-03-09','2022-02-24','2022-07-28','2022-09-05','2024-11-06','2025-06-13','2026-01-05','2026-03-02','2026-04-08'];
const get=async(k,id)=>{const t=await(await fetch(`/graph/fredgraph.csv?id=${id}&cosd=2016-08-01`)).text();S[k]=t.trim().split('\n').slice(1).map(l=>l.split(',')).filter(x=>x[1]&&x[1]!='.').map(x=>[x[0],+x[1]]);await new Promise(r=>setTimeout(r,400))};
for(const k of K)await get(k,'NASDAQ'+k);
for(const[k,id]of Object.entries({MARKET:'NASDAQNQGIT',BRENT:'DCOILBRENTEU',GAS_US:'DHHNGSP',RATE_US:'DGS10',USD:'DTWEXBGS'}))await get(k,id);
const L0=(await(await fetch('https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_10Y?format=csvdata&startPeriod=2016-08-01')).text()).trim().split('\n').map(l=>l.split(',')),a=L0[0].indexOf('TIME_PERIOD'),b=L0[0].indexOf('OBS_VALUE');S.RATE_EU=L0.slice(1).map(x=>[x[a],+x[b]]);
const D=changes(S,LAST),FC=e=>e?['MARKET','BRENT','RATE_EU','USD']:['MARKET','BRENT','GAS_US','RATE_US','USD'],L=[];
// Per window: factor volatility x1e4; then per index: betas x1e3; residual variance x1e7; R2 %; covariance (upper triangle) x1e6.
for(const w of[52,104,156]){L.push(`S${w} `+['MARKET','BRENT','GAS_US','RATE_EU','RATE_US','USD'].map(k=>{const v=D.wk.slice(-w).map(t=>D.C[k][t]).filter(Number.isFinite),m=v.reduce((x,y)=>x+y)/v.length;return Math.round(1e4*Math.sqrt(v.reduce((s,x)=>s+(x-m)**2,0)/(v.length-1)))}).join(','));
for(const k of K){const m=fit(D,k,FC(U[k]),'2026-12-25',w),V=m.V.slice(1).map(r=>r.slice(1));L.push([m.b.slice(1).map(x=>Math.round(x*1e3)).join(','),Math.round(m.s*1e7),Math.round(m.r2*100),V.flatMap((r,i)=>r.slice(i)).map(x=>Math.round(x*1e6)).join(',')].join(';'))}}
// Then, for 1 and 4 weeks, each window and each event: observed,implied moves in % x10; * = unusual.
for(const h of[1,4])for(const w of[52,104,156])for(const d of EV)L.push(K.map(k=>{const e=event(D,k,FC(U[k]),d,h,w);return Math.round(e[0]*10)+','+Math.round(e[1]*10)+(e[2]?'*':'')}).join(' '));
console.log(L.join('\n'))})();

// Ferramentas do operador: busca, ponto, raio e polígono, com análise da área
(function(){
const st = document.createElement('style');
st.textContent = `
.otool{background:var(--panel);border:1px solid var(--line);border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,.14);padding:6px;display:flex;flex-direction:column;gap:6px;width:270px}
.otool .srch{position:relative}
.otool input.q{width:100%;box-sizing:border-box;font:inherit;font-size:13px;padding:7px 10px 7px 30px;border:1px solid var(--line);border-radius:7px;background:var(--bg);color:var(--ink)}
.otool .srch:before{content:'⌕';position:absolute;left:10px;top:5px;font-size:16px;color:var(--faint)}
.otool .seg{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}
.otool .seg button{font:inherit;font-size:11.5px;padding:6px 2px;border:1px solid var(--line);border-radius:7px;background:var(--panel);color:var(--ink);cursor:pointer;display:flex;flex-direction:column;align-items:center;gap:1px;line-height:1.1}
.otool .seg button b{font-size:15px;font-weight:600}
.otool .seg button:hover{background:var(--hover)}
.otool .seg button.on{background:#d9480f;border-color:#d9480f;color:#fff}
.otool .hint{font-size:11px;color:var(--muted);line-height:1.35;padding:0 2px}
.otool .res{max-height:300px;overflow:auto;border-top:1px solid var(--line)}
.otool .res .g{font-size:10px;text-transform:uppercase;letter-spacing:.06em;color:var(--faint);padding:6px 6px 2px}
.otool .res .it{padding:5px 8px;border-radius:6px;cursor:pointer;font-size:12.5px}
.otool .res .it:hover,.otool .res .it.k{background:var(--hover)}
.otool .res .it span{display:block;font-size:11px;color:var(--muted)}
.otool.min .bd{display:none}
.otool .tt2{display:flex;align-items:center;justify-content:space-between;font-size:11px;font-weight:600;color:var(--muted);padding:0 2px;cursor:pointer}
.leaflet-container.drawing{cursor:crosshair!important}
.drawtip{position:fixed;z-index:3000;background:#15202b;color:#fff;font-size:12px;padding:5px 8px;border-radius:5px;pointer-events:none;display:none}
.rkmsg{position:absolute;left:50%;top:12px;transform:translateX(-50%);z-index:1200;background:#15202b;color:#fff;font-size:12.5px;padding:7px 12px;border-radius:7px;box-shadow:0 2px 8px rgba(0,0,0,.25)}
.rkmsg[hidden]{display:none}
.rkb{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:5px;vertical-align:baseline;border:1px solid rgba(0,0,0,.15)}
.leaflet-popup.rkpop .leaflet-popup-content{font-size:12px;line-height:1.4;margin:9px 12px;min-width:200px}
.akp{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--line);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.akp div{background:var(--panel);padding:9px 14px}
.akp .v{font-size:20px;font-weight:700}
.akp .l{font-size:11px;color:var(--muted);line-height:1.3}
.akp .v.r{color:#c92a2a}
.ablk{padding:10px 16px;border-bottom:1px solid var(--line)}
.ablk h4{margin:0 0 6px;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--faint)}
.ablk table{width:100%;font-size:12px}
.ablk td{padding:2px 0;vertical-align:top}
.ablk .r{text-align:right;white-space:nowrap}
.cbar{display:flex;height:12px;border-radius:3px;overflow:hidden;margin:3px 0 4px}
.cbar i{display:block;height:100%}
.abtn{display:flex;flex-wrap:wrap;gap:6px;padding:10px 16px;border-bottom:1px solid var(--line)}
.abtn .pri{background:#d9480f;border-color:#d9480f;color:#fff}
.radj{display:flex;align-items:center;gap:6px;font-size:12px;margin-top:6px}
.radj input{width:80px;font:inherit;padding:3px 6px;border:1px solid var(--line);border-radius:4px;background:var(--bg);color:var(--ink)}
.ikr{display:grid;grid-template-columns:1fr 1fr;gap:1px;background:var(--line);margin:0 0 10px}
.ikpi{background:var(--panel);padding:9px 14px}.ikpi .v{font-size:19px;font-weight:700}.ikpi .l{font-size:11px;color:var(--muted)}
.izone{margin:0 12px 10px;border:1px solid var(--line);border-left:4px solid #c92a2a;border-radius:6px;padding:8px 10px}
.izh{display:flex;justify-content:space-between;align-items:center;font-size:14px}
.izs{font-size:11.5px;color:var(--muted);margin-top:4px;line-height:1.4}
.izg{display:grid;grid-template-columns:1fr 1fr;gap:6px 10px;margin-top:8px}.izg b{display:block;font-size:16px}.izg span{display:block;font-size:11px;color:var(--muted);line-height:1.25}
.ablk .sub,.rkpop .sub{display:block;color:var(--muted);font-size:11px;margin-top:3px}
.sirmk{background:none;border:none}.hmk{background:none;border:none}.hsw{display:inline-block;width:12px;height:12px;border-radius:50%;background:#fff;border:1.5px solid #c92a2a;color:#c92a2a;font:700 11px/10px sans-serif;text-align:center;font-style:normal}.hsw.u{border-radius:3px;background:#e8590c;border-color:#e8590c;color:#fff}.sirmk.on svg{animation:sirp 1s infinite}@keyframes sirp{50%{transform:scale(1.35)}}
.app.sideoff{grid-template-columns:1fr!important}.app.sideoff aside{display:none}
.sidetg{background:var(--panel);border:1px solid var(--line);border-radius:8px;box-shadow:0 2px 8px rgba(0,0,0,.12);font:inherit;font-size:12px;font-weight:600;padding:6px 10px;cursor:pointer;color:var(--ink)}
.sidetg:hover{background:var(--hover)}
.otool .tt2 .mn{font-size:15px;line-height:1;padding:0 4px;border-radius:4px}.otool .tt2 .mn:hover{background:var(--hover)}
.otool.min{width:auto}.otool.min .tt2{gap:8px}
@media (max-width:860px){.otool{width:220px}}
`;
document.head.appendChild(st);
})();

const OT = {mode:null, draw:null, tmp:null, shape:null, shapeL:null, grid:null, tip:null};
const fdist = m => m >= 1000 ? (m/1000).toLocaleString('pt-BR', {maximumFractionDigits: m >= 10000 ? 0 : 1}) + ' km' : fmt.format(Math.round(m)) + ' m';
function hav(a, b, c, d){ const p = Math.PI/180, x = Math.sin((c-a)*p/2)**2 + Math.cos(a*p)*Math.cos(c*p)*Math.sin((d-b)*p/2)**2; return 12742000*Math.asin(Math.sqrt(x)); }
const UTM = {a:6378137, f:1/298.257222101};
function fromUTM(zone, E, N){
  const a = UTM.a, f = UTM.f, e2 = f*(2-f), k0 = 0.9996, ep2 = e2/(1-e2), x = E-500000, y = N-10000000;
  const lon0 = ((zone-1)*6-180+3)*Math.PI/180, M = y/k0, mu = M/(a*(1-e2/4-3*e2*e2/64-5*e2**3/256));
  const e1 = (1-Math.sqrt(1-e2))/(1+Math.sqrt(1-e2));
  const p1 = mu+(3*e1/2-27*e1**3/32)*Math.sin(2*mu)+(21*e1*e1/16-55*e1**4/32)*Math.sin(4*mu)+(151*e1**3/96)*Math.sin(6*mu)+(1097*e1**4/512)*Math.sin(8*mu);
  const N1 = a/Math.sqrt(1-e2*Math.sin(p1)**2), T1 = Math.tan(p1)**2, C1 = ep2*Math.cos(p1)**2, R1 = a*(1-e2)/Math.pow(1-e2*Math.sin(p1)**2,1.5), D = x/(N1*k0);
  const lat = p1-(N1*Math.tan(p1)/R1)*(D*D/2-(5+3*T1+10*C1-4*C1*C1-9*ep2)*D**4/24+(61+90*T1+298*C1+45*T1*T1-252*ep2-3*C1*C1)*D**6/720);
  const lon = lon0+(D-(1+2*T1+C1)*D**3/6+(5-2*C1+28*T1-3*C1*C1+8*ep2+24*T1*T1)*D**5/120)/Math.cos(p1);
  return [lat*180/Math.PI, lon*180/Math.PI];
}
const inRJ = (la, lo) => la >= -23.45 && la <= -20.7 && lo >= -44.95 && lo <= -40.9;
function parseCoords(q){
  const s = q.trim();
  const dm = [...s.matchAll(/(\d{1,3})\s*[°º:\s]\s*(\d{1,2})\s*['′:\s]\s*(\d{1,2}(?:[.,]\d+)?)?\s*["″]?\s*([NSEWOLnsewol])/g)];
  if (dm.length === 2) {
    let lat, lon; dm.forEach(m => { let x = +m[1] + (+m[2])/60 + (m[3] ? parseFloat(m[3].replace(',','.'))/3600 : 0); const h = m[4].toUpperCase(); if ('SWO'.includes(h)) x = -x; if ('NS'.includes(h)) lat = x; else lon = x; });
    if (lat != null && lon != null) return {lat, lon, how:'GMS'};
  }
  const u = s.match(/^(?:(\d{2})\s*[A-Za-z]?\s+)?[EeXx]?\s*[:=]?\s*(\d{6}(?:[.,]\d+)?)\s*[mM]?\s*[,;\s]\s*[NnYy]?\s*[:=]?\s*(\d{7}(?:[.,]\d+)?)\s*[mM]?$/);
  if (u) { const E = parseFloat(u[2].replace(',','.')), N = parseFloat(u[3].replace(',','.'));
    for (const z of (u[1] ? [+u[1]] : [23,24])) { const [la, lo] = fromUTM(z, E, N); if (inRJ(la, lo) || u[1]) return {lat:la, lon:lo, how:`UTM ${z}S`}; } }
  const nums = s.match(/[-−+]?\d+(?:[.,]\d+)?/g);
  if (nums && nums.length === 2 && /^[\s\d.,;°NSEWOLnsewol+\-−]+$/.test(s)) {
    let [a, b] = nums.map(x => parseFloat(x.replace('−','-').replace(',','.'))); const up = s.toUpperCase();
    if (Math.abs(a) > Math.abs(b) && Math.abs(a) > 30) [a, b] = [b, a];
    if (a > 0 && (/S/.test(up) || !/N/.test(up))) a = -a;
    if (b > 0 && (/[WO]/.test(up) || !/[EL]/.test(up))) b = -b;
    if (Math.abs(a) <= 90 && Math.abs(b) <= 180) return {lat:a, lon:b, how:'graus decimais'};
  }
  return null;
}
const norm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();

// ---------- índice espacial dos setores ----------
function otGrid(){
  if (OT.grid) return OT.grid;
  const A = RK.A, G = new Map();
  for (let i = 0; i < A.n; i++) { const k = Math.floor(A.ly[i]/500) + ':' + Math.floor(A.lx[i]/500); let a = G.get(k); if (!a) G.set(k, a = []); a.push(i); }
  return OT.grid = G;
}
function otCand(s, w, n, e){
  const G = otGrid(), out = [];
  for (let y = Math.floor(s*1e4/500); y <= Math.floor(n*1e4/500); y++) for (let x = Math.floor(w*1e4/500); x <= Math.floor(e*1e4/500); x++) { const a = G.get(y + ':' + x); if (a) out.push(...a); }
  return out;
}
function ringIn(pts, la, lo){ let ins = false; for (let i = 0, j = pts.length-1; i < pts.length; j = i++) { const [ya, xa] = pts[i], [yb, xb] = pts[j]; if ((ya > la) !== (yb > la) && lo < (xb-xa)*(la-ya)/(yb-ya) + xa) ins = !ins; } return ins; }
function inShape(sh, la, lo){ return sh.type === 'circle' ? hav(sh.c[0], sh.c[1], la, lo) <= sh.r : ringIn(sh.pts, la, lo); }
function shapeBox(sh){
  if (sh.type === 'circle') { const dla = sh.r/111320, dlo = sh.r/(111320*Math.cos(sh.c[0]*Math.PI/180)); return [sh.c[0]-dla, sh.c[1]-dlo, sh.c[0]+dla, sh.c[1]+dlo]; }
  let s = 90, w = 180, n = -90, e = -180; sh.pts.forEach(([a, b]) => { s = Math.min(s, a); n = Math.max(n, a); w = Math.min(w, b); e = Math.max(e, b); }); return [s, w, n, e];
}
function polyKm2(pts){ const R = 6371008.8, r = Math.PI/180; let a = 0; for (let j = 0, k = pts.length-1; j < pts.length; k = j++) a += (pts[k][1]-pts[j][1])*r*(2+Math.sin(pts[k][0]*r)+Math.sin(pts[j][0]*r)); return Math.abs(a*R*R/2)/1e6; }

// ---------- análise ----------
function analyze(sh){
  const A = RK.A, [s, w, n, e] = shapeBox(sh);
  let ids = otCand(s, w, n, e).filter(i => inShape(sh, A.ly[i]/1e4, A.lx[i]/1e4));
  if (!ids.length && sh.type === 'circle') { const i = rkFind(RK.vtS, L.latLng(sh.c[0], sh.c[1]), 'i'); if (i != null) ids = [i]; }
  const r = {ids, pes:0, dom:0, rid:Array(6).fill(0), rin:Array(6).fill(0), ridMA:0, rinMA:0, domMA:0, c9:0, i70:0, pcd:0, c9a:0, i70a:0, pcda:0};
  const byM = new Map(), byB = new Map(), byF = new Map();
  for (const i of ids) {
    const p = A.pes[i]; r.pes += p; r.dom += A.dom[i]; r.rid[A.rid[i]] += p; r.rin[A.rin[i]] += p;
    r.c9a += A.c9[i]; r.i70a += A.i70[i]; r.pcda += A.pcd[i];
    const hi = A.rid[i] === 5 || A.rin[i] === 5;
    if (A.rid[i] === 5) r.ridMA += p; if (A.rin[i] === 5) r.rinMA += p;
    if (hi) { r.domMA += A.dom[i]; r.c9 += A.c9[i]; r.i70 += A.i70[i]; r.pcd += A.pcd[i]; }
    byM.set(A.mun[i], (byM.get(A.mun[i]) || 0) + p);
    const b = A.bibN[A.bib[i]]; if (b) byB.set(b, (byB.get(b) || 0) + p);
    if (A.fcu[i] >= 0) { const x = byF.get(A.fcu[i]) || {p:0, hi:false}; x.p += p; x.hi = x.hi || hi; byF.set(A.fcu[i], x); }
  }
  const srt = m => [...m.entries()].sort((a, b) => (b[1].p ?? b[1]) - (a[1].p ?? a[1]));
  r.muns = srt(byM).map(([m, p]) => [A.muns[m], p]); r.bai = srt(byB).slice(0, 8); r.fcu = srt(byF).map(([f, x]) => [A.fN[f], x.p, x.hi]);
  // dados operacionais
  const inS = (la, lo) => inShape(sh, la, lo);
  const ctr = sh.type === 'circle' ? sh.c : [(s+n)/2, (w+e)/2];
  r.plu = (D.plu ? D.plu.st : []).filter(x => x[16] <= 60 && x[4] != null && inS(x[4], x[5]));
  if (!r.plu.length && D.plu) { const near = D.plu.st.filter(x => x[16] <= 60 && x[4] != null).map(x => [x, hav(ctr[0], ctr[1], x[4], x[5])]).sort((a, b) => a[1] - b[1])[0]; if (near) r.pluNear = near; }
  r.st = D.stations.filter(x => x.lat != null && inS(x.lat, x.lon));
  r.sir = ((D.sirenes || {}).s || []).filter(x => inS(x[0], x[1]));
  const HH = (D.hosp || {}).h || [];
  r.hospIn = HH.filter(h => inS(h[3], h[4]));
  r.hospNear = HH.filter(h => h[2] !== 73 && h[11] && h[11][0] >= 20).map(h => [h, hav(ctr[0], ctr[1], h[3], h[4])]).sort((a, b) => a[1] - b[1]).slice(0, 3);
  r.utiNear = HH.filter(h => h[11] && h[11][2] > 0).map(h => [h, hav(ctr[0], ctr[1], h[3], h[4])]).sort((a, b) => a[1] - b[1])[0];
  r.obm = D.obm.u.filter(u => !u.esp).map(u => [u, hav(ctr[0], ctr[1], u.la, u.lo)]).sort((a, b) => a[1] - b[1]);
  r.obmIn = r.obm.filter(([u]) => inS(u.la, u.lo)); r.obmNear = r.obm.slice(0, 3);
  r.cem = r.muns.map(([m]) => { const f = D.mun.features.find(x => norm(x.properties.n) === norm(m)); return f ? [m, f.properties.hid, f.properties.geo] : null; }).filter(Boolean);
  return r;
}
function shapeDesc(sh){
  return sh.type === 'circle' ? `Raio de ${fdist(sh.r)} em ${sh.c[0].toFixed(5)}, ${sh.c[1].toFixed(5)}`
    : `Polígono desenhado (${polyKm2(sh.pts).toLocaleString('pt-BR', {maximumFractionDigits:2})} km²)`;
}
function cbar(arr, col, ord){
  const t = arr.reduce((a, b) => a + b, 0) || 1;
  return `<div class="cbar">${ord.map(c => arr[c] ? `<i style="width:${100*arr[c]/t}%;background:${col[c]}" title="${fmt.format(arr[c])}"></i>` : '').join('')}</div>`;
}
function pluLine(x){ return `${x[1]} (${x[2]}): ${fmm(x[7])} mm em 1 h, ${fmm(x[8])} em 3 h, ${fmm(x[9])} em 6 h, ${fmm(x[13])} em 72 h`; }
function showAnalysis(sh, pointI){
  const r = analyze(sh), A = RK.A, NV = {1:'alerta nível 1', 2:'alerta nível 2'};
  OT.last = {sh, r};
  const kp = (v, l, red) => `<div><div class="v num${red ? ' r' : ''}">${v}</div><div class="l">${l}</div></div>`;
  const ridN = A.ridN, rinN = A.rinN;
  const leg = (arr, names, col, ord) => ord.filter(c => arr[c]).reverse().map(c => `<span style="white-space:nowrap;margin-right:8px"><span class="rkb" style="background:${col[c]}"></span>${names[c]} ${fmt.format(arr[c])}</span>`).join('');
  const html = `
    <div class="dh"><div class="ey">${pointI != null ? 'Consulta de ponto' : 'Área selecionada'}</div><h2>${r.muns.slice(0,3).map(x => x[0]).join(', ') || 'Fora dos setores do RJ'}</h2>
      <div class="sub">${shapeDesc(sh)} · ${fmt.format(r.ids.length)} setores censitários</div>
      ${sh.type === 'circle' ? `<div class="radj">Ajustar raio <input id="radIn" type="number" min="100" max="50000" step="100" value="${Math.round(sh.r)}"> m <button class="btn2" id="radGo">Aplicar</button></div>` : ''}</div>
    ${pointI != null ? `<div class="ablk"><h4>Setor no ponto</h4>${sectPopup(pointI)}</div>` : ''}
    <div class="akp">${kp(fmt.format(r.pes), 'pessoas (Censo 2022)')}${kp(fmt.format(r.dom), 'domicílios')}
      ${kp(fmt.format(r.ridMA), 'em setor de risco muito alto de deslizamento', r.ridMA > 0)}${kp(fmt.format(r.rinMA), 'em setor de risco muito alto de inundação', r.rinMA > 0)}</div>
    <div class="abtn"><button class="btn2 pri" id="aCopy">Copiar resumo</button><button class="btn2" id="aCsv">Baixar setores (CSV)</button><button class="btn2" id="aZoom">Aproximar</button><button class="btn2" id="aClr">Limpar</button></div>
    <div class="ablk"><h4>Pessoas mais vulneráveis</h4><table>
      <tr><td></td><td class="r" style="color:var(--muted)">na área</td><td class="r" style="color:var(--muted)">em risco muito alto</td></tr>
      <tr><td>Crianças até 9 anos</td><td class="r">${fmt.format(r.c9a)}</td><td class="r"><b>${fmt.format(r.c9)}</b></td></tr>
      <tr><td>Idosos com 70 anos ou mais</td><td class="r">${fmt.format(r.i70a)}</td><td class="r"><b>${fmt.format(r.i70)}</b></td></tr>
      <tr><td>Pessoas com deficiência</td><td class="r">${fmt.format(r.pcda)}</td><td class="r"><b>${fmt.format(r.pcd)}</b></td></tr></table></div>
    <div class="ablk"><h4>População por classe de risco</h4>
      <div style="font-size:12px">Deslizamento (RiD)</div>${cbar(r.rid, RCOL, [5,4,3,2,1,0])}<div class="note">${leg(r.rid, ridN, RCOL, [1,2,3,4,5,0])}</div>
      <div style="font-size:12px;margin-top:8px">Inundação (RIN)</div>${cbar(r.rin, RCOL, [5,4,3,2,1,0])}<div class="note">${leg(r.rin, rinN, RCOL, [1,2,3,4,5,0])}</div></div>
    <div class="ablk"><h4>Favelas e comunidades urbanas · ${r.fcu.length}</h4>${r.fcu.length ? `<table>${r.fcu.slice(0,10).map(([nm, p, hi]) => `<tr><td>${hi ? '<span class="rkb" style="background:#6f42c1" title="tem setor de risco muito alto"></span>' : '<span class="rkb" style="background:transparent;border-color:var(--line)"></span>'}${nm}</td><td class="r">${fmt.format(p)}</td></tr>`).join('')}</table>${r.fcu.length > 10 ? `<div class="note">e mais ${r.fcu.length - 10}.</div>` : ''}<div class="note">Roxo: comunidade com setor de risco muito alto na área.</div>` : '<div class="note">Nenhuma na área.</div>'}</div>
    ${r.bai.length ? `<div class="ablk"><h4>Bairros</h4><div class="note">${r.bai.map(([b, p]) => `${b} (${fmt.format(p)})`).join('; ')}</div></div>` : ''}
    <div class="ablk"><h4>Agora na área</h4>
      <div style="font-size:12px;line-height:1.5">
      <b>Chuva:</b> ${r.plu.length ? r.plu.sort((a, b) => (b[8] || 0) - (a[8] || 0)).slice(0, 4).map(pluLine).join('<br>') : r.pluNear ? `nenhum pluviômetro na área; o mais próximo, a ${fdist(r.pluNear[1])}: ${pluLine(r.pluNear[0])}` : 'sem pluviômetro.'}<br>
      <b>Sirenes:</b> ${r.sir.length ? r.sir.map(x => `${x[2]} (${x[5] === 'tocando' ? '<b style="color:#c92a2a">tocando</b>' : x[5] === 'atrasada' ? 'sem comunicação' : 'em espera'})`).join('; ') : 'nenhuma na área.'}<br>
      <b>Rios:</b> ${r.st.length ? r.st.map(x => `${x.name} ${M(x.now)} m (${ST[x.status].t.toLowerCase()})`).join('; ') : 'nenhuma estação na área.'}<br>
      <b>CEMADEN-RJ:</b> ${r.cem.map(([m, h, g]) => `${m}: hidrológico ${RISK[h].t.toLowerCase()}, deslizamento ${RISK[g].t.toLowerCase()}`).join('; ') || '—'}<br>
      <b>Hospitais:</b> ${r.hospIn.length ? r.hospIn.length + ' na área (' + r.hospIn.filter(h => h[2] === 73).length + ' de pronto atendimento). ' : 'nenhum na área. '}Mais próximos: ${r.hospNear.map(([h, d]) => `${h[1]} (${fdist(d)}; ${h[11][0]} leitos, ${h[11][2]} UTI)`).join('; ')}${r.utiNear && !r.hospNear.some(([h]) => h === r.utiNear[0]) ? `. UTI mais próxima: ${r.utiNear[0][1]} (${fdist(r.utiNear[1])})` : ''}.<br>
      <b>Quartéis:</b> ${r.obmNear.map(([u, d]) => `${u.d} (${u.cba}, ${fdist(d)} em linha reta${u.nv ? ', <b style="color:#c92a2a">' + NV[u.nv] + '</b>' : ''}${u.grd ? ', sede de GRD' : ''})`).join('; ')}</div></div>
    <div class="ablk note">Entram os setores cujo ponto central fica dentro da área. Riscos: CEPEDEC/SEDEC-RJ (classes relativas). População: IBGE, Censo 2022. É a população residente, não a de pessoas atingidas.</div>`;
  openDetail(html);
  const g = id => document.getElementById(id);
  g('aCopy').onclick = () => copyText(summaryText(r, sh));
  g('aCsv').onclick = () => csvDownload(r, sh);
  g('aZoom').onclick = () => zoomShape();
  g('aClr').onclick = () => { clearShape(); closeDetail(); };
  if (g('radGo')) { const go = () => { const v = +g('radIn').value; if (v >= 50) { sh.r = v; drawShapeL(sh); showAnalysis(sh); } }; g('radGo').onclick = go; g('radIn').onkeydown = e => { if (e.key === 'Enter') go(); }; }
}
function summaryText(r, sh){
  const L1 = [`*Análise de área* · ${r.muns.slice(0,3).map(x => x[0]).join(', ')}`, shapeDesc(sh),
    `Pessoas: ${fmt.format(r.pes)} · domicílios: ${fmt.format(r.dom)}`,
    `Em setor de risco muito alto: deslizamento ${fmt.format(r.ridMA)} · inundação ${fmt.format(r.rinMA)}`,
    `Nesses setores: ${fmt.format(r.c9)} crianças até 9 anos, ${fmt.format(r.i70)} idosos 70+, ${fmt.format(r.pcd)} pessoas com deficiência`];
  if (r.fcu.length) L1.push(`Comunidades (${r.fcu.length}): ${r.fcu.slice(0,6).map(([n, p]) => `${n} (${fmt.format(p)})`).join(', ')}`);
  if (r.sir.length) L1.push(`Sirenes na área: ${r.sir.length} (${r.sir.filter(x => x[5] === 'tocando').length} tocando)`);
  if (r.plu.length) L1.push('Chuva: ' + r.plu.slice(0,2).map(x => `${x[1]} ${fmm(x[7])} mm/1 h, ${fmm(x[8])} mm/3 h`).join('; '));
  if (r.hospNear.length) L1.push('Hospitais mais próximos: ' + r.hospNear.map(([h, d]) => `${h[1]} (${fdist(d)}, ${h[11][0]} leitos, ${h[11][2]} UTI)`).join('; '));
  L1.push('Quartel mais próximo: ' + r.obmNear.slice(0,1).map(([u, d]) => `${u.d} (${u.cba}), ${fdist(d)}`).join(''));
  L1.push('_Fontes: IBGE Censo 2022; CEPEDEC/SEDEC-RJ; CEMADEN; CNES._');
  return L1.join('\n');
}
function copyText(t){
  const done = () => rkToast('Resumo copiado. Cole no WhatsApp ou no e-mail.');
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(t).then(done, () => fallbackCopy(t, done)); else fallbackCopy(t, done);
}
function fallbackCopy(t, done){ const a = document.createElement('textarea'); a.value = t; document.body.appendChild(a); a.select(); try { document.execCommand('copy'); done(); } catch(e) { prompt('Copie o resumo:', t); } a.remove(); }
function csvDownload(r){
  const A = RK.A, H = ['setor_IBGE','municipio','bairro','favela_comunidade','pessoas','domicilios','ate_9_anos','70_mais','com_deficiencia','risco_deslizamento','risco_inundacao','risco_incendio'];
  const q = v => /[;"\n]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : v;
  const rows = r.ids.map(i => [A.cd[i], A.muns[A.mun[i]], A.bibN[A.bib[i]], A.fcu[i] >= 0 ? A.fN[A.fcu[i]] : '', A.pes[i], A.dom[i], A.c9[i], A.i70[i], A.pcd[i], A.ridN[A.rid[i]], A.rinN[A.rin[i]], A.rivN[A.riv[i]]].map(q).join(';'));
  const b = new Blob(['﻿' + [H.join(';'), ...rows].join('\r\n')], {type:'text/csv;charset=utf-8'});
  const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = 'setores_area_selecionada.csv'; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function rkToast(t){ rkMsg(t); clearTimeout(OT.tt); OT.tt = setTimeout(() => rkMsg(''), 3500); }

// ---------- desenho ----------
const SHST = {pane:'imp', color:'#d9480f', weight:2.5, dashArray:'7 5', fillColor:'#d9480f', fillOpacity:.07, interactive:false};
function drawShapeL(sh){ if (OT.shapeL) OT.shapeL.remove(); OT.shape = sh; OT.shapeL = sh.type === 'circle' ? L.circle(sh.c, Object.assign({radius:sh.r}, SHST)).addTo(map) : L.polygon(sh.pts, SHST).addTo(map); }
function clearShape(){ if (OT.shapeL) OT.shapeL.remove(); OT.shapeL = null; OT.shape = null; if (OT.pin) { OT.pin.remove(); OT.pin = null; } }
function zoomShape(){ if (OT.shapeL) map.fitBounds(OT.shapeL.getBounds(), {padding:[30,30], maxZoom:16}); }
function setTool(m){
  OT.mode = OT.mode === m ? null : m;
  document.querySelectorAll('.otool [data-t]').forEach(b => b.classList.toggle('on', b.dataset.t === OT.mode));
  const el = map.getContainer(); el.classList.toggle('drawing', !!OT.mode);
  const H = {pt:'Clique no mapa para consultar o local (setor e raio de 1 km).', circ:'Clique no centro e arraste até o tamanho do raio. Esc cancela.', poly:'Clique e arraste contornando a área. Solte para fechar. Esc cancela.'};
  document.getElementById('otHint').textContent = OT.mode ? H[OT.mode] : 'Busque um lugar ou escolha uma ferramenta para analisar a população e o risco de uma área.';
  if (OT.mode === 'circ' || OT.mode === 'poly') map.dragging.disable(); else map.dragging.enable();
  if (OT.mode) riskLoad();
}
function evLL(e){ return map.mouseEventToLatLng(e); }
function tdown(e){
  if (!OT.mode || OT.mode === 'pt' || e.button !== 0 || e.target.closest('.leaflet-control')) return;
  e.preventDefault(); e.stopPropagation(); try { map.getContainer().setPointerCapture(e.pointerId); } catch(_) {}
  const ll = evLL(e); OT.draw = {c:ll, r:0, pts:[[ll.lat, ll.lng]], last:[e.clientX, e.clientY]};
  OT.tmp = OT.mode === 'circ' ? L.circle(ll, Object.assign({radius:1}, SHST)).addTo(map) : L.polyline([ll], SHST).addTo(map);
}
function tmove(e){
  const d = OT.draw; if (!d) return; e.preventDefault(); const ll = evLL(e), tip = OT.tip;
  if (OT.mode === 'circ') { d.r = hav(d.c.lat, d.c.lng, ll.lat, ll.lng); OT.tmp.setRadius(Math.max(1, d.r)); tip.textContent = 'Raio ' + fdist(d.r); }
  else { if (Math.hypot(e.clientX-d.last[0], e.clientY-d.last[1]) < 4) return; d.last = [e.clientX, e.clientY]; d.pts.push([ll.lat, ll.lng]); OT.tmp.setLatLngs(d.pts); tip.textContent = 'Solte para fechar'; }
  tip.style.display = 'block'; tip.style.left = (e.clientX + 14) + 'px'; tip.style.top = (e.clientY + 14) + 'px';
}
async function tup(e){
  const d = OT.draw; if (!d) return; e.preventDefault(); OT.draw = null; OT.tip.style.display = 'none'; if (OT.tmp) { OT.tmp.remove(); OT.tmp = null; }
  let sh;
  if (OT.mode === 'circ') sh = {type:'circle', c:[d.c.lat, d.c.lng], r:d.r < 50 ? 1000 : d.r};
  else { if (d.pts.length < 4) return; sh = {type:'poly', pts:d.pts}; }
  const m = OT.mode; setTool(m); drawShapeL(sh);
  await riskLoad(); if (RK.loaded) showAnalysis(sh);
}
async function pointAt(ll, title){
  await riskLoad(); if (!RK.loaded) return;
  if (OT.pin) OT.pin.remove();
  OT.pin = L.circleMarker(ll, {pane:'imp', radius:7, color:'#fff', weight:3, fillColor:'#d9480f', fillOpacity:1}).addTo(map);
  const sh = {type:'circle', c:[ll.lat, ll.lng], r:1000}; drawShapeL(sh);
  showAnalysis(sh, rkFind(RK.vtS, ll, 'i'));
}

// ---------- busca ----------
async function search(q){
  const box = document.getElementById('otRes'), n = norm(q.trim()), G = [];
  if (!n) { box.innerHTML = ''; return; }
  const c = parseCoords(q);
  if (c) G.push(['Coordenadas', [{l:`${c.lat.toFixed(6)}, ${c.lon.toFixed(6)}`, s:c.how + (inRJ(c.lat, c.lon) ? '' : ' · fora do RJ'), a:() => { map.flyTo([c.lat, c.lon], 15); pointAt(L.latLng(c.lat, c.lon)); }}]]);
  if (n.length >= 2 && !c) {
    const sc = s => { const t = norm(s); return t === n ? 0 : t.startsWith(n) ? 1 : t.includes(' ' + n) ? 2 : t.includes(n) ? 3 : 9; };
    const top = (arr, f, k = 5) => arr.map(x => [x, sc(f(x))]).filter(x => x[1] < 9).sort((a, b) => a[1] - b[1]).slice(0, k).map(x => x[0]);
    G.push(['Municípios', top(D.mun.features, f => f.properties.n, 4).map(f => ({l:f.properties.n, s:'município', a:() => { const ly = munLayers[f.properties.n]; if (ly) map.fitBounds(ly.getBounds(), {padding:[20,20]}); }}))]);
    G.push(['Quartéis', top(D.obm.u, u => u.d + ' ' + (u.m || ''), 4).map(u => ({l:u.d, s:u.cba + (u.nv ? ' · em alerta' : ''), a:() => map.flyTo([u.la, u.lo], 13)}))]);
    G.push(['Hospitais e UPA', top((D.hosp || {}).h || [], h => h[1] + ' ' + h[5] + ' ' + h[6], 4).map(h => ({l:h[1], s:h[5] + ' · ' + (h[11] ? h[11][0] + ' leitos, ' + h[11][2] + ' UTI' : HTP[h[2]]), a:() => { const ly = h[2] === 73 ? 'upa' : (h[14] && h[14] !== 'P') ? 'hpri' : 'hosp'; if (!LY[ly].on) setLayer(ly, true); map.flyTo([h[3], h[4]], 15); }}))]);
    G.push(['Sirenes', top((D.sirenes || {}).s || [], x => x[2] + ' ' + x[3] + ' ' + x[4], 4).map(x => ({l:'Sirene ' + x[2], s:x[4] + ' · ' + (x[5] === 'tocando' ? 'tocando' : x[5] === 'atrasada' ? 'sem comunicação' : 'em espera'), a:() => map.flyTo([x[0], x[1]], 15)}))]);
    G.push(['Estações de rio', top(D.stations, x => x.name + ' ' + x.river, 3).map(x => ({l:x.name, s:x.river + ' · ' + ST[x.status].t, a:() => showStation(x.code, true)}))]);
    if (D.plu) G.push(['Pluviômetros', top(D.plu.st.filter(x => x[4] != null), x => x[1] + ' ' + x[2], 3).map(x => ({l:x[1], s:x[2] + ` · ${fmm(x[8])} mm em 3 h`, a:() => { map.flyTo([x[4], x[5]], 14); }}))]);
    if (RK.loaded) {
      const A = RK.A;
      G.push(['Favelas e comunidades', top(A.fN.map((x, i) => i), i => A.fN[i], 5).map(i => ({l:A.fN[i], s:A.muns[A.fM[i]] + ' · ' + fmt.format(A.fP[i]) + ' pessoas', a:() => flyToSect(j => A.fcu[j] === i)}))]);
      const bs = []; for (let i = 1; i < A.bibN.length; i++) bs.push(i);
      G.push(['Bairros', top(bs, i => A.bibN[i], 5).map(i => ({l:A.bibN[i], s:'bairro', a:() => flyToSect(j => A.bib[j] === i)}))]);
    } else G.push(['', [{l:'Buscar também bairros e comunidades', s:'carrega as camadas de risco (6 MB)', a:async () => { await riskLoad(); search(q); }, keep:true}]]);
  }
  box.innerHTML = G.filter(g => g[1].length).map((g, gi) => `<div class="g">${g[0]}</div>` + g[1].map((it, k) => `<div class="it" data-k="${gi}:${k}">${it.l}<span>${it.s}</span></div>`).join('')).join('') || '<div class="hint" style="padding:6px">Nada encontrado. Tente município, bairro, comunidade, quartel ou coordenadas (decimal, GMS ou UTM).</div>';
  box.querySelectorAll('.it').forEach(el => el.onclick = () => { const [gi, k] = el.dataset.k.split(':').map(Number); const it = G.filter(g => g[1].length)[gi][1][k]; if (!it.keep) box.innerHTML = ''; it.a(); });
}
function flyToSect(pred){
  const A = RK.A; let s = 90, w = 180, n = -90, e = -180, any = false;
  for (let i = 0; i < A.n; i++) if (pred(i)) { any = true; const la = A.ly[i]/1e4, lo = A.lx[i]/1e4; s = Math.min(s, la); n = Math.max(n, la); w = Math.min(w, lo); e = Math.max(e, lo); }
  if (any) map.fitBounds([[s-.004, w-.004], [n+.004, e+.004]], {maxZoom:16});
}

function toolsInit(){
  OT.tip = document.createElement('div'); OT.tip.className = 'drawtip'; document.body.appendChild(OT.tip);
  const C = L.control({position:'topleft'});
  C.onAdd = () => {
    const d = L.DomUtil.create('div', 'otool');
    d.innerHTML = `<div class="tt2" id="otHd" title="Minimizar ou abrir"><span>Ferramentas do operador</span><span class="mn" id="otMn">–</span></div><div class="bd">
      <div class="srch"><input class="q" id="otQ" type="search" placeholder="Município, bairro, comunidade, hospital, quartel ou coordenada" autocomplete="off"></div>
      <div class="res" id="otRes"></div>
      <div class="seg"><button data-t="pt" title="Consultar um ponto"><b>◎</b>Ponto</button><button data-t="circ" title="Selecionar por raio"><b>◯</b>Raio</button><button data-t="poly" title="Desenhar um polígono à mão livre"><b>⬠</b>Polígono</button><button id="otClr" title="Limpar a seleção"><b>✕</b>Limpar</button></div>
      <div class="hint" id="otHint">Busque um lugar ou escolha uma ferramenta para analisar a população e o risco de uma área.</div></div>`;
    L.DomEvent.disableClickPropagation(d); L.DomEvent.disableScrollPropagation(d);
    let to; d.querySelector('#otQ').oninput = e => { clearTimeout(to); to = setTimeout(() => search(e.target.value), 180); };
    d.querySelector('#otQ').onkeydown = e => { if (e.key === 'Enter') { const f = d.querySelector('#otRes .it'); if (f) f.click(); } if (e.key === 'Escape') { e.target.value = ''; search(''); } };
    d.querySelectorAll('[data-t]').forEach(b => b.onclick = () => setTool(b.dataset.t));
    d.querySelector('#otClr').onclick = () => { setTool(null); OT.mode = null; document.querySelectorAll('.otool [data-t]').forEach(b => b.classList.remove('on')); clearShape(); closeDetail(); };
    const setMin = v => { d.classList.toggle('min', v); d.querySelector('#otMn').textContent = v ? '+' : '–'; try { localStorage.setItem('hidro_tools_min', v ? '1' : '0'); } catch(e) {} };
    d.querySelector('#otHd').onclick = () => setMin(!d.classList.contains('min'));
    let m0 = innerWidth < 700; try { const v = localStorage.getItem('hidro_tools_min'); if (v != null) m0 = v === '1'; } catch(e) {}
    setMin(m0);
    return d;
  };
  // botão para recolher o painel lateral
  const T = L.control({position:'topleft'});
  T.onAdd = () => {
    const b = L.DomUtil.create('button', 'sidetg'); b.type = 'button';
    const app = document.querySelector('.app');
    const set = v => { app.classList.toggle('sideoff', v); b.textContent = v ? '▶ Abrir painel' : '◀ Recolher painel'; b.title = v ? 'Mostrar o painel lateral' : 'Esconder o painel lateral e ampliar o mapa'; setTimeout(() => map.invalidateSize(), 60); try { localStorage.setItem('hidro_side_off', v ? '1' : '0'); } catch(e) {} };
    b.onclick = () => set(!app.classList.contains('sideoff'));
    let v0 = false; try { v0 = localStorage.getItem('hidro_side_off') === '1'; } catch(e) {}
    set(v0);
    L.DomEvent.disableClickPropagation(b); return b;
  };
  T.addTo(map);
  C.addTo(map);
  const el = map.getContainer();
  el.addEventListener('pointerdown', tdown, true); el.addEventListener('pointermove', tmove, true); el.addEventListener('pointerup', tup, true); el.addEventListener('pointercancel', tup, true);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && OT.mode) { if (OT.tmp) { OT.tmp.remove(); OT.tmp = null; OT.draw = null; } setTool(OT.mode); } });
  map.on('click', e => { if (OT.mode === 'pt') { pointAt(e.latlng); setTool('pt'); } });
}

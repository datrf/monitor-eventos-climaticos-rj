// Riscos por setor (CEPEDEC/SEDEC-RJ, IBGE Censo 2022) e impacto possível
const RK = {loaded:false, loading:null, A:null, vtS:null, vtF:null, sect:null, fcuL:null, err:null};
const RCOL = ['#AEB6BF','#28a745','#ffe510','#fd7e14','#dc3545','#6f42c1'];
const RIVCOL = ['#ffe510','#fd7e14','#dc3545','#6f42c1','#AEB6BF'];
const RTH = {
  srid:{k:'rid', N:'ridN', t:'Risco de deslizamento por setor (RiD)', col:RCOL, ord:[1,2,3,4,5,0], none:0,
        note:'Classes relativas: cada uma reúne 20% dos setores do estado. "Muito alto" é o quinto mais crítico.'},
  srin:{k:'rin', N:'rinN', t:'Risco de inundação por setor (RIN)', col:RCOL, ord:[1,2,3,4,5,0], none:0,
        note:'Índice do CEPEDEC (exposição, vulnerabilidade e ameaça). Setores sem classificação em cinza.'},
  sriv:{k:'riv', N:'rivN', t:'Risco de incêndio em vegetação por setor (RIV)', col:RIVCOL, ord:[0,1,2,3,4], none:4,
        note:'Útil fora do período de chuvas.'}
};
const nf = v => v == null ? '—' : fmt.format(Math.round(v));

function rkMsg(t){
  let el = document.getElementById('rkmsg');
  if (!el) { el = document.createElement('div'); el.id = 'rkmsg'; el.className = 'rkmsg'; document.getElementById('map').appendChild(el); }
  el.textContent = t || ''; el.hidden = !t;
}
function rkScript(src){ return new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); }
async function rkGz(url){
  const r = await fetch(url); let b = new Uint8Array(await r.arrayBuffer());
  if (!(b[0] === 0x1f && b[1] === 0x8b) && b[0] !== 0x7b) { const t = new TextDecoder().decode(b).trim(); const bin = atob(t); b = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) b[i] = bin.charCodeAt(i); }
  if (b[0] === 0x1f && b[1] === 0x8b) {
    const ds = new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'));
    return JSON.parse(await new Response(ds).text());
  }
  return JSON.parse(new TextDecoder().decode(b));
}
function riskLoad(){
  if (RK.loaded) return Promise.resolve();
  if (RK.loading) return RK.loading;
  RK.loading = (async () => {
    try {
      if (typeof DecompressionStream === 'undefined') throw new Error('Navegador sem suporte a descompressão. Use Chrome, Edge ou Firefox atualizados.');
      rkMsg('Carregando camadas de risco (cerca de 6 MB)…');
      await rkScript('risk/libs.js');
      const [ts, ft, at] = await Promise.all([rkGz('risk/setores.topo.gz.txt'), rkGz('risk/fcu.topo.gz.txt'), rkGz('risk/attr.json.gz.txt')]);
      rkMsg('Preparando o desenho dos setores…');
      await new Promise(r => setTimeout(r, 30));
      RK.A = at;
      const FS = topojson.feature(ts, ts.objects.setores).features;
      const of = Object.values(ft.objects)[0]; of.geometries.forEach((g,i) => { g.properties = {fid:i}; });
      const FF = topojson.feature(ft, of).features;
      const vo = {maxZoom:16, indexMaxZoom:5, indexMaxPoints:100000, tolerance:2.5, extent:4096, buffer:48};
      RK.vtS = geojsonvt({type:'FeatureCollection', features:FS}, vo);
      RK.vtF = geojsonvt({type:'FeatureCollection', features:FF}, vo);
      RK.loaded = true; rkMsg('');
    } catch(e) { RK.err = e; rkMsg('Não foi possível carregar as camadas de risco: ' + (e.message || e)); RK.loading = null; }
  })();
  return RK.loading;
}
function rkPoly(ctx, geom, k){ for (const ring of geom) { for (let j = 0; j < ring.length; j++) { const p = ring[j]; j ? ctx.lineTo(p[0]*k, p[1]*k) : ctx.moveTo(p[0]*k, p[1]*k); } ctx.closePath(); } }
const RkGrid = L.GridLayer.extend({
  onAdd(m){ L.GridLayer.prototype.onAdd.call(this, m); if (!RK.loaded) riskLoad().then(() => this.redraw()); },
  createTile(coords){
    const c = L.DomUtil.create('canvas','leaflet-tile'), s = this.getTileSize(), dpr = window.devicePixelRatio || 1;
    c.width = s.x*dpr; c.height = s.y*dpr; c.style.width = s.x+'px'; c.style.height = s.y+'px';
    const ctx = c.getContext('2d'); ctx.scale(dpr, dpr);
    if (RK.loaded) { try { this.options.draw(ctx, coords); } catch(e) { console.error(e); } }
    return c;
  }
});
function drawSect(ctx, coords){
  const T = RTH[mode]; if (!T) return;
  const t = RK.vtS.getTile(coords.z, coords.x, coords.y); if (!t) return;
  const k = 256/4096, arr = RK.A[T.k];
  for (const c of T.ord) {
    ctx.beginPath(); let any = false;
    for (const f of t.features) if (arr[f.tags.i] === c) { rkPoly(ctx, f.geometry, k); any = true; }
    if (!any) continue;
    ctx.globalAlpha = c === T.none ? fillOp*.35 : fillOp; ctx.fillStyle = T.col[c]; ctx.fill('evenodd');
    if (coords.z >= 12) { ctx.globalAlpha = .7; ctx.strokeStyle = '#ffffff'; ctx.lineWidth = coords.z >= 14 ? .9 : .5; ctx.stroke(); }
  }
  ctx.globalAlpha = 1;
}
function drawFcu(ctx, coords){
  if (coords.z < 10) return;
  const t = RK.vtF.getTile(coords.z, coords.x, coords.y); if (!t) return;
  const k = 256/4096; ctx.beginPath(); for (const f of t.features) rkPoly(ctx, f.geometry, k);
  ctx.fillStyle = 'rgba(194,24,91,.14)'; ctx.fill('evenodd');
  ctx.strokeStyle = 'rgba(255,255,255,.9)'; ctx.lineWidth = coords.z >= 13 ? 3.2 : 2.2; ctx.stroke();
  ctx.strokeStyle = '#c2185b'; ctx.lineWidth = coords.z >= 13 ? 1.6 : 1.1; ctx.stroke();
}
function rkPip(geom, x, y){
  let inside = false;
  for (const ring of geom) for (let i = 0, j = ring.length-1; i < ring.length; j = i++) {
    const a = ring[i], b = ring[j];
    if ((a[1] > y) !== (b[1] > y) && x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1]) + a[0]) inside = !inside;
  }
  return inside;
}
function rkFind(vt, ll, key){
  const z = Math.max(8, Math.min(14, Math.round(map.getZoom()))), n = 2**z;
  const x = (ll.lng+180)/360*n, s = Math.sin(ll.lat*Math.PI/180), y = (0.5 - Math.log((1+s)/(1-s))/(4*Math.PI))*n;
  const tx = Math.floor(x), ty = Math.floor(y), t = vt.getTile(z, tx, ty); if (!t) return null;
  const px = (x-tx)*4096, py = (y-ty)*4096;
  for (const f of t.features) if (f.type === 3 && rkPip(f.geometry, px, py)) return f.tags[key];
  return null;
}
function sectPopup(i){
  const A = RK.A, b = A.bibN[A.bib[i]], fc = A.fcu[i];
  const cl = (k,N,col) => `<span class="rkb" style="background:${col[A[k][i]]}"></span>${A[N][A[k][i]]}`;
  return `<b>${A.muns[A.mun[i]]}</b>${b ? ' · ' + b : ''}` +
    `<table class="ptt"><tr><td>Pessoas</td><td class="r"><b>${nf(A.pes[i])}</b></td><td class="g">Domicílios</td><td class="r"><b>${nf(A.dom[i])}</b></td></tr>` +
    `<tr><td>Até 9 anos</td><td class="r"><b>${nf(A.c9[i])}</b></td><td class="g">70 anos ou +</td><td class="r"><b>${nf(A.i70[i])}</b></td></tr>` +
    `<tr><td>Com deficiência</td><td class="r"><b>${nf(A.pcd[i])}</b></td><td></td><td></td></tr></table>` +
    `Deslizamento: ${cl('rid','ridN',RCOL)}<br>Inundação: ${cl('rin','rinN',RCOL)}<br>Incêndio em vegetação: ${cl('riv','rivN',RIVCOL)}` +
    (fc >= 0 ? `<span class="sub">Comunidade: <b>${A.fN[fc]}</b> (${nf(A.fP[fc])} pessoas)</span>` : '') +
    `<span class="sub">Setor censitário IBGE 2022 · riscos CEPEDEC/SEDEC-RJ</span>`;
}
function fcuPopup(id){
  const A = RK.A;
  return `<b>${A.fN[id]}</b><br>Favela ou comunidade urbana · ${A.muns[A.fM[id]]}<br>${nf(A.fP[id])} pessoas · ${nf(A.fD[id])} domicílios<span class="sub">IBGE, Censo 2022</span>`;
}
function riskClick(e){
  if (!RK.loaded || (typeof OT !== 'undefined' && OT.mode)) return;
  const sOn = !!RTH[mode], fOn = LY.fcu && LY.fcu.on && map.getZoom() >= 10;
  if (!sOn && !fOn) return;
  let html = null;
  if (sOn) { const i = rkFind(RK.vtS, e.latlng, 'i'); if (i != null) html = sectPopup(i); }
  if (!html && fOn) { const f = rkFind(RK.vtF, e.latlng, 'fid'); if (f != null) html = fcuPopup(f); }
  if (html) L.popup({className:'rkpop', maxWidth:280, autoPanPaddingTopLeft:[300,250], autoPanPaddingBottomRight:[300,40]}).setLatLng(e.latlng).setContent(html).openOn(map);
}
function riskMode(m){
  if (!RK.sect) return;
  if (RTH[m]) { if (!map.hasLayer(RK.sect)) RK.sect.addTo(map); else RK.sect.redraw(); }
  else if (map.hasLayer(RK.sect)) RK.sect.remove();
}
function riskLegend(){
  const T = RTH[mode]; if (!T) return null;
  const A = RK.A;
  const names = A ? A[T.N] : (T.k === 'riv' ? ['Baixo','Médio','Alto','Muito alto','Sem valor'] : ['Sem classificação','Muito baixo','Baixo','Médio','Alto','Muito alto']);
  return `<h5>${T.t} · CEPEDEC/SEDEC-RJ</h5>` + [...T.ord].reverse().map(c => `<div class="row"><span class="rq" style="background:${T.col[c]}"></span>${names[c]}</div>`).join('') +
    `<div class="row" style="color:var(--muted);white-space:normal;max-width:220px">${T.note} Clique num setor para ver a população.</div>`;
}
function impTipZone(z){
  return `<b>${z.mun}</b> · chuva forte medida<br>${z.est.join(', ')}: ${fmm(z.r1)} mm em 1 h, ${fmm(z.r3)} em 3 h, ${fmm(z.r6)} em 6 h` +
    `<span class="sub">Num raio de 5 km: <b>${nf(z.ridP)}</b> pessoas em setores de risco muito alto de deslizamento e <b>${nf(z.rinP)}</b> de inundação${z.nfcu ? `; ${z.nfcu} comunidade${z.nfcu > 1 ? 's' : ''}` : ''}.</span>`;
}
function riskInit(){
  map.createPane('sect').style.zIndex = 336; map.createPane('fcu').style.zIndex = 402; map.createPane('imp').style.zIndex = 450;
  RK.sect = new RkGrid({pane:'sect', draw:drawSect, updateWhenZooming:false, keepBuffer:1});
  regLayer('fcu', new RkGrid({pane:'fcu', draw:drawFcu, minZoom:10, updateWhenZooming:false}));
  const I = D.impacto || {chuva:[], rings:[], hid:[]};
  const zm = Object.fromEntries((I.chuva || []).map(z => [z.mun, z]));
  const g = L.layerGroup();
  (I.rings || []).forEach(([la, lo, nm, mun]) => {
    const z = zm[mun];
    L.circle([la, lo], {pane:'imp', radius:(I.raio || 5)*1000, color:'#c92a2a', weight:1.6, dashArray:'6 4', fillColor:'#c92a2a', fillOpacity:.06})
      .bindTooltip(z ? impTipZone(z) : nm, {className:'tt', sticky:true}).addTo(g);
  });
  regLayer('imp', g);
  // sirenes
  map.createPane('sir').style.zIndex = 458;
  const sg = L.layerGroup(), SIRC = {tocando:'#c92a2a', standby:'#2b8a3e', atrasada:'#8a949e'};
  const CHT = ['sem chuva','chuva fraca','chuva moderada','chuva forte','chuva muito forte'];
  ((D.sirenes || {}).s || []).forEach(([la, lo, nm, ba, mu, est, ch, c15, c1, dt, pes, fc, fo]) => {
    const c = SIRC[est] || '#8a949e';
    const ic = L.divIcon({className:'sirmk' + (est === 'tocando' ? ' on' : ''), iconSize:[18,18], iconAnchor:[9,9],
      html:`<svg viewBox="0 0 18 18" width="18" height="18"><circle cx="9" cy="9" r="8" fill="${c}" stroke="#fff" stroke-width="1.6"/><path d="M5.5 11.5h7l-1-4.2a2.5 2.5 0 0 0-5 0z" fill="#fff"/><rect x="5" y="11.8" width="8" height="1.6" rx=".5" fill="#fff"/></svg>`});
    L.marker([la, lo], {icon:ic, pane:'sir'}).bindTooltip(
      `<b>Sirene ${nm}</b><br>${ba ? ba + ' · ' : ''}${mu}<br>Situação: <b style="color:${c}">${est === 'tocando' ? 'TOCANDO' : est === 'atrasada' ? 'sem comunicação recente' : 'em espera'}</b>` +
      `<span class="sub">Chuva: ${c15 != null ? fmm(c15) + ' mm em 15 min, ' : ''}${fmm(c1)} mm em 1 h${ch != null ? ' (' + CHT[ch] + ')' : ''} · ${dt}</span>` +
      (pes != null ? `<span class="sub">${fmt.format(pes)} pessoas num raio de 500 m (Censo 2022)${fc && fc.length ? '; ' + fc.join(', ') : ''}</span>` : '') +
      `<span class="sub">Fonte: ${fo || 'sistema estadual de sirenes (CEMADEN-RJ)'}</span>`, {className:'tt', direction:'top', offset:[0,-8]}).addTo(sg);
  });
  regLayer('sir', sg);
  // hospitais e pronto atendimento (CNES)
  map.createPane('hosp').style.zIndex = 456;
  const hg = L.layerGroup(), pg = L.layerGroup(), ug = L.layerGroup();
  ((D.hosp || {}).h || []).forEach(h => {
    const [c, nm, tp, la, lo, mu, ba, en, tel, h24, fl, cp] = h, upa = tp === 73;
    const lt = cp ? cp[0] : 0, uti = cp ? cp[2] : 0;
    const sz = upa ? 16 : lt >= 200 ? 22 : lt >= 50 ? 19 : 16;
    const ic = L.divIcon({className:'hmk', iconSize:[sz, sz], iconAnchor:[sz/2, sz/2],
      html: upa ? `<svg viewBox="0 0 16 16" width="${sz}" height="${sz}"><rect x="1" y="1" width="14" height="14" rx="3" fill="#e8590c" stroke="#fff" stroke-width="1.4"/><path d="M6.6 4h2.8v2.6H12v2.8H9.4V12H6.6V9.4H4V6.6h2.6z" fill="#fff"/></svg>`
        : hospSvg(h[14] || 'P', uti, sz)});
    L.marker([la, lo], {icon:ic, pane:'hosp'}).bindTooltip(hospTip(h), {className:'tt', direction:'top', offset:[0, -sz/2]}).addTo(upa ? ug : (h[14] && h[14] !== 'P') ? pg : hg);
  });
  regLayer('hosp', hg); regLayer('hpri', pg); regLayer('upa', ug);
  map.on('click', riskClick);
  if (RTH[mode]) riskMode(mode);
}
function renderImpact(){
  const el = document.getElementById('v-imp'); if (!el) return;
  const I = D.impacto;
  if (!I) { el.innerHTML = '<div class="note" style="padding:16px">Sem cálculo de impacto nesta atualização.</div>'; return; }
  const T = I.tot || {};
  const k = (v, l, c) => `<div class="ikpi"><div class="v num"${c ? ` style="color:${c}"` : ''}>${v}</div><div class="l">${l}</div></div>`;
  const zones = (I.chuva || []).map((z, n) => `<div class="izone">
      <div class="izh"><b>${z.mun}</b><button class="btn2" data-iz="${n}">ver no mapa</button></div>
      <div class="izs">Chuva forte medida: ${z.est.join(', ')} · ${fmm(z.r1)} mm em 1 h, ${fmm(z.r3)} em 3 h, ${fmm(z.r6)} em 6 h${z.a72 ? ` · solo ${fmm(z.a72)} mm em 72 h` : ''}</div>
      <div class="izg"><div><b class="num">${nf(z.ridP)}</b><span>risco muito alto de deslizamento</span></div><div><b class="num">${nf(z.rinP)}</b><span>risco muito alto de inundação</span></div>
        <div><b class="num">${nf(z.ridD + z.rinD)}</b><span>domicílios nesses setores</span></div><div><b class="num">${nf(z.c9)} · ${nf(z.i70)} · ${nf(z.pcd)}</b><span>até 9 anos · 70+ · com deficiência</span></div></div>
      ${z.fcu && z.fcu.length ? `<div class="izs"><b>Comunidades nos setores de risco muito alto:</b> ${z.fcu.map(([n, p]) => `${n} (${nf(p)})`).join('; ')}</div>` : '<div class="izs">Nenhuma favela ou comunidade urbana do IBGE nesses setores.</div>'}
      ${z.bai && z.bai.length ? `<div class="izs"><b>Bairros:</b> ${z.bai.map(([n, p]) => `${n} (${nf(p)})`).join('; ')}</div>` : ''}
    </div>`).join('');
  const hid = (I.hid || []).map(h => `<tr><td>${h.mun}</td><td><span class="rkb" style="background:${RISK[h.niv].c}"></span>${RISK[h.niv].t}</td><td class="r num"><b>${nf(h.rinP)}</b></td><td class="r num">${nf(h.i70)}</td><td class="r num">${nf(h.c9)}</td></tr>`).join('');
  const SS = (D.sirenes || {}).s || [], nT = SS.filter(x => x[5] === 'tocando'), nA = SS.filter(x => x[5] === 'atrasada').length;
  const sirB = SS.length ? `<div class="izone" style="border-left-color:${nT.length ? '#c92a2a' : '#2b8a3e'}"><div class="izh"><b>Sirenes de alerta</b><span class="note">${D.sirenes.ts}</span></div>
    <div class="izs">${nT.length ? `<b style="color:#c92a2a">${nT.length} tocando</b>: ${nT.map(x => x[2] + ' (' + x[4] + ')').join('; ')}. ` : '<b>Nenhuma tocando.</b> '}${SS.length - nT.length - nA} em espera e ${nA} sem comunicação recente, em ${new Set(SS.map(x => x[4])).size} municípios.${D.nit_estagio ? ` Niterói em estágio <b>${D.nit_estagio.est}</b> (${D.nit_estagio.ts.slice(11)}).` : ''}</div></div>` : '';
  el.innerHTML = `<div class="secth">Impacto possível · ${I.ts || ''}</div>${sirB}
    <div class="ikr">${k(nf(T.expP), 'pessoas em setores de risco muito alto na área de chuva forte', '#c92a2a')}${k(nf(T.ridP), 'deslizamento')}${k(nf(T.rinP), 'inundação')}${k(nf(T.nfcu), 'comunidades')}</div>
    <div class="note" style="padding:0 16px 10px">Área: raio de ${I.raio || 5} km em torno de cada pluviômetro com chuva forte (10 mm em 1 h, 30 mm em 3 h ou 25 mm em 6 h). Conta só os setores censitários classificados como <b>muito alto</b> nos índices do CEPEDEC/SEDEC-RJ, com a população do Censo 2022. É uma estimativa de quem mora em área mais crítica, não de pessoas atingidas.</div>
    ${zones || '<div class="note" style="padding:0 16px 12px">Nenhum pluviômetro com chuva forte agora.</div>'}
    <div class="secth">Municípios em risco hidrológico alto ou muito alto (CEMADEN-RJ)</div>
    <table><thead><tr><th>Município</th><th>Risco</th><th class="r">Pessoas em setor de inundação muito alto</th><th class="r">70+</th><th class="r">Até 9</th></tr></thead><tbody>${hid || '<tr><td colspan="5">Nenhum.</td></tr>'}</tbody></table>
    <div class="note" style="padding:10px 16px">Aqui o município inteiro entra na conta. Total: <b>${nf(T.hidRin)}</b> pessoas em setores de risco muito alto de inundação nesses municípios.</div>
    <div class="note" style="padding:0 16px 14px">Fontes: índices RiD, RIN e RIV do CEPEDEC/SEDEC-RJ; setores, bairros e favelas e comunidades urbanas do IBGE, Censo 2022; chuva dos pluviômetros CEMADEN e Alerta Rio; risco municipal do CEMADEN-RJ. Para ver os setores, escolha "Risco de deslizamento por setor" ou "Risco de inundação por setor" em Camadas.</div>`;
  el.querySelectorAll('[data-iz]').forEach(b => b.onclick = () => {
    const z = I.chuva[+b.dataset.iz], r = I.rings.find(x => x[3] === z.mun);
    if (r) { setLayer('imp', true); map.flyTo([r[0], r[1]], 12, {duration:.6}); }
  });
}

const HTP = {5:'Hospital geral', 7:'Hospital especializado', 15:'Unidade mista', 73:'Pronto atendimento'};
const HCOL = {P:'#c92a2a', F:'#0c8599', R:'#1c7ed6'};
const HNAT = {P:'Público', F:'Privado sem fins lucrativos (filantrópico ou associação)', R:'Privado'};
function hospSvg(k, uti, sz){
  const c = HCOL[k] || HCOL.P;
  return k === 'P'
    ? `<svg viewBox="0 0 16 16" width="${sz}" height="${sz}"><circle cx="8" cy="8" r="7" fill="${uti ? c : '#fff'}" stroke="${uti ? '#fff' : c}" stroke-width="1.5"/><path d="M6.8 3.8h2.4v3h3v2.4h-3v3H6.8v-3h-3V6.8h3z" fill="${uti ? '#fff' : c}"/></svg>`
    : `<svg viewBox="0 0 16 16" width="${sz}" height="${sz}"><path d="M8 1 15 8 8 15 1 8z" fill="${uti ? c : '#fff'}" stroke="${uti ? '#fff' : c}" stroke-width="1.5"/><path d="M7.1 4.6h1.8v2.5h2.5v1.8H8.9v2.5H7.1V8.9H4.6V7.1h2.5z" fill="${uti ? '#fff' : c}"/></svg>`;
}
function hospCap(cp){
  if (!cp) return 'Leitos: sem dado no CNES';
  const u = [cp[4] ? cp[4] + ' adulto' : '', cp[5] ? cp[5] + ' pediátrica' : '', cp[6] ? cp[6] + ' neonatal' : '', cp[7] ? cp[7] + ' queimados' : ''].filter(Boolean);
  return `Leitos: <b>${cp[0]}</b> (${cp[1]} SUS) · UTI: <b>${cp[2]}</b>${cp[2] ? ' (' + cp[3] + ' SUS' + (u.length ? '; ' + u.join(', ') : '') + ')' : ''}`;
}
function hospTip(h){
  const [c, nm, tp, la, lo, mu, ba, en, tel, h24, fl, cp] = h;
  const sv = [fl[0] === '1' ? 'centro cirúrgico' : '', fl[1] === '1' ? 'obstétrico' : '', fl[2] === '1' ? 'neonatal' : ''].filter(Boolean);
  return `<b>${nm}</b><br>${HTP[tp] || ''} · ${mu}${ba ? ' · ' + ba : ''}` +
    (h[14] ? `<br><b style="color:${HCOL[h[14]] || 'inherit'}">${HNAT[h[14]] || 'Natureza não informada'}</b>${h[15] && h[14] !== 'P' ? ' · atende SUS' : ''}` : '') +
    `<span class="sub">${hospCap(cp)}</span>` +
    `<span class="sub">${h24 ? 'Atendimento 24 h' : 'Sem plantão 24 h no CNES'}${fl[4] === '1' ? ' · atende SUS' : ''}${sv.length ? ' · ' + sv.join(', ') : ''}</span>` +
    `<span class="sub">${en}${tel ? ' · tel. ' + tel : ''} · CNES ${c}${h[13] ? ' · natureza jurídica ' + h[13] : ''}${h[12] ? ' · <i>posição aproximada (endereço não localizado)</i>' : ''}</span>`;
}

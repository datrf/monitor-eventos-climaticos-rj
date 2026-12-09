// Camadas novas de fogo e relevo (todas desligadas por padrão):
//  - preenchimento "Risco de fogo previsto (INPE)", por município, hoje e +3 dias;
//  - focos preliminares dos arquivos de 10 minutos do INPE (últimas 3 h);
//  - mapa base de relevo com curvas de nível (OpenTopoMap).
// Só acrescenta: nada do mapa, dos alertas ou dos relatórios existentes é alterado.
const RFC = [{t:'Mínimo', c:'#a5d8ff', f:'abaixo de 0,15'}, {t:'Baixo', c:'#8ce99a', f:'0,15 a 0,40'}, {t:'Médio', c:'#ffd43b', f:'0,40 a 0,70'},
             {t:'Alto', c:'#fd7e14', f:'0,70 a 0,95'}, {t:'Crítico', c:'#e03131', f:'acima de 0,95'}];
let RFDAY = 0;
function rfK(v){ return v == null ? null : v < 15 ? 0 : v < 40 ? 1 : v < 70 ? 2 : v < 95 ? 3 : 4; }
function rfOf(n){ const R = D.riscofogo; if (!R || !R.m || !R.m[n]) return null; return R.m[n][RFDAY] || null; }
function rfStyle(p){
  const line = (typeof dark !== 'undefined' && dark) ? '#0f1418' : '#ffffff', x = rfOf(p.n), k = x ? rfK(x[0]) : null;
  return {stroke:false, color:line, weight:0, fillColor:k == null ? '#dcd8d0' : RFC[k].c, fillOpacity:fillOp};
}
function rfTip(p){
  const R = D.riscofogo; if (!R) return `<b>${p.n}</b><br>Risco de fogo do INPE ainda não coletado.`;
  const x = rfOf(p.n);
  if (!x) return `<b>${p.n}</b><br>Risco de fogo INPE · ${R.dias[RFDAY]}: <b>sem valor</b><span class="sub">O INPE não calcula o risco em área urbana densa nem em água.</span>`;
  const k = rfK(x[0]);
  return `<b>${p.n}</b><br>Risco de fogo INPE · ${R.dias[RFDAY]}: <b style="color:${RFC[k].c === '#ffd43b' ? '#9a7200' : RFC[k].c}">${RFC[k].t}</b>` +
    `<br>Nível (percentil 90): ${(x[0] / 100).toLocaleString('pt-BR', {minimumFractionDigits:2})} · mediana ${(x[1] / 100).toLocaleString('pt-BR', {minimumFractionDigits:2})}` +
    `<br>Área com risco alto ou crítico: ${x[2]}%` +
    `<span class="sub">Previsão do INPE gerada em ${R.gerado}; consulta de ${R.ts}. Áreas urbanas e água ficam fora do cálculo.</span>`;
}
function setRfDay(k){ RFDAY = k; if (mode === 'rf') setMode('rf'); }
function rfLegend(){
  const R = D.riscofogo;
  if (!R) return '<h5>Risco de fogo previsto · INPE</h5><div class="note">Ainda não coletado. Aparece na próxima atualização automática.</div>';
  const cnt = [0,0,0,0,0]; let sv = 0;
  Object.keys(R.m).forEach(n => { const x = R.m[n][RFDAY]; if (!x) sv++; else cnt[rfK(x[0])]++; });
  return `<h5>Risco de fogo previsto · INPE · ${R.dias[RFDAY]}</h5><div class="cday">${R.dias.map((d, k) => `<button type="button" onclick="setRfDay(${k})" class="${k === RFDAY ? 'on' : ''}">${k === 0 ? 'Hoje' : d}</button>`).join('')}</div>` +
    [4,3,2,1,0].map(k => `<div class="row"><span class="rq" style="background:${RFC[k].c}"></span>${RFC[k].t} <span style="color:var(--muted)">&nbsp;${RFC[k].f}</span><span style="margin-left:auto;color:var(--muted)" class="num">${cnt[k]}</span></div>`).join('') +
    (sv ? `<div class="row"><span class="rq" style="background:#dcd8d0"></span>Sem valor (área urbana)<span style="margin-left:auto;color:var(--muted)" class="num">${sv}</span></div>` : '') +
    `<div class="note" style="margin-top:4px;white-space:normal;max-width:230px">Classes do INPE. Cor do município: percentil 90 dos pixels de 1 km (10% da área com vegetação está nesse nível ou acima). Previsão gerada pelo INPE em ${R.gerado}; consulta de ${R.ts}.</div>`;
}

// ---------- detalhe do foco: acréscimos (CBA do quartel e campos que o INPE não informou)
function fireExtra(f){
  const [, , , , , , dsc, rf, , qc] = f, u = (D.obm.u || []).find(x => x.c === qc);
  return (u ? `<br>CBA do quartel: <b>${u.cba}</b>` : '') +
    (dsc == null ? '<br>Dias sem chuva: não informado pelo INPE' : '') + (rf == null ? '<br>Risco de fogo INPE: não informado (pixel urbano ou água)' : '');
}

// ---------- focos preliminares (arquivos de 10 minutos)
function fire10Tip(f){
  const [la, lo, t, sat, mu, qc, qn, km, age, ja] = f, u = (D.obm.u || []).find(x => x.c === qc);
  return `<b>Detecção preliminar · ${mu || 'RJ'}</b><br>Hora: <b>${t}</b> (há ${age < 1 ? 'menos de 1 h' : age.toLocaleString('pt-BR', {maximumFractionDigits:1}) + ' h'}) · satélite ${sat}` +
    `<br>Quartel mais próximo: <b>${qn}</b>${u ? ' · ' + u.cba : ''} (${km.toLocaleString('pt-BR', {maximumFractionDigits:1})} km em linha reta)` +
    (ja ? '<br>Já consta na lista oficial de focos do INPE.' : '<br>Ainda não consta na lista oficial de focos do INPE.') +
    `<span class="sub">Arquivo de 10 minutos do INPE: só traz posição, satélite e hora. Não entra no alerta por quartel. Confirme no local.</span>`;
}

// ---------- relevo (OpenTopoMap)
const TOPO_ATTR = 'Kartendaten: © OpenStreetMap-Mitwirkende, SRTM | Kartendarstellung: © OpenTopoMap (CC-BY-SA)';
function fogoInit(){
  map.createPane('topo').style.zIndex = 320;
  map.createPane('fire10').style.zIndex = 461;
  // relevo: só carrega os blocos quando a camada é ligada
  const topo = L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {pane:'topo', subdomains:'abc', maxZoom:17, maxNativeZoom:17, opacity:.9, attribution:TOPO_ATTR});
  const at = L.control({position:'bottomright'});
  at.onAdd = () => { const d = L.DomUtil.create('div', 'topoattr'); d.innerHTML = 'Relevo: ' + TOPO_ATTR.replace('OpenTopoMap', '<a href="https://opentopomap.org" target="_blank" rel="noopener">OpenTopoMap</a>'); return d; };
  topo.on('add', () => at.addTo(map)); topo.on('remove', () => at.remove());
  regLayer('topo', topo);
  // focos preliminares
  const g = L.layerGroup();
  ((D.focos10 || {}).f || []).forEach(f => {
    const ic = L.divIcon({className:'fmk', iconSize:[16, 16], iconAnchor:[8, 14],
      html:`<svg viewBox="0 0 20 20" width="16" height="16"><path d="M10 1c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-4 2-6 1 1 1.5 2 2 3 0-3 1-6 2-8z" fill="none" stroke="#d9480f" stroke-width="2" stroke-dasharray="3 2"/></svg>`});
    L.marker([f[0], f[1]], {icon:ic, pane:'fire10'}).bindTooltip(fire10Tip(f), {className:'tt', direction:'top', offset:[0, -12]}).addTo(g);
  });
  regLayer('fire10', g);
}

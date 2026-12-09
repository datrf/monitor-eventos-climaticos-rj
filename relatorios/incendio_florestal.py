"""Relatórios de incêndio em vegetação a partir do Sisgeo (USO INTERNO), sob demanda.
Gera dois PDFs:
  - ANALÍTICO, para o corpo técnico: por município, reincidência no mesmo local, área atingida quando informada,
    vítimas, lista das ocorrências e cruzamento com os focos de calor do INPE;
  - SINTÉTICO, 1 página, para a autoridade: total, municípios mais afetados, maiores ocorrências, vítimas e
    tendência do risco de fogo do INPE para os próximos 3 dias.
Nenhum dado fica no repositório: as entradas ficam na pasta MEC_IF (fora do git).
  meta.json        {"ini": "dd/mm/aaaa HH:MM", "fim": "dd/mm/aaaa HH:MM", "consulta": "dd/mm/aaaa HHhMM"}
  ocorrencias.txt  nº|dd/mm/aaaa HH:MM|subtipo|unidade|município|lat|lon|vítimas|óbito citado (0/1)|despacho (0/1)|desfecho|área m² (vazio se não informada)|duração min
  historico.txt    nº|dd/mm/aaaa|lat|lon|município|subtipo   (fogo em vegetação dos 90 dias anteriores, para reincidência)
  clima.txt        nº|UR %|sensação °C|temperatura °C|vento km/h|dias sem chuva|chuva 7 d mm   (Open-Meteo na hora e no ponto)
  focos.txt        lat|lon|dd/mm/aaaa HH:MM (hora local)|satélite|município|risco INPE|dias sem chuva INPE|FRP
Sem nome, telefone, documento ou efetivo: esses campos não são lidos nem pedidos.
Uso: MEC_DATA=data.json MEC_IF=pasta python3 incendio_florestal.py NUM "EMISSAO" analitico.pdf sintetico.pdf
"""
import json, os, sys, math, datetime as dt
from collections import Counter, defaultdict
try:
    import notrav
except ImportError:
    pass
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly
from matplotlib.lines import Line2D
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import painel

NUM, EMIT, OUT_A, OUT_S = sys.argv[1:5]
D = json.load(open(os.environ.get('MEC_DATA', 'data.json')))
DIR = os.environ['MEC_IF']
META = json.load(open(os.path.join(DIR, 'meta.json')))
FD = '/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DV', FD + 'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('DVB', FD + 'DejaVuSans-Bold.ttf'))
plt.rcParams['font.family'] = 'DejaVu Sans'

# Raio e janela do cruzamento com os focos do INPE (proposta): compatível até 3 km e 24 h; possível até 5 km e 48 h.
R_COMP, H_COMP, R_POSS, H_POSS = 3.0, 24, 5.0, 48
R_REINC = 0.3   # reincidência: outra ocorrência de fogo em vegetação a até 300 m nos 90 dias anteriores

def fm(x, n=1): return '-' if x is None else f'{x:.{n}f}'.replace('.', ',')
def hav(a, b, c, e):
    return 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) * math.cos(math.radians(c)) * math.sin(math.radians(e - b) / 2) ** 2))
def num(x):
    try: return float(x)
    except Exception: return None
def lines(n):
    p = os.path.join(DIR, n)
    return [l.rstrip('\n').split('|') for l in open(p, encoding='utf-8') if l.strip()] if os.path.exists(p) else []
def tdt(s): return dt.datetime.strptime(s.strip()[:16], '%d/%m/%Y %H:%M')

# ---------- entradas ----------
U = [u for u in D['obm']['u'] if not u.get('esp')]
OC = []
for c in lines('ocorrencias.txt'):
    o = dict(id=c[0], t=tdt(c[1]), sub=c[2], uni=c[3], mun=c[4], la=num(c[5]), lo=num(c[6]), vit=int(num(c[7]) or 0), ob=c[8] == '1',
             desp=c[9] == '1', desf=c[10], area=num(c[11]) if len(c) > 11 else None, dur=num(c[12]) if len(c) > 12 else None)
    OC.append(o)
HI = [dict(id=c[0], d=c[1], la=num(c[2]), lo=num(c[3]), mun=c[4], sub=c[5]) for c in lines('historico.txt')]
CL = {c[0]: dict(ur=num(c[1]), st=num(c[2]), t=num(c[3]), v=num(c[4]), dsc=num(c[5]), p7=num(c[6])) for c in lines('clima.txt')}
FO = [dict(la=num(c[0]), lo=num(c[1]), t=tdt(c[2]), sat=c[3], mun=c[4].title(), rf=num(c[5]), dsc=num(c[6]), frp=num(c[7])) for c in lines('focos.txt')]
for f in FO:
    if f['rf'] is not None and f['rf'] < 0: f['rf'] = None
    if f['dsc'] is not None and f['dsc'] < 0: f['dsc'] = None
RF = D.get('riscofogo') or {}

# ---------- cruzamentos ----------
def rf_dia(o):
    k = o['t'].strftime('%Y-%m-%d'); h = (RF.get('hist') or {}).get(k)
    if h and h.get(o['mun']) is not None: return h[o['mun']] / 100
    return None
for o in OC:
    o['cl'] = CL.get(o['id'], {})
    if o['la'] is not None:
        q = min(U, key=lambda u: hav(o['la'], o['lo'], u['la'], u['lo'])); o['q'] = q; o['qkm'] = hav(o['la'], o['lo'], q['la'], q['lo'])
        best = None
        for f in FO:
            km = hav(o['la'], o['lo'], f['la'], f['lo']); hh = abs((f['t'] - o['t']).total_seconds()) / 3600
            if km <= R_POSS and hh <= H_POSS and (best is None or km < best[0]): best = (km, hh, f)
        o['foco'] = best
        o['fclass'] = None if not best else ('compatível' if best[0] <= R_COMP and best[1] <= H_COMP else 'possível')
        o['reinc'] = [h for h in HI if h['id'] != o['id'] and h['la'] is not None and hav(o['la'], o['lo'], h['la'], h['lo']) <= R_REINC]
    else:
        o['q'] = None; o['qkm'] = None; o['foco'] = None; o['fclass'] = None; o['reinc'] = []
    o['rf'] = rf_dia(o)
for f in FO:
    near = [(hav(f['la'], f['lo'], o['la'], o['lo']), o) for o in OC if o['la'] is not None and abs((f['t'] - o['t']).total_seconds()) / 3600 <= H_POSS]
    near = [x for x in near if x[0] <= R_POSS]; f['oc'] = min(near, key=lambda x: x[0]) if near else None
    q = min(U, key=lambda u: hav(f['la'], f['lo'], u['la'], u['lo'])); f['q'] = q; f['qkm'] = hav(f['la'], f['lo'], q['la'], q['lo'])

N = len(OC); ND = sum(o['desp'] for o in OC); NV = sum(o['vit'] for o in OC); NOB = sum(o['ob'] for o in OC)
MUN = Counter(o['mun'] for o in OC); NAREA = [o for o in OC if o['area']]
NCOMP = sum(1 for o in OC if o['fclass'] == 'compatível'); NPOSS = sum(1 for o in OC if o['fclass'] == 'possível')
REINC = [o for o in OC if o['reinc']]
def peso(o): return (o['area'] or 0) / 1e4 * 10 + o['vit'] * 20 + (o['dur'] or 0) / 30
MAIORES = sorted(OC, key=peso, reverse=True)[:5]

# ---------- tendência do risco (INPE, por município) ----------
CLS = [(0.15, 'mínimo', '#a5d8ff'), (0.40, 'baixo', '#8ce99a'), (0.70, 'médio', '#ffd43b'), (0.95, 'alto', '#fd7e14'), (9, 'crítico', '#e03131')]
def rcls(v): return None if v is None else next(n for lim, n, c in CLS if v < lim)
def rcor(v): return '#dcd8d0' if v is None else next(c for lim, n, c in CLS if v < lim)
def tend():
    if not RF.get('m'): return None
    dias = RF['dias']; out = []
    for k in range(len(dias)):
        cnt = Counter(rcls(v[k][0] / 100) for v in RF['m'].values() if v and v[k])
        crit = sorted([n for n, v in RF['m'].items() if v and v[k] and v[k][0] >= 95])
        alto = sorted([n for n, v in RF['m'].items() if v and v[k] and 70 <= v[k][0] < 95])
        out.append(dict(dia=dias[k], cnt=cnt, crit=crit, alto=alto))
    return out
TD = tend()

# ---------- estilos ----------
W = A4[0] - 24 * mm
ST = dict(B=ParagraphStyle('b', fontName='DV', fontSize=8.4, leading=10.8, alignment=TA_JUSTIFY),
          S=ParagraphStyle('s', fontName='DV', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#495057'), alignment=TA_JUSTIFY),
          K=ParagraphStyle('k', fontName='DV', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#495057'), alignment=TA_CENTER),
          J=ParagraphStyle('j', fontName='DV', fontSize=7.4, leading=8.9, alignment=TA_JUSTIFY),
          H=ParagraphStyle('h', fontName='DVB', fontSize=10.3, leading=12.8, spaceBefore=5, spaceAfter=3, textColor=colors.HexColor('#1b2430')),
          T=ParagraphStyle('t', fontName='DVB', fontSize=6.8, leading=8.2, textColor=colors.white, alignment=TA_CENTER),
          C=ParagraphStyle('c', fontName='DV', fontSize=6.8, leading=8.2, alignment=TA_CENTER),
          CB=ParagraphStyle('cb', fontName='DVB', fontSize=6.8, leading=8.2, alignment=TA_CENTER))
P = Paragraph
PER = f"{META['ini']} a {META['fim']}"
def hdr_factory(titulo, total):
    def hdr(c, d):
        w, h = A4
        c.setFillColor(colors.HexColor('#1b2430')); c.rect(0, h - 20 * mm, w, 20 * mm, fill=1, stroke=0)
        c.setFillColor(colors.HexColor('#d9480f')); c.rect(0, h - 21.2 * mm, w, 1.2 * mm, fill=1, stroke=0)
        c.setFillColor(colors.white); c.setFont('DVB', 11.5); c.drawString(12 * mm, h - 9 * mm, f'CBMERJ · INCÊNDIO EM VEGETAÇÃO · {titulo}')
        c.setFont('DV', 7.8); c.drawString(12 * mm, h - 14.5 * mm, f'Nº {NUM} · emitido em {EMIT} · período {PER} · consulta ao Sisgeo de {META["consulta"]}')
        c.setFont('DVB', 8); c.drawRightString(w - 12 * mm, h - 9 * mm, 'EMG · USO INTERNO')
        c.setFont('DV', 6.5); c.setFillColor(colors.HexColor('#868e96'))
        c.drawString(12 * mm, 8 * mm, 'USO INTERNO. Dados do Sisgeo sem identificação de solicitante ou de militares. Focos e risco do INPE são estimativas por satélite e modelo.')
        c.drawRightString(w - 12 * mm, 8 * mm, f'Página {d.page} de {total[0]}')
        painel.rodape(c, 12 * mm, 4.5 * mm, w)
    return hdr
def kpi(v, l, cor): return [P(f'<font size=15 color="{cor}"><b>{v}</b></font>', ST['C']), P(l, ST['K'])]
def kpis(items):
    t = Table([[x[0] for x in items], [x[1] for x in items]], colWidths=[W / len(items)] * len(items))
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')), ('LINEAFTER', (0, 0), (-2, -1), 1.5, colors.white),
                           ('LINEABOVE', (0, 0), (-1, 0), 3, colors.HexColor('#d9480f')), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('BOTTOMPADDING', (0, -1), (-1, -1), 4)]))
    return t
def tab(rows, cw, st=(), fs=6.8):
    t = Table(rows, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b2430')), ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dee2e6')),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('FONTNAME', (0, 1), (-1, -1), 'DV'), ('FONTSIZE', (0, 1), (-1, -1), fs),
                           ('TOPPADDING', (0, 0), (-1, -1), 1.2), ('BOTTOMPADDING', (0, 0), (-1, -1), 1.2), ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 2)] + list(st)))
    t.hAlign = 'CENTER'; return t
def hd(cols): return [P(h, ST['T']) for h in cols]
def area_txt(a): return '-' if not a else (f"{fm(a / 1e4, 1)} ha" if a >= 10000 else f"{fm(a, 0)} m²")
def qtxt(o): return '-' if not o['q'] else f"{o['q']['d']} ({o['q']['cba']}, {fm(o['qkm'])} km)"

# ---------- mapa ----------
def mapa(path, larg=8.2, alt=3.6):
    fig, ax = plt.subplots(figsize=(larg, alt))
    for f in D['mun']['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        x = (RF.get('m') or {}).get(f['properties']['n']); v = x[0][0] / 100 if x and x[0] else None
        for pl in polys: ax.add_patch(MPoly(pl[0], closed=True, fc=rcor(v) if RF.get('m') else '#f1f3f5', ec='#ffffff', lw=.4, alpha=.55))
    for f in FO: ax.plot(f['lo'], f['la'], '^', ms=5, mfc='#d9480f', mec='white', mew=.5, zorder=5)
    for o in OC:
        if o['la'] is None: continue
        ax.plot(o['lo'], o['la'], 'o', ms=4.5 if not o['reinc'] else 6.5, mfc='#1b2430', mec='#ffd43b' if o['reinc'] else 'white', mew=1.2 if o['reinc'] else .5, zorder=6)
    ax.set_xlim(-44.9, -40.9); ax.set_ylim(-23.4, -20.75); ax.set_aspect(1 / math.cos(math.radians(22))); ax.axis('off')
    h = [Line2D([], [], marker='o', ls='', mfc='#1b2430', mec='white', ms=6, label=f'ocorrência Sisgeo ({N})'),
         Line2D([], [], marker='o', ls='', mfc='#1b2430', mec='#ffd43b', mew=1.2, ms=7, label='com reincidência no local'),
         Line2D([], [], marker='^', ls='', mfc='#d9480f', mec='white', ms=7, label=f'foco de calor INPE ({len(FO)})')]
    if RF.get('m'):
        h += [Line2D([], [], marker='s', ls='', mfc=c, mec='none', ms=7, alpha=.7, label=f'risco INPE hoje: {n}') for lim, n, c in CLS]
    ax.legend(handles=h, loc='lower right', fontsize=6, framealpha=.95, ncol=2)
    plt.tight_layout(pad=.2); plt.savefig(path, dpi=200); plt.close()

def situacao():
    if not N: return f'<b>Situação:</b> nenhuma ocorrência de fogo em vegetação registrada no Sisgeo de {PER}.'
    top = ', '.join(f'{m} ({n})' for m, n in MUN.most_common(4))
    s = (f'<b>Situação:</b> {N} ocorrência{"s" if N > 1 else ""} de fogo em vegetação de {PER}, {ND} com viatura despachada, em {len(MUN)} município{"s" if len(MUN) > 1 else ""}. '
         f'Mais afetados: {top}. ')
    s += (f'{NV} vítima{"s" if NV != 1 else ""} registrada{"s" if NV != 1 else ""}' + (f' e {NOB} ocorrência{"s" if NOB > 1 else ""} com óbito citado na cena, a confirmar' if NOB else '') + '. ')
    s += f'{NCOMP} ocorrência{"s" if NCOMP != 1 else ""} com foco de calor do INPE compatível (até {fm(R_COMP, 0)} km e {H_COMP} h) e {NPOSS} com foco possível. '
    if REINC: s += f'{len(REINC)} ocorre{"m" if len(REINC) > 1 else ""} em local com fogo nos 90 dias anteriores (até 300 m).'
    return s

def tendencia_par():
    if not TD: return P('Risco de fogo do INPE indisponível nesta consulta.', ST['J'])
    t = [f"{x['dia']}: {x['cnt'].get('crítico', 0)} municípios em crítico e {x['cnt'].get('alto', 0)} em alto" for x in TD]
    c0 = TD[0]['crit'] + TD[0]['alto']
    return P(f"<b>Tendência do risco de fogo (INPE, por município):</b> {'; '.join(t)}. "
             + (f"Hoje em alto ou crítico: {', '.join(c0[:12])}{f' e mais {len(c0) - 12}' if len(c0) > 12 else ''}. " if c0 else '')
             + f"Previsão gerada pelo INPE em {RF.get('gerado', '-')}; consulta do painel de {RF.get('ts', '-')}.", ST['J'])

def tab_tendencia():
    if not TD: return None
    rows = [hd(['Dia'] + [n.capitalize() for lim, n, c in reversed(CLS)] + ['Sem valor'])]; st = []
    for j, x in enumerate(TD, 1):
        sv = sum(1 for v in RF['m'].values() if not v or not v[j - 1])
        rows.append([x['dia']] + [str(x['cnt'].get(n, 0)) for lim, n, c in reversed(CLS)] + [str(sv)])
    for k, (lim, n, c) in enumerate(reversed(CLS), 1): st.append(('BACKGROUND', (k, 0), (k, 0), colors.HexColor(c)))
    st.append(('TEXTCOLOR', (1, 0), (-1, 0), colors.HexColor('#1b2430')))
    return tab(rows, [22 * mm] + [24 * mm] * 5 + [22 * mm], st)

# ---------- ANALÍTICO ----------
def analitico():
    S = []
    S.append(kpis([kpi(N, 'ocorrências de fogo em vegetação', '#d9480f'), kpi(ND, 'com viatura despachada', '#1b2430'),
                   kpi(f'{NV} · {NOB}', 'vítimas · óbitos citados (a confirmar)', '#c92a2a' if NV or NOB else '#2b8a3e'),
                   kpi(len(MUN), 'municípios', '#1b2430'), kpi(f'{len(FO)} · {NCOMP}', 'focos INPE no período · ocorrências com foco compatível', '#d9480f')]))
    S.append(Spacer(1, 3)); S.append(painel.caixa(ST['J'], W)); S.append(Spacer(1, 3)); S.append(P(situacao(), ST['B']))
    S.append(P('1. Onde ocorreu', ST['H'])); mapa('/tmp/if_mapa.png'); S.append(Image('/tmp/if_mapa.png', width=W * .86, height=W * .86 * 3.6 / 8.2))
    S.append(P('Fundo: risco de fogo previsto do INPE para hoje, por município (percentil 90). Pontos: ocorrências do Sisgeo; triângulos: focos de calor do INPE no período.', ST['S']))

    S.append(P('2. Por município', ST['H']))
    rows = [hd(['Município', 'Ocorrências', 'Com despacho', 'Vítimas', 'Área informada', 'Com foco INPE', 'Reincidência no local', 'Risco INPE hoje', 'Quartéis (CBA)'])]; st = []
    for j, (m, n) in enumerate(MUN.most_common(), 1):
        os_ = [o for o in OC if o['mun'] == m]; ar = sum(o['area'] or 0 for o in os_)
        x = (RF.get('m') or {}).get(m); v = x[0][0] / 100 if x and x[0] else None
        qs = Counter(f"{o['q']['s']} ({o['q']['cba']})" for o in os_ if o['q'])
        rows.append([P(m, ST['C']), n, sum(o['desp'] for o in os_), sum(o['vit'] for o in os_), area_txt(ar) if ar else '-',
                     sum(1 for o in os_ if o['fclass']), sum(1 for o in os_ if o['reinc']), P(f"{fm(v, 2)}<br/>{rcls(v) or 'sem valor'}", ST['C']),
                     P('; '.join(f'{k}' for k, _ in qs.most_common(3)), ST['C'])])
        st.append(('BACKGROUND', (7, j), (7, j), colors.HexColor(rcor(v))))
    S.append(tab(rows, [28 * mm, 18 * mm, 16 * mm, 13 * mm, 18 * mm, 16 * mm, 19 * mm, 18 * mm, W - 146 * mm], st))

    S.append(P('3. Reincidência no mesmo local', ST['H']))
    if REINC:
        rows = [hd(['Nº', 'Data e hora', 'Município', 'Subtipo', 'Ocorrências anteriores a até 300 m (90 dias)', 'Datas anteriores'])]
        for o in sorted(REINC, key=lambda o: -len(o['reinc'])):
            ds = sorted({h['d'] for h in o['reinc']})
            rows.append([o['id'], o['t'].strftime('%d/%m %Hh%M'), P(o['mun'], ST['C']), P(o['sub'], ST['C']), len(o['reinc']), P(', '.join(d[:5] for d in ds[-8:]), ST['C'])])
        S.append(tab(rows, [16 * mm, 20 * mm, 30 * mm, 30 * mm, 34 * mm, W - 130 * mm]))
        S.append(P('Local reincidente pede ação de prevenção (aceiro, limpeza de terreno, fiscalização municipal) além do combate.', ST['S']))
    else:
        S.append(P(f'Nenhuma ocorrência do período em local com fogo em vegetação nos 90 dias anteriores, num raio de 300 m ({len(HI)} ocorrências no histórico consultado).', ST['J']))

    S.append(P('4. Ocorrências do período', ST['H']))
    rows = [hd(['Nº', 'Data e hora', 'Município', 'Subtipo', 'Quartel mais próximo (CBA, distância)', 'Área', 'Vítimas', 'UR · sensação', 'Dias sem chuva', 'Risco INPE do dia', 'Foco INPE'])]; st = []
    for j, o in enumerate(sorted(OC, key=lambda o: o['t']), 1):
        c = o['cl']; f = o['foco']
        ftx = '-' if not f else f"{o['fclass']}<br/>{fm(f[0])} km · {fm(f[1], 0)} h"
        rows.append([o['id'], o['t'].strftime('%d/%m %Hh%M'), P(o['mun'], ST['C']), P(o['sub'], ST['C']), P(qtxt(o), ST['C']), area_txt(o['area']),
                     f"{o['vit']}{' · óbito citado' if o['ob'] else ''}", f"{fm(c.get('ur'), 0)}% · {fm(c.get('st'), 0)} °C" if c else '-',
                     fm(c.get('dsc'), 0) if c else '-', P(f"{fm(o['rf'], 2)}<br/>{rcls(o['rf']) or ''}", ST['C']), P(ftx, ST['C'])])
        if o['rf'] is not None: st.append(('BACKGROUND', (9, j), (9, j), colors.HexColor(rcor(o['rf']))))
        if o['fclass'] == 'compatível': st.append(('BACKGROUND', (10, j), (10, j), colors.HexColor('#ffd8a8')))
    S.append(tab(rows, [13 * mm, 15 * mm, 20 * mm, 19 * mm, 31 * mm, 13 * mm, 13 * mm, 17 * mm, 12 * mm, 14 * mm, W - 167 * mm], st, fs=6.3))
    S.append(P('UR e sensação: umidade relativa e temperatura aparente do modelo Open-Meteo na hora e no ponto da ocorrência. Dias sem chuva: dias seguidos com menos de 1 mm até a data, no modelo. '
               'Risco INPE do dia: classe do município no dia (percentil 90), guardada pelo painel a cada nova previsão do INPE; vazio quando o dia é anterior ao início do registro.', ST['S']))

    S.append(P('5. Cruzamento com os focos de calor do INPE', ST['H']))
    if FO:
        rows = [hd(['Data e hora', 'Satélite', 'Município', 'Quartel mais próximo', 'Risco INPE', 'Dias sem chuva', 'FRP (MW)', 'Ocorrência Sisgeo a até 5 km e 48 h'])]
        for f in sorted(FO, key=lambda f: f['t']):
            oc = f['oc']
            rows.append([f['t'].strftime('%d/%m %Hh%M'), P(f['sat'], ST['C']), P(f['mun'], ST['C']), P(f"{f['q']['d']} ({f['q']['cba']}, {fm(f['qkm'])} km)", ST['C']),
                         fm(f['rf'], 2) if f['rf'] is not None else 'área urbana', fm(f['dsc'], 0), fm(f['frp']),
                         P('não' if not oc else f"nº {oc[1]['id']} ({fm(oc[0])} km)", ST['C'])])
        S.append(tab(rows, [18 * mm, 20 * mm, 26 * mm, 46 * mm, 16 * mm, 14 * mm, 14 * mm, W - 154 * mm]))
        sem = [f for f in FO if not f['oc']]
        S.append(P(f"{len(FO) - len(sem)} dos {len(FO)} focos têm ocorrência do Sisgeo próxima. Os {len(sem)} restantes podem ser queimada controlada, fogo não comunicado ao 193, "
                   "ou detecção em área urbana ou industrial (risco INPE \"área urbana\"), que é a principal fonte de falso positivo.", ST['S']))
    else:
        S.append(P('Nenhum foco de calor do INPE no estado no período.', ST['J']))

    S.append(P('6. Tendência do risco para os próximos 3 dias', ST['H']))
    tt = tab_tendencia()
    if tt: S.append(tt)
    S.append(Spacer(1, 2)); S.append(tendencia_par())

    S.append(P('7. Método e limitações', ST['H']))
    S.append(P(f"<b>Fonte:</b> Sisgeo, Consulta de Ocorrências, tipo Fogo em Vegetação, todos os desfechos, de {PER} (consulta de {META['consulta']}). "
               "Sem nome, telefone, documento ou efetivo: esses campos não são extraídos. Área atingida só quando a guarnição a registrou na cena ou no relatório. "
               "Óbito entra como \"citado na cena, a confirmar\" até a validação da equipe. "
               f"<b>Focos do INPE:</b> todos os satélites, arquivos diários do BDQueimadas. Cruzamento proposto: compatível até {fm(R_COMP, 0)} km e {H_COMP} h; possível até {fm(R_POSS, 0)} km e {H_POSS} h "
               "(o pixel do satélite tem de 375 m a 2 km, a passagem dos satélites polares é espaçada e o endereço do Sisgeo pode ter erro de geocodificação). "
               "<b>Quartel mais próximo:</b> distância em linha reta, sem as unidades especializadas (CBA VIII e X), que atuam só por ordem do Secretário. "
               f"<b>Reincidência:</b> outra ocorrência de fogo em vegetação a até {int(R_REINC * 1000)} m nos 90 dias anteriores.", ST['S']))
    return S

# ---------- SINTÉTICO (1 página) ----------
def sintetico():
    S = []
    S.append(kpis([kpi(N, 'incêndios em vegetação', '#d9480f'), kpi(ND, 'com viatura despachada', '#1b2430'),
                   kpi(f'{NV} · {NOB}', 'vítimas · óbitos citados', '#c92a2a' if NV or NOB else '#2b8a3e'), kpi(len(MUN), 'municípios', '#1b2430')]))
    S.append(Spacer(1, 3)); S.append(painel.caixa(ST['J'], W)); S.append(Spacer(1, 3)); S.append(P(situacao(), ST['B']))
    S.append(P('Municípios mais afetados', ST['H']))
    rows = [hd(['Município', 'Ocorrências', 'Vítimas', 'Área informada', 'Risco INPE hoje'])]; st = []
    for j, (m, n) in enumerate(MUN.most_common(5), 1):
        os_ = [o for o in OC if o['mun'] == m]; ar = sum(o['area'] or 0 for o in os_)
        x = (RF.get('m') or {}).get(m); v = x[0][0] / 100 if x and x[0] else None
        rows.append([m, n, sum(o['vit'] for o in os_), area_txt(ar) if ar else '-', f"{rcls(v) or 'sem valor'}"]); st.append(('BACKGROUND', (4, j), (4, j), colors.HexColor(rcor(v))))
    S.append(tab(rows, [55 * mm, 25 * mm, 22 * mm, 30 * mm, 30 * mm], st, fs=7.2) if N else P('Sem ocorrências no período.', ST['J']))
    S.append(P('Maiores ocorrências', ST['H']))
    if N:
        rows = [hd(['Nº', 'Data e hora', 'Município', 'Área', 'Vítimas', 'Duração', 'Quartel mais próximo (CBA)'])]
        for o in MAIORES:
            rows.append([o['id'], o['t'].strftime('%d/%m %Hh%M'), P(o['mun'], ST['C']), area_txt(o['area']), o['vit'], f"{fm(o['dur'] / 60, 1)} h" if o['dur'] else '-',
                         P('-' if not o['q'] else f"{o['q']['d']} ({o['q']['cba']})", ST['C'])])
        S.append(tab(rows, [16 * mm, 22 * mm, 32 * mm, 20 * mm, 15 * mm, 18 * mm, W - 123 * mm], fs=7))
        S.append(P('Ordem: área atingida informada, vítimas e duração do atendimento.', ST['S']))
    S.append(P('Risco de fogo nos próximos 3 dias', ST['H']))
    tt = tab_tendencia()
    if tt: S.append(tt)
    S.append(Spacer(1, 2)); S.append(tendencia_par())
    S.append(Spacer(1, 4))
    S.append(P(f"Fonte: Sisgeo (consulta de {META['consulta']}), INPE (focos de calor e Risco de Fogo previsto) e Open-Meteo. Detalhes por ocorrência no relatório analítico nº {NUM}.", ST['S']))
    return S

def build(path, story_fn, titulo):
    tot = [1]
    for _ in range(2):
        doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=25 * mm, bottomMargin=14 * mm,
                                title=f'CBMERJ · Incêndio em vegetação · {titulo} nº {NUM}', author='CBMERJ · EMG')
        h = hdr_factory(titulo, tot); doc.build(story_fn(), onFirstPage=h, onLaterPages=h); tot[0] = doc.page
    return doc.page
pa = build(OUT_A, analitico, 'RELATÓRIO ANALÍTICO'); ps = build(OUT_S, sintetico, 'RELATÓRIO SINTÉTICO')
print('ok', 'analítico', pa, 'pág.', 'sintético', ps, 'pág.', 'ocorrências', N, 'focos', len(FO))

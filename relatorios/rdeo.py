"""Relatório de Decisão Estratégica Operacional (RDEO) · CBMERJ
Duas páginas, só dados públicos do monitor: onde e quanto vai chover (72 h + tendência até o 5º dia),
nível e tendência dos rios, e quartéis que precisam de alerta (monitor + previsão + rio + aviso INMET).
Uso: MEC_DATA=data.json [MEC_PREV=snapshot_anterior.json] python3 rdeo.py NUM EMISSAO SAIDA.pdf
"""
import json, os, sys, math
try:
    import notrav  # troca travessão por hífen
except ImportError:
    pass
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Patch
from matplotlib.lines import Line2D
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
import painel
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer, PageBreak, KeepTogether)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

NUM, EMIT, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(os.environ.get('MEC_DATA', 'data.json')))
PREV = json.load(open(os.environ['MEC_PREV'])) if os.environ.get('MEC_PREV') else None
FD = '/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DV', FD + 'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('DVB', FD + 'DejaVuSans-Bold.ttf'))
plt.rcParams['font.family'] = 'DejaVu Sans'

# ---------- paleta única (tela e papel) ----------
COR = {'VERMELHO': '#c92a2a', 'LARANJA': '#e8590c', 'AMARELO': '#f0b400', 'VERDE': '#2b8a3e', 'CINZA': '#868e96'}
CHUVA = [(0, '#f1f3f5', '< 10'), (10, '#d0ebff', '10-25'), (25, '#ffd43b', '25-40'), (40, '#ff922b', '40-60'), (60, '#e03131', '60-100'), (100, '#862e9c', '100+')]
CHUVA_D = [(0, '#ffffff'), (5, '#deebf7'), (10, '#c6dbef'), (20, '#9ecae1'), (30, '#6baed6'), (50, '#4292c6')]  # 6 h e por dia
def dcor(x):
    return ccor(x * 2.2)  # 6 h e por dia: mesma paleta do mapa, ajustada ao período
def fm(x, n=2): return f'{x:.{n}f}'.replace('.', ',')
def ccor(x):
    c = CHUVA[0][1]
    for lim, h, _ in CHUVA:
        if x >= lim: c = h
    return c

# ---------- previsão ----------
F = D['forecast']; DAYS = F['days']
PTS = [p for p in F['pts'] if p.get('lat') is not None]
def idw(la, lo, k=4):
    ds = sorted(((math.hypot(la - p['lat'], (lo - p['lon']) * math.cos(math.radians(la))), p) for p in PTS), key=lambda x: x[0])[:k]
    if ds[0][0] < 1e-6: return ds[0][1]['v']
    w = [1 / d ** 2 for d, _ in ds]
    return [sum(wi * p['v'][i] for wi, (_, p) in zip(w, ds)) / sum(w) for i in range(5)]
def t72(v): return v[0] + v[1] + v[2]

# ---------- avisos INMET ----------
LAR = {}  # município -> set de dias ('hoje','amanhã')
for a in D.get('inmet_lar_dias') or []:
    dia = 'hoje' if a['ini'][:5] == D['gerado_txt'][:5] else 'amanhã'
    for m in a['ms']: LAR.setdefault(m, set()).add(dia)
if not D.get('inmet_lar_dias'):
    for m in D.get('inmet_laranja') or []: LAR.setdefault(m, set()).add('hoje')
VERM = set(D.get('inmet_vermelho') or [])

# ---------- sirenes tocando (sistema estadual e Defesa Civil de Niterói) ----------
SIRT = {}  # município -> nomes das sirenes acionadas
for x in (D.get('sirenes') or {}).get('s') or []:
    if x[5] == 'tocando': SIRT.setdefault(x[4], []).append(x[2])

# ---------- solo (72 h medida, CEMADEN, leituras até 2 h) ----------
SOLO = {}
OBS6 = {}  # chuva medida nas últimas 6 h
for s in D['plu']['st']:
    if s[3] == 'RJ' and s[16] <= 120 and s[13] is not None:
        SOLO[s[2]] = max(SOLO.get(s[2], 0), s[13])
        if s[9] is not None: OBS6[s[2]] = max(OBS6.get(s[2], 0), s[9])

# ---------- rios ----------
def rstat(s):
    c = s.get('cotas') or []
    return sum(s['now'] >= x for x in c) if c and s.get('now') is not None else 0
NOMEC = ['normal', 'atenção', 'alerta', 'inundação']
RIOS = [s for s in D['stations'] if s.get('now') is not None and s.get('cotas')]
RIOJUS = {}
RIOMUN = {}  # município -> (status, estação, subindo)
for s in RIOS:
    st = rstat(s)
    if not st: continue
    own = s['mun'].split(' (')[0]
    for m in {own} | set((s.get('down') or [])[:1]):
        if st > RIOMUN.get(m, (0,))[0]: RIOMUN[m] = (st, s['name'], (s['d6'] or 0) > 0)
    if st >= 2:  # municípios a jusante: atenção pela cheia que vem de cima
        for m in (s.get('down') or [])[1:]:
            if m not in RIOMUN: RIOJUS[m] = s['name']

# ---------- quartéis: nível combinado ----------
def quartel(u):
    mus = set(u.get('mu') or []) | {u['m']}
    v = idw(u['la'], u['lo']); c72 = t72(v); c24 = u.get('p24') or (v[0] + v[1])
    solo = u.get('a72') or 0
    o6 = max([OBS6.get(m, 0) for m in mus] or [0])
    c72p = c72; c72 = c72 + o6  # chuva que já caiu nas últimas 6 h entra na conta
    txt72 = (f'{o6:.0f} mm medidos em 6 h + {c72p:.0f} previstos' if o6 >= 10 else f'{c72:.0f} mm em 72 h')
    av = set().union(*[LAR.get(m, set()) for m in mus]) if mus else set()
    verm = bool(mus & VERM)
    rio = max([RIOMUN.get(m, (0, '', False)) for m in mus], key=lambda x: x[0])
    mot, lv = [], 0
    def up(n, txt):
        nonlocal lv
        lv = max(lv, n); mot.append(txt)
    if (u.get('nv') or 0) >= 2: up(3, 'monitor nível 2')
    elif (u.get('nv') or 0) == 1: up(2, 'monitor nível 1')
    if rio[0] >= 3: up(3, f'rio em inundação ({rio[1]})')
    elif rio[0] == 2: up(3 if rio[2] else 2, f"rio acima do alerta ({rio[1]}{', subindo' if rio[2] else ''})")
    elif rio[0] == 1: up(1, f'rio na atenção ({rio[1]})')
    jus = [RIOJUS[m] for m in mus if m in RIOJUS and m not in RIOMUN]
    if jus and rio[0] < 1: up(1, f'cheia a montante ({jus[0]})')
    sir = sorted({n for m in mus for n in SIRT.get(m, [])})
    if sir: up(3, f"sirene acionada ({', '.join(sir[:3])}{' e outras' if len(sir) > 3 else ''})")
    if verm: up(3, 'aviso vermelho')
    if av and c24 >= 50: up(3, f'{c24:.0f} mm em 24 h com aviso laranja')
    elif av and c72 >= 60 and solo >= 70: up(3, f'{txt72} sobre solo encharcado ({solo:.0f} mm)')
    elif o6 >= 30 and solo >= 70: up(3, f'{o6:.0f} mm em 6 h sobre solo encharcado ({solo:.0f} mm)')
    elif av and c72 >= 40: up(2, f'{txt72}, com aviso laranja')
    elif c72 >= 30 and solo >= 70: up(2, f'{txt72} sobre solo encharcado ({solo:.0f} mm)')
    elif av and c72 >= 20: up(1, f"{txt72}; aviso laranja {' e '.join(sorted(av, reverse=True))}")
    elif c72 >= 30: up(1, txt72)
    if u.get('vn'): up(2, f"vento (rajada {u.get('vg') or ''} km/h)")
    if u.get('w') and lv < 1: up(1, 'observação do monitor')
    # Índice de risco (pontos), para ordenar do maior para o menor:
    # chuva efetiva (medida em 6 h + prevista em 24 h) x fator de solo (1 + solo 72 h/100, até 2)
    # + bônus: rio (inundação 40, alerta subindo 35, alerta 25, atenção 10), monitor (nível 2: 30, nível 1: 15),
    #   aviso (vermelho 25, laranja 10), vento 10, sirene acionada 40.
    pts = (o6 + c24) * min(2.0, 1 + solo / 100)
    pts += {3: 40, 2: 35 if rio[2] else 25, 1: 10}.get(rio[0], 0)
    pts += {2: 30, 1: 15}.get(u.get('nv') or 0, 0) + (25 if verm else 10 if av else 0) + (10 if u.get('vn') else 0) + (40 if sir else 0)
    return dict(u=u, lv=lv, mot=mot, c24=c24, c72=c72p, o6=o6, solo=solo, av=av, pts=pts)
Q = [quartel(u) for u in D['obm']['u'] if not u.get('esp')]
NIV = {3: 'VERMELHO', 2: 'LARANJA', 1: 'AMARELO', 0: 'VERDE'}
cnt = {k: sum(1 for q in Q if q['lv'] == k) for k in range(4)}

# ---------- figura 1: mapa ----------
def mapa(path):
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    for f in D['mun']['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        xs, ys = [], []
        for pl in polys:
            xs += [c[0] for c in pl[0]]; ys += [c[1] for c in pl[0]]
        v = idw(sum(ys) / len(ys), sum(xs) / len(xs))
        for pl in polys:
            ax.add_patch(MPoly(pl[0], closed=True, fc=ccor(t72(v)), ec='white', lw=.35))
            if f['properties']['n'] in LAR:
                ax.add_patch(MPoly(pl[0], closed=True, fc='none', ec='#e8590c', lw=.0, hatch='////', alpha=.35))
    # rios
    for s in RIOS:
        st = rstat(s); c = ['#2b8a3e', '#f0b400', '#e8590c', '#c92a2a'][st]
        ax.plot(s['lon'], s['lat'], marker='^', ms=8 if st else 5, mfc=c, mec='black', mew=.6, zorder=5)
        if st >= 2: ax.annotate(f"{s['name']} {fm(s['now']/100)} m", (s['lon'], s['lat']), xytext=(5, 4), textcoords='offset points', fontsize=6.5, weight='bold', zorder=6)
    # quartéis
    for q in sorted(Q, key=lambda q: q['lv']):
        if q['lv'] < 2: continue
        ax.plot(q['u']['lo'], q['u']['la'], 'o', ms=6.5, mfc=COR[NIV[q['lv']]], mec='white', mew=.9, zorder=7)
    # rótulos das maiores chuvas
    top = sorted(PTS, key=lambda p: -t72(p['v']))
    lab = [p for p in top if '(MG)' not in p['n']][:6]
    for p in lab:
        ax.annotate(f"{p['n'].replace('Rio de Janeiro ', 'Rio ')}\n{t72(p['v']):.0f} mm", (p['lon'], p['lat']), xytext=(-4, -14), textcoords='offset points', fontsize=6.3, ha='center', zorder=6,
                    bbox=dict(boxstyle='round,pad=.15', fc='white', ec='none', alpha=.75))
    ax.set_xlim(-44.95, -40.9); ax.set_ylim(-23.4, -20.75); ax.set_aspect(1 / math.cos(math.radians(22)))
    ax.axis('off')
    h = [Patch(fc=c, ec='#adb5bd', label=f'{l} mm') for _, c, l in CHUVA]
    h += [Patch(fc='none', ec='#e8590c', hatch='////', label='aviso laranja INMET'),
          Line2D([], [], marker='^', ls='', mfc='#c92a2a', mec='k', label='rio (cor = cota)'),
          Line2D([], [], marker='o', ls='', mfc='#c92a2a', mec='w', ms=7, label='quartel vermelho'),
          Line2D([], [], marker='o', ls='', mfc='#e8590c', mec='w', ms=7, label='quartel laranja')]
    ax.legend(handles=h, loc='lower right', fontsize=6.3, ncol=2, framealpha=.95, title='Chuva prevista em 72 h', title_fontsize=7)
    plt.tight_layout(pad=.2); plt.savefig(path, dpi=200); plt.close()

# ---------- PDF ----------
W = A4[0] - 24 * mm
ST = dict(B=ParagraphStyle('b', fontName='DV', fontSize=8.6, leading=11, alignment=TA_JUSTIFY),
          S=ParagraphStyle('s', fontName='DV', fontSize=6.9, leading=8.6, textColor=colors.HexColor('#495057'), alignment=TA_JUSTIFY),
          K=ParagraphStyle('k', fontName='DV', fontSize=6.9, leading=8.6, textColor=colors.HexColor('#495057'), alignment=TA_CENTER),
          J=ParagraphStyle('j', fontName='DV', fontSize=7.4, leading=8.9, alignment=TA_JUSTIFY),
          H=ParagraphStyle('h', fontName='DVB', fontSize=10.5, leading=13, spaceBefore=5, spaceAfter=3, textColor=colors.HexColor('#1b2430')),
          T=ParagraphStyle('t', fontName='DVB', fontSize=7.2, leading=8.6, textColor=colors.white, alignment=TA_CENTER),
          C=ParagraphStyle('c', fontName='DV', fontSize=7.4, leading=8.9, alignment=TA_CENTER),
          CB=ParagraphStyle('cb', fontName='DVB', fontSize=7.4, leading=8.9, alignment=TA_CENTER))
P = Paragraph
def hdr(c, d):
    w, h = A4
    c.setFillColor(colors.HexColor('#1b2430')); c.rect(0, h - 20 * mm, w, 20 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor('#c92a2a')); c.rect(0, h - 21.2 * mm, w, 1.2 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont('DVB', 12); c.drawString(12 * mm, h - 9 * mm, 'CBMERJ · RELATÓRIO DE DECISÃO ESTRATÉGICA OPERACIONAL')
    c.setFont('DV', 8); c.drawString(12 * mm, h - 14.5 * mm, f'Nº {NUM} · emitido em {EMIT} · dados até {D["gerado_txt"].replace(" às ", ", ")} · chuva, rios e quartéis')
    c.setFont('DVB', 8); c.drawRightString(w - 12 * mm, h - 9 * mm, 'EMG · BM/4')
    c.setFont('DV', 6.5); c.setFillColor(colors.HexColor('#868e96'))
    c.drawString(12 * mm, 8 * mm, 'Apoio à decisão. Previsão de modelo numérico (não oficial). Não substitui os avisos do INMET, do CEMADEN e da Defesa Civil.')
    c.drawRightString(w - 12 * mm, 8 * mm, f'Página {d.page} de 2')
    painel.rodape(c, 12 * mm, 4.5 * mm, w)

def kpi(v, l, cor):
    return [P(f'<font size=15 color="{cor}"><b>{v}</b></font>', ST['C']), P(l, ST['K'])]

def tab(rows, cw, st=()):
    t = Table(rows, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b2430')), ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dee2e6')),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('TOPPADDING', (0, 0), (-1, -1), 1.6), ('BOTTOMPADDING', (0, 0), (-1, -1), 1.6),
                           ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3)] + list(st)))
    return t

S = []
# --- faixa de situação
top = max((p for p in PTS if '(MG)' not in p['n']), key=lambda p: t72(p['v']))
crit = sorted(RIOS, key=lambda s: (-rstat(s), -(s['now'] / s['cotas'][1])))[0]
nlar = len(D.get('inmet_lar_dias') or []) and [len(a['ms']) for a in D['inmet_lar_dias']]
k = [kpi(f"{t72(top['v']):.0f} mm", f"maior chuva prevista em 72 h no RJ: {top['n']}", COR['LARANJA'] if t72(top['v']) >= 40 else COR['AMARELO']),
     kpi(f"{fm(crit['now']/100)} m", f"{crit['river']} em {crit['name']}: {NOMEC[rstat(crit)]} ({'subindo' if crit['d6'] > 0 else 'descendo' if crit['d6'] < 0 else 'estável'} {abs(crit['d6']):.0f} cm em 6 h)" + ('' if crit['t'][:5] == D['gerado_txt'][:5] else f"; última leitura {crit['t'].replace(':', 'h')}, estação sem dado novo"), COR[['VERDE','AMARELO','LARANJA','VERMELHO'][rstat(crit)]]),
     (kpi(' e '.join(str(n) for n in nlar), 'municípios com aviso laranja do INMET (hoje e amanhã)', COR['LARANJA']) if nlar else kpi('AMARELO', 'sem aviso laranja do INMET; só amarelo', COR['AMARELO'])),
     kpi(f"{cnt[3]} · {cnt[2]} · {cnt[1]}", 'quartéis em vermelho · laranja · amarelo', COR['VERMELHO'] if cnt[3] else COR['LARANJA'])]
t = Table([[x[0] for x in k], [x[1] for x in k]], colWidths=[W / 4] * 4)
t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')), ('LINEAFTER', (0, 0), (-2, -1), 1.5, colors.white),
                       ('LINEABOVE', (0, 0), (0, 0), 3, colors.HexColor(k[0][0].text.split('"')[1])), ('LINEABOVE', (1, 0), (1, 0), 3, colors.HexColor(k[1][0].text.split('"')[1])),
                       ('LINEABOVE', (2, 0), (2, 0), 3, colors.HexColor(k[2][0].text.split('"')[1])), ('LINEABOVE', (3, 0), (3, 0), 3, colors.HexColor(k[3][0].text.split('"')[1])),
                       ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('BOTTOMPADDING', (0, -1), (-1, -1), 4)]))
S.append(t)
S.append(Spacer(1, 3)); S.append(painel.caixa(ST['J'], W))

# --- 1. onde vai chover
S.append(P('1. Onde vai chover e quanto (próximas 72 h)', ST['H']))
mapa('/tmp/rdeo_mapa.png'); S.append(Image('/tmp/rdeo_mapa.png', width=W, height=W * 4.6 / 8.2))
# município -> região (pela região do ponto de previsão mais próximo)
MUNREG = {}
for f_ in D['mun']['features']:
    g_ = f_['geometry']; pl_ = g_['coordinates'][0] if g_['type'] == 'MultiPolygon' else g_['coordinates']
    xs_ = [c[0] for c in pl_[0]]; ys_ = [c[1] for c in pl_[0]]; la_, lo_ = sum(ys_) / len(ys_), sum(xs_) / len(xs_)
    MUNREG[f_['properties']['n']] = min((p for p in PTS if '(MG)' not in p['n']), key=lambda p: math.hypot(la_ - p['lat'], lo_ - p['lon']))['reg']
# tabela por região: maior valor entre os pontos da região, por dia
REG = {}
for p in F['pts']: REG.setdefault(p['reg'], []).append(p)
ORD = ['Médio Paraíba', 'Centro-Sul', 'Costa Verde', 'Serrana', 'Metropolitana · Capital', 'Metropolitana · Baixada', 'Metropolitana · Oeste', 'Metropolitana · Leste', 'Baixadas Litorâneas', 'Norte', 'Noroeste', 'Cabeceiras em MG']
PV = {p['n']: p for p in (PREV['forecast']['pts'] if PREV else [])}
rows = [[P(h, ST['T']) for h in ['Região', 'Ponto mais chuvoso', 'Medida 6 h (máx.)', 'Solo 72 h (máx.)', DAYS[0].replace('–', '-'), DAYS[1], DAYS[2], '72 h', 'Tendência ' + DAYS[3] + ' e ' + DAYS[4], 'Mudou desde ' + (PREV['forecast']['ts'][11:].replace(':', 'h') if PREV else '-')]]]
st = []
def _rk(r):
    # mesmo critério dos quartéis: (maior chuva medida em 6 h + maior prevista em 72 h) x fator de solo + aviso
    p = max(REG[r], key=lambda p: t72(p['v'])); mr = [m for m, rr in MUNREG.items() if rr == r]
    o6 = max([OBS6.get(m, 0) for m in mr] or [0]); so = max([SOLO.get(m, 0) for m in mr] or [0])
    av = 25 if any(m in VERM for m in mr) else 10 if any(m in LAR for m in mr) else 0
    return (o6 + t72(p['v'])) * min(2.0, 1 + so / 100) + av, so
for i, r in enumerate(sorted([r for r in ORD if r in REG], key=lambda r: -_rk(r)[0]), 1):
    pts_r, so_r = _rk(r)
    p = max(REG[r], key=lambda p: t72(p['v'])); v = p['v']
    tend = max(REG[r], key=lambda p: p['v'][3] + p['v'][4]); tv = tend['v'][3] + tend['v'][4]
    dm = ''
    if p['n'] in PV:
        dd = t72(v) - t72(PV[p['n']]['v'][1:4] if PREV['forecast']['days'][0].startswith('Hoje') and False else PV[p['n']]['v'])
        dm = f"{'+' if dd >= 0 else ''}{dd:.0f} mm"
    mr = [m for m, rr in MUNREG.items() if rr == r]; om = max(mr, key=lambda m: OBS6.get(m, 0)) if mr else None; ov = OBS6.get(om, 0) if om else 0
    rows.append([P(r.replace('Metropolitana · ', 'Metrop. '), ST['CB']), P(p['n'].replace('Rio de Janeiro ', 'Capital '), ST['C']), P(f"{ov:.0f} ({om})" if ov >= 1 else '0', ST['C']), P((f'<b>{so_r:.0f}</b>' if so_r >= 70 else f'{so_r:.0f}'), ST['C'])] + [P(f'{x:.0f}', ST['C']) for x in v[:3]] +
                [P(f'<b>{t72(v):.0f}</b>', ST['C']), P(f"{tv:.0f} mm ({tend['n'].replace(' (MG)', '')})", ST['C']), P(dm, ST['C'])])
    st.append(('BACKGROUND', (2, i), (2, i), colors.HexColor(ccor(ov * 1.5))))
    if so_r >= 70: st.append(('BACKGROUND', (3, i), (3, i), colors.HexColor('#e9d8c4')))
    for j in range(3): st.append(('BACKGROUND', (4 + j, i), (4 + j, i), colors.HexColor(dcor(v[j]))))
    st.append(('BACKGROUND', (7, i), (7, i), colors.HexColor(ccor(t72(v)))))
    st.append(('BACKGROUND', (8, i), (8, i), colors.HexColor(ccor(tv))))
S.append(tab(rows, [22 * mm, 25 * mm, 25 * mm, 13 * mm, 13 * mm, 12 * mm, 12 * mm, 11 * mm, 30 * mm, W - 163 * mm], st))
S.append(P('Regiões da mais para a menos crítica (chuva medida e prevista, solo encharcado e aviso). Solo de 70 mm ou mais em destaque. Mapa e tabela: modelo Open-Meteo de ' + F['ts'][11:].replace(':', 'h') + ' (45 pontos, estimativa entre eles). Medida 6 h: maior chuva das últimas 6 h (CEMADEN) entre os municípios da região. Pancadas de 30 a 60 mm em 1 h (aviso laranja) podem cair em qualquer ponto da área hachurada.', ST['S']))
S.append(PageBreak())

# --- 2. rios
S.append(P('2. Rios: nível e tendência', ST['H']))
SEL = sorted([s for s in RIOS if rstat(s) or abs(s['d6'] or 0) >= 20], key=lambda s: (-rstat(s), -s['now'] / s['cotas'][1]))
rows = [[P(h, ST['T']) for h in ['Rio · estação', 'Nível agora', 'Atenção · alerta · inundação', 'Situação', '6 h', '24 h', 'Leitura', 'O que esperar']]]; st = []
def espera(s):
    st_ = rstat(s); d6 = s['d6'] or 0
    kw = {'Rio Muriaé': 'Muriaé', 'Rio Carangola': 'Muriaé', 'Rio Pomba': 'Pomba'}.get(s['river'])
    chuva = ''
    if kw:
        bp = [p for p in F['pts'] if kw in (p.get('bacia') or '')]
        tv = max(p['v'][3] + p['v'][4] for p in bp)
        if tv >= 20: chuva = f'; {tv:.0f} mm na bacia em {DAYS[3][:2]} e {DAYS[4]}'
    if st_ >= 2 and d6 <= 0: return 'Passou o pico; desce devagar' + chuva
    if st_ >= 2: return 'Ainda sobe; acompanhar de hora em hora' + chuva
    if d6 < -10: return 'Descendo' + chuva
    if d6 > 10: return 'Subindo; acompanhar' + chuva
    return 'Estável' + chuva
for i, s in enumerate(SEL, 1):
    c = s['cotas']; x = rstat(s); d6 = s['d6'] or 0
    seta = '▲' if d6 > 2 else '▼' if d6 < -2 else '►'
    rows.append([P(f"<b>{s['river'].replace('Rio ', '')}</b> · {s['name']}", ST['C']), P(f"<b>{fm(s['now']/100)} m</b>", ST['C']), P(' · '.join(fm(v/100) for v in c), ST['C']),
                 P(f'<b>{NOMEC[x].upper()}</b>', ST['C']), P(f'{seta} {d6:+.0f}', ST['C']), P(f"{(s['d24'] or 0):+.0f}", ST['C']), P(s['t'][6:] if s['t'][:5] == D['gerado_txt'][:5] else f"<b>{s['t']}</b>", ST['C']), P(espera(s), ST['C'])])
    cc = ['#d3f9d8', '#fff3bf', '#ffd8a8', '#ffc9c9'][x]
    st += [('BACKGROUND', (3, i), (3, i), colors.HexColor(cc)), ('TEXTCOLOR', (4, i), (4, i), colors.HexColor('#c92a2a' if d6 > 2 else '#2b8a3e' if d6 < -2 else '#495057'))]
S.append(tab(rows, [40 * mm, 17 * mm, 27 * mm, 20 * mm, 13 * mm, 12 * mm, 11 * mm, W - 140 * mm], st))
S.append(P('Fontes: SGB e ANA. 6 h e 24 h: variação em cm. Leitura: hora do dado (com data em negrito quando é de outro dia: estação sem leitura nova). Só estações com cotas oficiais, acima da atenção ou com variação de 20 cm ou mais em 6 h; as demais estão normais e estáveis (ver o painel).', ST['S']))

# --- 3. quartéis
S.append(P('3. Quartéis que precisam estar em alerta', ST['H']))
QQ = sorted([q for q in Q if q['lv'] >= 2], key=lambda q: (-q['lv'], -q['pts']))
rows = [[P(h, ST['T']) for h in ['Nível', 'Quartel', 'CBA', 'Medida 6 h', 'Prevista 24 h · 72 h', 'Solo 72 h', 'Motivo']]]; st = []
for i, q in enumerate(QQ, 1):
    u = q['u']; n = NIV[q['lv']]
    rows.append([P(f'<b>{n}</b>', ST['T']), P(u['d'], ST['C']), P(u['cba'].replace('CBA ', ''), ST['C']), P(f"{q['o6']:.0f} mm", ST['C']), P(f"{q['c24']:.0f} · {q['c72']:.0f} mm", ST['C']), P(f"{q['solo']:.0f} mm", ST['C']), P('; '.join(dict.fromkeys(q['mot'])), ST['C'])])
    st += [('BACKGROUND', (0, i), (0, i), colors.HexColor(COR[n])), ('BACKGROUND', (3, i), (3, i), colors.HexColor(ccor(q['o6'] * 1.5))), ('BACKGROUND', (4, i), (4, i), colors.HexColor(ccor(q['c72'])))]
if len(rows) == 1: rows.append([P('-', ST['C']), P('Nenhum quartel em vermelho ou laranja.', ST['C']), '', '', '', '', ''])
S.append(tab(rows, [19 * mm, 40 * mm, 10 * mm, 15 * mm, 22 * mm, 15 * mm, W - 121 * mm], st))
AM = {}
for q in Q:
    if q['lv'] == 1: AM.setdefault(q['u']['cba'], []).append(q['u']['d'])
txt = ' · '.join(f"<b>{c}</b> {len(v)}" for c, v in sorted(AM.items(), key=lambda kv: -len(kv[1]))) + '. Lista completa no painel (camada Quartéis).'
CHM = [q for q in Q if q['lv'] == 1 and q['o6'] >= 20]
if CHM: txt = '<b>Com chuva forte medida nas últimas 6 h:</b> ' + '; '.join(f"{q['u']['d']} ({q['u']['cba']}, {q['o6']:.0f} mm)" for q in sorted(CHM, key=lambda q: -q['o6'])) + '. ' + txt
S.append(Spacer(1, 2))
t = Table([[P('<b>AMARELO</b>', ST['T']), P(f'{cnt[1]} quartéis em atenção. ' + txt, ST['S'])]], colWidths=[19 * mm, W - 19 * mm])
t.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, 0), colors.HexColor(COR['AMARELO'])), ('BACKGROUND', (1, 0), (1, 0), colors.HexColor('#fff9db')), ('VALIGN', (0, 0), (-1, -1), 'MIDDLE')]))
S.append(t)
S.append(P('<b>Cor:</b> <font color="#c92a2a"><b>VERMELHO</b></font> com sirene acionada no município, nível 2 do monitor, rio em inundação ou acima do alerta subindo, aviso vermelho, 50 mm em 24 h com aviso laranja, ou 30 mm medidos em 6 h (ou 60 mm em 72 h com aviso) sobre solo encharcado. '
           '<font color="#e8590c"><b>LARANJA</b></font> com nível 1 do monitor, rio acima do alerta, vento forte, 40 mm em 72 h com aviso laranja, ou 30 mm sobre solo com 70 mm. <font color="#c99700"><b>AMARELO</b></font> com rio na atenção, cheia a montante, 20 mm em 72 h com aviso ou 30 mm em 72 h. '
           '<b>Ordem:</b> dentro de cada cor, do maior para o menor risco. Especializadas (CBA VIII e X) só por ordem do Secretário.', ST['S']))
open('/tmp/rdeo_q.json', 'w').write(json.dumps([[q['u']['d'], q['u']['cba'], NIV[q['lv']], round(q['c24']), round(q['c72']), q['solo'], q['mot']] for q in QQ], ensure_ascii=False))

# --- 4. decisões (montadas a partir dos dados)
S.append(P('4. Decisões para o comando', ST['H']))
dec = []
vq = [q for q in QQ if q['lv'] == 3]
if vq: dec.append(f"<b>Vermelho:</b> GRD em prontidão e leitura de hora em hora em {', '.join(q['u']['d'] + ' (' + q['u']['cba'] + ')' for q in vq)}.")
lc = {}
for q in QQ:
    if q['lv'] == 2: lc.setdefault(q['u']['cba'], []).append(q['u']['d'])
if lc: dec.append('<b>Laranja:</b> GRD de sobreaviso e equipe de corte de árvore e salvamento pronta em ' + '; '.join(f"{c} ({', '.join(v)})" for c, v in sorted(lc.items())) + '. Decisão: Cmt do CBA; reforço entre CBA, CHEMG.')
for s in SEL:
    if rstat(s) >= 2: dec.append(f"<b>Rio:</b> {s['river']} em {s['name']} {fm(s['now']/100)} m ({NOMEC[rstat(s)]}, {s['d6']:+.0f} cm em 6 h). {espera(s)}.")
bm = [p for p in F['pts'] if 'Muriaé' in (p.get('bacia') or '') or 'Pomba' in (p.get('bacia') or '')]
if bm:
    pm = max(bm, key=lambda p: p['v'][3] + p['v'][4]); tv = pm['v'][3] + pm['v'][4]
    if tv >= 25: dec.append(f"<b>Tendência:</b> até {tv:.0f} mm em {DAYS[3]} e {DAYS[4]} nas bacias do Muriaé e do Pomba ({pm['n']}): manter o CBA IV de sobreaviso e acompanhar as réguas.")
if PREV:
    dd = t72(top['v']) - t72(PV.get(top['n'], top)['v'])
    big = [p for p in F['pts'] if p['n'] in PV and abs(t72(p['v']) - t72(PV[p['n']]['v'])) >= 15]
    if big: dec.append(f"<b>Confiança:</b> a previsão mudou 15 mm ou mais em {len(big)} pontos desde {PREV['forecast']['ts'][11:].replace(':', 'h')}. Reavaliar na próxima rodada antes de mover recursos entre CBA.")
S.append(tab([[P('Nº', ST['T']), P('Decisão', ST['T'])]] + [[P(str(i), ST['CB']), P(x, ST['J'])] for i, x in enumerate(dec, 1)], [8 * mm, W - 8 * mm]))
S.append(P(f"Fontes: CEMADEN, SGB, ANA, INMET (avisos), Open-Meteo, cálculo de alerta do monitor (PTO Operação Extremos). Dados até {D['gerado_txt']}. Sem dados do Sisgeo.", ST['S']))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=24 * mm, bottomMargin=13 * mm,
                        title=f'CBMERJ · Relatório de Decisão Estratégica Operacional nº {NUM}', author='EMG · BM/4 · CBMERJ')
doc.build(S, onFirstPage=hdr, onLaterPages=hdr)
print('ok', cnt)

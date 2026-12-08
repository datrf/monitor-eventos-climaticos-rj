"""Relatório de Risco de Incêndio Florestal (visão CBMERJ), modelo 2 · até 4 páginas
Nível do quartel pela escala do INPE (Risco de Fogo previsto, hoje a +3 dias). Cruza com:
  - FMA+ (Fórmula de Monte Alegre alterada), complementar;
  - índice de calor (NOAA, Rothfusz) e sensação térmica, para a segurança da guarnição;
  - regra 30-30-30 (T >= 30 °C, UR <= 30 %, vento >= 30 km/h), hora a hora;
  - vento hora a hora 10h-18h, dias sem chuva e chuva acumulada (Open-Meteo);
  - seta de rumo e cone de propagação estimada (1, 3 e 6 h, regra dos 10 % do vento);
  - ocorrências de fogo em vegetação (Sisgeo) e focos de calor (INPE) para validação.
Entradas fora do repositório (pasta MEC_FOGO): inpe_rf.txt, inpe_meta.json, inpe_focos_hist.json, fma_quarteis.txt,
om_diario.txt, om_horas.txt, sisgeo_fv_por_quartel.txt, sisgeo_fv_meta.json.
Uso: MEC_DATA=data.json MEC_FOGO=pasta python3 rif2.py NUM "EMISSAO" SAIDA.pdf
"""
import json, os, sys, math
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MPoly, Wedge, FancyArrow
from matplotlib.lines import Line2D
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer, PageBreak, KeepTogether
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import painel

NUM, EMIT, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(os.environ.get('MEC_DATA', 'data.json'))); U = D['obm']['u']
DIR = os.environ['MEC_FOGO']
def J(n): return json.load(open(os.path.join(DIR, n)))
META_S, META_I, HIST = J('sisgeo_fv_meta.json'), J('inpe_meta.json'), J('inpe_focos_hist.json')
FD = '/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DV', FD + 'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('DVB', FD + 'DejaVuSans-Bold.ttf'))
plt.rcParams['font.family'] = 'DejaVu Sans'
DIAS = ['08/12', '09/12', '10/12', '11/12']
FMA_HOJE = 3  # fma_quarteis.txt traz 05/12 a 11/12

# ---------- escalas ----------
RCL = [(0.15, 'mínimo', '#a5d8ff'), (0.40, 'baixo', '#8ce99a'), (0.70, 'médio', '#ffd43b'), (0.95, 'alto', '#fd7e14'), (9, 'crítico', '#e03131')]
def rcls(v): return next(n for lim, n, c in RCL if v < lim)
def rcor(v): return next(c for lim, n, c in RCL if v < lim)
RORD = {n: k for k, (lim, n, c) in enumerate(RCL)}
def fcls(v): return 'nulo' if v <= 3.0 else 'pequeno' if v <= 8.0 else 'médio' if v <= 14.0 else 'alto' if v <= 24.0 else 'muito alto'
def fcol(v): return '#d3f9d8' if v <= 3 else '#fff3bf' if v <= 8 else '#ffd8a8' if v <= 14 else '#ffc9c9'
def hcls(v): return 'normal' if v < 27 else 'cuidado' if v < 32 else 'cuidado extremo' if v < 41 else 'perigo' if v < 54 else 'perigo extremo'
def hcol(v): return '#f1f3f5' if v < 27 else '#fff3bf' if v < 32 else '#ffd8a8' if v < 41 else '#ffc9c9' if v < 54 else '#e599f7'
def fm(x, n=1): return f'{x:.{n}f}'.replace('.', ',')
RUMOS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSO', 'SO', 'OSO', 'O', 'ONO', 'NO', 'NNO']
def rumo(g): return RUMOS[int((g % 360) / 22.5 + .5) % 16]

# ---------- entradas ----------
R = {}
for tk in open(os.path.join(DIR, 'inpe_rf.txt')).read().split():
    k, v = tk.split(':'); a = [int(x) for x in v.split('.')]; R[int(k)] = dict(hoje=a[0] / 100, max=a[1] / 100, pix=a[2] / 100)
F = {}
for l in open(os.path.join(DIR, 'fma_quarteis.txt')):
    p = l.strip().split('|'); F[int(p[0])] = [float(x) for x in p[1].split(',')][FMA_HOJE:]
O = {}
for tk in open(os.path.join(DIR, 'sisgeo_fv_por_quartel.txt')).read().split():
    a = [int(x) for x in tk.split('.')]; O[a[0]] = dict(n90=a[1], n30=a[2], n14=a[3])
M = {}; TS_OM = ''
for l in open(os.path.join(DIR, 'om_diario.txt')):
    l = l.strip()
    if l.startswith('TS'): TS_OM = l.split()[1]; continue
    i, ds, dsr, s7, s30 = l.split('|'); dd = []
    for x in ds.split(';'):
        a = x.split(',')
        dd.append(dict(tx=float(a[0]), ur=int(a[1]), gx=int(a[2]), ax=int(a[3]), hi=int(a[4]), n30=int(a[5]), p=float(a[6]), dir=int(a[7]), ws=int(a[8])))
    M[int(i)] = dict(d=dd, dsr=int(dsr), s7=float(s7), s30=float(s30))
H = {}
for l in open(os.path.join(DIR, 'om_horas.txt')):
    i, rest = l.strip().split('|'); H[int(i)] = {}
    for tk in rest.split():
        k, v = tk.split(':'); a = [int(x) for x in v.split('.')]; H[int(i)][(k[:2], int(k[2:]))] = a  # T, UR, vento, rajada, direção (de onde vem)

Q = []
for i, u in enumerate(U):
    if u.get('esp') or i not in M: continue
    r = R[i]; m = M[i]; f = F[i]; o = O.get(i, dict(n90=0, n30=0, n14=0))
    Q.append(dict(i=i, u=u, rh=r['hoje'], rx=r['max'], cl=rcls(r['max']), f=f, fx=max(f), m=m, o=o,
                  hi=max(d['hi'] for d in m['d']), ax=max(d['ax'] for d in m['d']), tx=max(d['tx'] for d in m['d']), ur=min(d['ur'] for d in m['d']),
                  gx=max(d['gx'] for d in m['d']), pr=sum(d['p'] for d in m['d']), n30h=sum(d['n30'] for d in m['d'])))
Q.sort(key=lambda q: (-q['rx'], -q['fx']))
cnt = {n: sum(q['cl'] == n for q in Q) for lim, n, c in RCL}
AC = [q for q in Q if q['rx'] >= 0.70]              # alto ou crítico: setas, cones e vento hora a hora
MD = [q for q in Q if q['rx'] >= 0.40]              # médio ou acima: tabela
CBAS = ['CBA I', 'CBA II', 'CBA III', 'CBA IV', 'CBA V', 'CBA VI', 'CBA VII', 'CBA IX']
CBAS = [c for c in CBAS if any(q['u']['cba'] == c for q in Q)] + sorted({q['u']['cba'] for q in Q} - set(CBAS))
def curto(q): return q['u']['d'].split(' ', 2)[-1] if q['u']['d'].split(' ')[0] in ('DBM', 'PABM') else q['u']['d'].split(' ', 2)[-1]

# ---------- propagação estimada ----------
# Regra dos 10 % (Cruz e Alexander, 2019): velocidade da frente ~ 10 % da velocidade média do vento a 10 m.
# Usada como limite superior, para vegetação seca. Cone de 25 graus para cada lado do rumo.
CONE = 25; HS = (1, 3, 6)
def prop(q, d): x = q['m']['d'][d]; return dict(de=x['dir'], para=(x['dir'] + 180) % 360, v=x['ws'], km=[0.10 * x['ws'] * h for h in HS])

# ---------- figuras ----------
def base(ax):
    for f in D['mun']['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for pl in polys: ax.add_patch(MPoly(pl[0], closed=True, fc='#f8f9fa', ec='#ced4da', lw=.35))
KX = 1 / math.cos(math.radians(21.6))

def mapa_risco(path):
    fig, ax = plt.subplots(figsize=(8.2, 3.7)); base(ax)
    for q in sorted(Q, key=lambda q: q['rx']):
        ax.plot(q['u']['lo'], q['u']['la'], 'o', ms=4.5 if q['rx'] < .4 else 7.5, mfc=rcor(q['rx']), mec='#495057' if q['rx'] < .15 else 'white', mew=.6, zorder=5)
    for q in MD:
        ax.annotate(curto(q), (q['u']['lo'], q['u']['la']), xytext=(5, 2), textcoords='offset points', fontsize=5.6, zorder=9,
                    bbox=dict(boxstyle='round,pad=.1', fc='white', ec='none', alpha=.8))
    ax.set_xlim(-44.9, -40.9); ax.set_ylim(-23.4, -20.75); ax.set_aspect(KX); ax.axis('off')
    h = [Line2D([], [], marker='o', ls='', mfc=c, mec='#868e96', ms=7, label=f'{n} ({cnt[n]})') for lim, n, c in reversed(RCL)]
    ax.legend(handles=h, loc='lower right', fontsize=7, framealpha=.95, title='Risco de Fogo do INPE (maior até 11/12)', title_fontsize=7.2)
    plt.tight_layout(pad=.2); plt.savefig(path, dpi=200); plt.close()

def mapa_cone(path):
    fig, axs = plt.subplots(1, 2, figsize=(8.4, 4.0))
    for d, ax in enumerate(axs):
        base(ax)
        for q in AC:
            p = prop(q, d); lo, la = q['u']['lo'], q['u']['la']
            ang = 90 - p['para']  # graus matemáticos
            for km, a in zip(reversed(p['km']), (.30, .45, .70)):
                r = km / 111.0
                w = Wedge((0, 0), r, ang - CONE, ang + CONE, fc=rcor(q['rx']), ec='none', alpha=a)
                pts = w.get_path().vertices * r if False else None
                # wedge em coordenadas geográficas com correção de longitude
                th = [math.radians(ang - CONE + k * 2 * CONE / 20) for k in range(21)]
                poly = [(lo, la)] + [(lo + r * math.cos(t) * KX, la + r * math.sin(t)) for t in th]
                ax.add_patch(MPoly(poly, closed=True, fc=rcor(q['rx']), ec='none', alpha=a, zorder=4))
            L = 0.10
            ax.add_patch(FancyArrow(lo, la, L * math.cos(math.radians(ang)) * KX, L * math.sin(math.radians(ang)), width=.006, head_width=.035, head_length=.035,
                                    length_includes_head=True, fc='#1b2430', ec='none', zorder=6))
            ax.plot(lo, la, 'o', ms=4.5, mfc=rcor(q['rx']), mec='white', mew=.6, zorder=7)
            ax.annotate(f"{curto(q)}\n{p['v']} km/h", (lo, la), xytext=(-4, -3), textcoords='offset points', ha='right', va='top', fontsize=4.9, zorder=8,
                        bbox=dict(boxstyle='round,pad=.08', fc='white', ec='none', alpha=.75))
        ax.set_xlim(-42.45, -40.9); ax.set_ylim(-22.35, -20.85); ax.set_aspect(KX); ax.axis('off')
        ax.set_title(['Hoje, 08/12 (10h a 18h)', 'Amanhã, 09/12 (10h a 18h)'][d], fontsize=8.5, fontweight='bold')
        # escala de 10 km
        x0, y0 = -42.38, -22.28; ax.plot([x0, x0 + 10 / 111 * KX], [y0, y0], color='#1b2430', lw=1.4); ax.text(x0, y0 + .025, '10 km', fontsize=5.5)
    plt.tight_layout(pad=.3); plt.savefig(path, dpi=220); plt.close()

# ---------- PDF ----------
W = A4[0] - 24 * mm
ST = dict(B=ParagraphStyle('b', fontName='DV', fontSize=8.4, leading=10.8, alignment=TA_JUSTIFY),
          S=ParagraphStyle('s', fontName='DV', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#495057'), alignment=TA_JUSTIFY),
          K=ParagraphStyle('k', fontName='DV', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#495057'), alignment=TA_CENTER),
          J=ParagraphStyle('j', fontName='DV', fontSize=7.4, leading=8.9, alignment=TA_JUSTIFY),
          H=ParagraphStyle('h', fontName='DVB', fontSize=10.3, leading=12.8, spaceBefore=5, spaceAfter=3, textColor=colors.HexColor('#1b2430')),
          T=ParagraphStyle('t', fontName='DVB', fontSize=6.8, leading=8.2, textColor=colors.white, alignment=TA_CENTER),
          C=ParagraphStyle('c', fontName='DV', fontSize=7, leading=8.4, alignment=TA_CENTER),
          c=ParagraphStyle('cs', fontName='DV', fontSize=6.3, leading=7.4, alignment=TA_CENTER),
          CB=ParagraphStyle('cb', fontName='DVB', fontSize=7, leading=8.4, alignment=TA_CENTER))
P = Paragraph
PAG = [4]
def hdr(c, d):
    w, h = A4
    c.setFillColor(colors.HexColor('#1b2430')); c.rect(0, h - 20 * mm, w, 20 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor('#d9480f')); c.rect(0, h - 21.2 * mm, w, 1.2 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont('DVB', 12); c.drawString(12 * mm, h - 9 * mm, 'CBMERJ · RELATÓRIO DE RISCO DE INCÊNDIO FLORESTAL')
    c.setFont('DV', 8); c.drawString(12 * mm, h - 14.5 * mm, f'Nº {NUM} · emitido em {EMIT} · hoje hora a hora e próximos 3 dias · visão operacional do CBMERJ')
    c.setFont('DVB', 8); c.drawRightString(w - 12 * mm, h - 9 * mm, 'EMG · BM/4 · USO INTERNO')
    c.setFont('DV', 6.5); c.setFillColor(colors.HexColor('#868e96'))
    c.drawString(12 * mm, 8 * mm, 'Apoio à decisão. Índices e previsão de modelo; a propagação é estimativa. Não substitui os avisos do INMET, do INPE e da Defesa Civil.')
    c.drawRightString(w - 12 * mm, 8 * mm, f'Página {d.page} de {PAG[0]}')
    painel.rodape(c, 12 * mm, 4.5 * mm, w)
def kpi(v, l, cor): return [P(f'<font size=15 color="{cor}"><b>{v}</b></font>', ST['C']), P(l, ST['K'])]
def tab(rows, cw, st=(), fs=None):
    t = Table(rows, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b2430')), ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dee2e6')),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('TOPPADDING', (0, 0), (-1, -1), 1), ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
                           ('LEFTPADDING', (0, 0), (-1, -1), 2), ('RIGHTPADDING', (0, 0), (-1, -1), 2), ('FONTNAME', (0, 1), (-1, -1), 'DV'),
                           ('FONTSIZE', (0, 1), (-1, -1), fs or 7)] + list(st)))
    t.hAlign = 'CENTER'
    return t

def ult7():
    from collections import Counter
    c = Counter('capital' if x[2] == 'Rio de Janeiro' else x[2] for x in META_S['ultimos7d'])
    return ', '.join(f'{v} {"na " if k == "capital" else "em "}{k}' for k, v in c.most_common())

def montar():
    S = []
    hx = max(Q, key=lambda q: q['hi']); hxd = DIAS[[d['hi'] for d in hx['m']['d']].index(hx['hi'])]
    n7 = len(META_S['ultimos7d']); n30h = sum(q['n30h'] for q in Q)
    urmin = min(Q, key=lambda q: q['ur'])
    k = [kpi(f"{cnt['crítico']} · {cnt['alto']}", 'quartéis com risco do INPE crítico · alto até 11/12 (de 109)', '#e03131'),
         kpi(f"{cnt['médio']}", 'quartéis com risco médio', '#f08c00'),
         kpi(f"{hx['hi']} °C", f"maior índice de calor ({hcls(hx['hi'])}): {curto(hx)}, {hxd}", '#d9480f' if hx['hi'] >= 41 else '#f08c00'),
         kpi(f"{n30h}", f"horas na regra 30-30-30 em 4 dias (menor UR: {urmin['ur']}%)", '#2b8a3e' if n30h == 0 else '#e03131'),
         kpi(f"{META_I['focos48h']} · {n7}", 'focos INPE em 48 h · fogo em vegetação no Sisgeo em 7 dias', '#2b8a3e')]
    t = Table([[x[0] for x in k], [x[1] for x in k]], colWidths=[W / 5] * 5)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')), ('LINEAFTER', (0, 0), (-2, -1), 1.5, colors.white),
                           ('LINEABOVE', (0, 0), (0, 0), 3, colors.HexColor('#e03131')), ('LINEABOVE', (1, 0), (1, 0), 3, colors.HexColor('#f08c00')),
                           ('LINEABOVE', (2, 0), (2, 0), 3, colors.HexColor('#d9480f')), ('LINEABOVE', (3, 0), (4, 0), 3, colors.HexColor('#2b8a3e')),
                           ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('BOTTOMPADDING', (0, -1), (-1, -1), 4)]))
    S.append(t); S.append(Spacer(1, 3)); S.append(painel.caixa(ST['J'], W))

    regs = sorted({q['u']['cba'] for q in AC})
    s30 = [q['m']['s30'] for q in AC]; urac = min(q['ur'] for q in AC); vac = max(prop(q, d)['v'] for q in AC for d in (0, 1))
    sit = (f"<b>Situação:</b> o INPE dá risco <b>crítico em {cnt['crítico']}</b> e <b>alto em {cnt['alto']}</b> quartéis, todos no Norte e no Noroeste Fluminense "
           f"({' e '.join(regs)}), e risco médio em mais {cnt['médio']}. É a área que menos choveu em 30 dias ({fm(min(s30), 0)} a {fm(max(s30), 0)} mm, "
           f"contra 290 a 420 mm na Serrana), com pasto e restinga. O tempo, porém, está úmido: a umidade não cai abaixo de {urac}% nesses quartéis até 11/12, "
           f"o vento médio da tarde fica entre {min(prop(q, d)['v'] for q in AC for d in (0, 1))} e {vac} km/h e nenhuma hora atinge a regra 30-30-30. A chuva prevista até 11/12 é pouca: {fm(min(q['pr'] for q in AC), 0)} a {fm(max(q['pr'] for q in AC), 0)} mm no total. "
           f"O quadro é de <b>vegetação seca por falta de chuva acumulada, sem tempo de fogo extremo</b>: um foco pode pegar, mas tende a propagar devagar. "
           f"O ponto de atenção para a guarnição é o <b>calor</b>: índice de calor de cuidado extremo em todo o estado e de perigo em {sum(q['hi'] >= 41 for q in Q)} quartéis em algum dia até 11/12, sobretudo em 10 e 11/12.")
    S.append(Spacer(1, 3)); S.append(P(sit, ST['B']))

    S.append(P('1. Risco de fogo por quartel (escala do INPE)', ST['H']))
    mapa_risco('/tmp/rif2_mapa.png'); S.append(Image('/tmp/rif2_mapa.png', width=W * 0.70, height=W * 0.70 * 3.7 / 8.2))

    S.append(P('2. Quartéis com risco médio ou acima', ST['H']))
    hd = ['Quartel', 'CBA', 'Risco INPE hoje → máx.', 'FMA+ máx.', 'T máx. · UR mín.', 'Rajada máx.', 'Índice de calor máx.', 'Dias sem chuva · chuva 7 d · 30 d', 'Chuva prev. 08 a 11/12']
    rows = [[P(h, ST['T']) for h in hd]]; st = []
    for j, q in enumerate(MD, 1):
        m = q['m']
        rows.append([P(q['u']['d'], ST['c']), q['u']['cba'], P(f"{fm(q['rh'], 2)} → <b>{fm(q['rx'], 2)}</b><br/>{q['cl']}", ST['c']),
                     P(f"{fm(q['fx'])}<br/>{fcls(q['fx'])}", ST['c']), f"{fm(q['tx'])} °C · {q['ur']}%", f"{q['gx']} km/h",
                     P(f"{q['hi']} °C · {hcls(q['hi'])}", ST['c']), f"{m['dsr']} · {fm(m['s7'], 0)} · {fm(m['s30'], 0)} mm", f"{fm(q['pr'], 0)} mm"])
        st += [('BACKGROUND', (2, j), (2, j), colors.HexColor(rcor(q['rx']))), ('BACKGROUND', (3, j), (3, j), colors.HexColor(fcol(q['fx']))),
               ('BACKGROUND', (6, j), (6, j), colors.HexColor(hcol(q['hi'])))]
    S.append(tab(rows, [40 * mm, 12 * mm, 21 * mm, 15 * mm, 21 * mm, 14 * mm, 27 * mm, 22 * mm, W - 172 * mm], st, fs=6.6))
    S.append(P('Ordem: do maior para o menor risco do INPE. Risco INPE: mediana dos pixels válidos num quadrado de cerca de 12 x 12 km em volta do quartel, hoje e maior valor até 11/12. '
               'FMA+: índice local complementar (nulo até 3; pequeno até 8; médio até 14; alto até 24). Temperatura, umidade, rajada, índice de calor e chuva prevista: maior ou menor valor de 08 a 11/12 no modelo. '
               'Dias sem chuva: dias seguidos, até hoje, com menos de 1 mm no modelo.', ST['S']))

    # ---------- propagação ----------
    S.append(PageBreak())
    S.append(P('3. Para onde o fogo tende a ir (estimativa)', ST['H']))
    S.append(P('Seta: rumo para onde o vento médio da tarde (10h a 18h) empurra o fogo, para cada quartel com risco alto ou crítico. Cone: alcance estimado da frente em 1, 3 e 6 h, '
               f'abrindo {CONE} graus para cada lado. Não há foco de calor ativo no estado em 48 h; o cone mostra o comportamento esperado se um incêndio começar na vegetação em volta do quartel.', ST['J']))
    mapa_cone('/tmp/rif2_cone.png'); S.append(Image('/tmp/rif2_cone.png', width=W * 0.8, height=W * 0.8 * 4.0 / 8.4))
    hd = ['Quartel', 'CBA', 'Hoje: vento de · velocidade', 'Fogo segue para', 'Alcance 1 h · 3 h · 6 h', 'Amanhã: vento de · velocidade', 'Fogo segue para', 'Alcance 1 h · 3 h · 6 h']
    rows = [[P(h, ST['T']) for h in hd]]
    for q in AC:
        a, b = prop(q, 0), prop(q, 1)
        rows.append([P(q['u']['d'], ST['c']), q['u']['cba'], f"{rumo(a['de'])} · {a['v']} km/h", P(f"<b>{rumo(a['para'])}</b>", ST['C']), ' · '.join(fm(x) for x in a['km']) + ' km',
                     f"{rumo(b['de'])} · {b['v']} km/h", P(f"<b>{rumo(b['para'])}</b>", ST['C']), ' · '.join(fm(x) for x in b['km']) + ' km'])
    S.append(tab(rows, [44 * mm, 13 * mm, 22 * mm, 16 * mm, 23 * mm, 22 * mm, 16 * mm, W - 156 * mm], fs=6.6))
    S.append(P('<b>Leia como teto, não como previsão.</b> A regra dos 10% (velocidade da frente perto de 10% da velocidade do vento a 10 m; Cruz e Alexander, 2019) vale para vegetação seca. '
               'Com umidade acima de 50%, como hoje, a frente real tende a andar bem menos. Relevo, aceiros, rios e estradas mudam o caminho; numa encosta o fogo sobe mais rápido que o cone mostra. '
               'No litoral (São João da Barra a Carapebus) o vento vira de sul e sudeste hoje para leste amanhã, e o rumo do fogo gira de norte para oeste: quem combate pelo flanco deve contar com essa mudança. No Noroeste o vento segue de leste e nordeste.', ST['S']))

    # ---------- vento hora a hora ----------
    for di, (dk, tit) in enumerate((('08', 'hoje, 08/12'),)):
        S.append(P(f"{4 + di if di == 0 else '4'}. Vento hora a hora, 10h às 18h, {tit}" if di == 0 else f"Vento hora a hora, 10h às 18h, {tit}", ST['H'] if di == 0 else ParagraphStyle('h2', parent=ST['H'], fontSize=8.6, spaceBefore=3)))
        hd = ['Quartel'] + [f'{h}h' for h in range(10, 19)] + ['T máx. · UR mín.']
        rows = [[P(h, ST['T']) for h in hd]]; st = []
        for j, q in enumerate(AC, 1):
            hh = H[q['i']]; ln = [P(curto(q), ST['c'])]
            for c, h in enumerate(range(10, 19), 1):
                T, UR, V, G, Dd = hh[(dk, h)]
                ln.append(P(f"{V}/{G} <b>{rumo(Dd)}</b>", ST['c']))
                if G >= 40: st.append(('BACKGROUND', (c, j), (c, j), colors.HexColor('#ffd8a8')))
                elif G >= 30: st.append(('BACKGROUND', (c, j), (c, j), colors.HexColor('#fff3bf')))
            ts = [hh[(dk, h)][0] for h in range(10, 19)]; us = [hh[(dk, h)][1] for h in range(10, 19)]
            ln.append(f"{max(ts)} °C · {min(us)}%"); rows.append(ln)
        S.append(tab(rows, [31 * mm] + [15.5 * mm] * 9 + [W - 31 * mm - 139.5 * mm], st, fs=6.4))
    S.append(P('Em cada hora: vento médio / rajada (km/h) e o rumo de onde o vento vem. Amarelo: rajada de 30 km/h ou mais; laranja: 40 km/h ou mais. '
               f'Modelo Open-Meteo, consulta de 08/12 às {int(TS_OM[11:13]) - 3:02d}h{TS_OM[14:16]}; as horas anteriores à consulta são análise do modelo, não medição.', ST['S']))

    # ---------- segurança ----------
    S.append(P('5. Calor e segurança da guarnição', ST['H']))
    hd = ['CBA', 'Quartéis'] + [f'{d}<br/>calor · sensação' for d in DIAS] + ['Quartel de maior índice de calor', 'Horas 30-30-30']
    rows = [[P(h, ST['T']) for h in hd]]; st = []
    for j, c in enumerate(CBAS, 1):
        qs = [q for q in Q if q['u']['cba'] == c]
        hi = [max(q['m']['d'][d]['hi'] for q in qs) for d in range(4)]; ax_ = [max(q['m']['d'][d]['ax'] for q in qs) for d in range(4)]
        top = max(qs, key=lambda q: q['hi'])
        rows.append([c, str(len(qs))] + [f"{hi[d]} · {ax_[d]} °C" for d in range(4)] + [P(f"{top['u']['d']} ({top['hi']} °C)", ST['c']), str(sum(q['n30h'] for q in qs))])
        st += [('BACKGROUND', (2 + d, j), (2 + d, j), colors.HexColor(hcol(hi[d]))) for d in range(4)]
    S.append(tab(rows, [15 * mm, 15 * mm, 21 * mm, 21 * mm, 21 * mm, 21 * mm, W - 135 * mm, 21 * mm], st))
    nper = sum(q['hi'] >= 41 for q in Q)
    S.append(P(f"Maior valor do dia entre os quartéis de cada CBA. Índice de calor (NOAA): cuidado de 27 a 32 °C; cuidado extremo de 32 a 41 °C; perigo de 41 a 54 °C; perigo extremo acima. "
               f"{nper} quartéis chegam a perigo em algum dia até 11/12. Sensação térmica: temperatura aparente do modelo (inclui vento e radiação).", ST['S']))
    S.append(P('<b>Na prática:</b> combate a incêndio em vegetação com o índice de calor em cuidado extremo ou perigo exige revezamento curto na linha de fogo, água e sombra para a guarnição, '
               'e atenção a sinais de exaustão (tontura, cãibra, confusão). Evitar o trabalho pesado entre 11h e 16h sempre que a situação permitir. '
               '<b>Regra 30-30-30:</b> temperatura de 30 °C ou mais, umidade de 30% ou menos e vento de 30 km/h ou mais na mesma hora indicam comportamento extremo do fogo. '
               f'Nenhuma hora de 08 a 11/12 atende à regra em nenhum quartel: a umidade mínima prevista no estado é de {urmin["ur"]}%.', ST['B']))

    S.append(P('6. Tendência dos próximos 3 dias por CBA', ST['H']))
    hd = ['CBA', 'Maior risco INPE até 11/12', 'Crítico · alto · médio'] + [f'FMA+ {d}' for d in DIAS] + [f'Chuva {d}' for d in DIAS]
    rows = [[P(h, ST['T']) for h in hd]]; st = []
    for j, c in enumerate(CBAS, 1):
        qs = [q for q in Q if q['u']['cba'] == c]
        rr = max(q['rx'] for q in qs); fx = [max(q['f'][d] for q in qs) for d in range(4)]; pr = [sum(q['m']['d'][d]['p'] for q in qs) / len(qs) for d in range(4)]
        rows.append([c, P(f"{fm(rr, 2)} ({rcls(rr)})", ST['c']), f"{sum(q['cl'] == 'crítico' for q in qs)} · {sum(q['cl'] == 'alto' for q in qs)} · {sum(q['cl'] == 'médio' for q in qs)}"]
                    + [fm(v) for v in fx] + [fm(v) for v in pr])
        st += [('BACKGROUND', (1, j), (1, j), colors.HexColor(rcor(rr)))] + [('BACKGROUND', (3 + d, j), (3 + d, j), colors.HexColor(fcol(v))) for d, v in enumerate(fx)]
    S.append(tab(rows, [15 * mm, 24 * mm, 20 * mm] + [15.5 * mm] * 4 + [W - 121 * mm] * 0 + [(W - 121 * mm) / 4] * 4, st))
    S.append(P('FMA+: maior valor entre os quartéis do CBA. Chuva: média prevista no dia (mm) nos quartéis do CBA. O INPE publica o risco previsto até 3 dias à frente; aqui entra o maior valor do período.', ST['S']))
    ce = [q for q in AC]; ex = max(q['fx'] for q in ce)
    S.append(P(f"<b>Leitura:</b> no Norte e no Noroeste o risco do INPE se mantém alto a crítico até 11/12, porque a chuva prevista é fraca para repor o déficit de 30 dias. "
               f"O índice local (FMA+) não passa de {fm(ex)} ({fcls(ex)}) nesses quartéis: as chuvas dos últimos dias e a umidade alta seguram a ignição. "
               "Nas demais regiões, o risco segue mínimo a baixo, com chuva diária prevista.", ST['B']))

    S.append(P('7. Validação com fatos reais', ST['H']))
    m = META_S['por_mes']; ref = HIST['referencia']
    S.append(P(f"<b>Focos de calor do INPE:</b> nenhum no estado de 06 a 08/12. Em dezembro, {HIST['dez_total']} focos ({HIST['dez_detalhe']}). De setembro a dezembro, os municípios com mais focos foram "
               + '; '.join(f'{a} ({b})' for a, b in HIST['top_set_dez']) + '. O satélite de referência do INPE caiu mês a mês (' + '; '.join(f'{k}: {v}' for k, v in ref.items()) + '), '
               "acompanhando a entrada da estação chuvosa. Campos dos Goytacazes e São Francisco de Itabapoana, onde o modelo marca risco crítico, são de fato as áreas com mais focos no período.", ST['J']))
    S.append(P(f"<b>Fogo em vegetação no Sisgeo</b> ({META_S['periodo']}): <b>{META_S['total']}</b> ocorrências, {META_S['com_despacho']} com viatura despachada. Por mês: "
               + '; '.join(f'{k} {v}' for k, v in m.items()) + f". Nos últimos 7 dias, {len(META_S['ultimos7d'])} ocorrências: {ult7()}. "
               f"Nos quartéis com risco alto ou crítico houve {sum(q['o']['n30'] for q in AC)} ocorrências em 30 dias e {sum(q['o']['n90'] for q in AC)} em 90. "
               "A maior parte da demanda é urbana (terreno baldio, beira de via), que o índice do INPE não cobre. O total do Sisgeo parece baixo para o período e deve ser conferido com o painel do EMG.", ST['J']))

    S.append(P('8. Método e limitações', ST['H']))
    S.append(P('<b>Nível do quartel:</b> classe do Risco de Fogo previsto do INPE (Programa Queimadas, modelo 2.2): mínimo abaixo de 0,15; baixo até 0,40; médio até 0,70; alto até 0,95; crítico acima. '
               'Vale o maior valor entre hoje e 11/12 (arquivos de 08/12, 06h31), amostrado num quadrado de cerca de 12 x 12 km em volta do quartel; cidades e água não têm valor. '
               '<b>FMA+</b> (Nunes, Soares e Batista, 2006): soma de 100 dividido pela umidade das 13h nos dias sem chuva forte, multiplicada por e elevado a 0,04 vezes o vento das 13h (m/s); entra como índice complementar. '
               '<b>Índice de calor:</b> equação de Rothfusz (NOAA) com temperatura e umidade de cada hora. <b>Propagação:</b> regra dos 10% do vento, limite superior. '
               '<b>Tempo:</b> modelo Open-Meteo no ponto de cada quartel (31 dias passados e 4 de previsão).', ST['J']))
    S.append(P('<b>Limitações.</b> O INPE pesa a chuva de meses e o tipo de vegetação; o tempo dos próximos dias pesa a umidade de agora. Por isso os dois podem divergir, como nesta edição. '
               'Chuva, umidade e vento vêm de modelo, não de estação, e os dias sem chuva do modelo podem diferir dos do INPE. A atribuição das ocorrências ao quartel é pela distância, não pela área de atuação. '
               'Em dezembro há poucas ocorrências para validar o modelo; a validação plena exige a estação seca (julho a outubro). Conferência: os valores diários de um quartel foram recalculados à parte a partir dos dados horários.', ST['S']))
    S.append(P(f"<b>Fontes:</b> {META_I['fonte']}; focos de calor do INPE, arquivos diários e mensais (consulta de {HIST['consulta']}); Open-Meteo (consulta de 08/12 às {int(TS_OM[11:13]) - 3:02d}h{TS_OM[14:16]}); "
               f"Sisgeo, consulta de fogo em vegetação de {META_S['consulta']} (USO INTERNO); quartéis: cadastro de Unidades Operacionais do Sisgeo.", ST['S']))
    return S

def build(path):
    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=25 * mm, bottomMargin=14 * mm,
                            title=f'CBMERJ · Relatório de Risco de Incêndio Florestal nº {NUM}', author='CBMERJ · EMG · BM/4')
    doc.build(montar(), onFirstPage=hdr, onLaterPages=hdr); return doc.page
PAG[0] = build('/tmp/rif2_teste.pdf'); n = build(OUT)
print('ok páginas', n, cnt, [q['u']['d'] for q in AC])

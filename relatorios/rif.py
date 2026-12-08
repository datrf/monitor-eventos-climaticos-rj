"""Relatório de Risco de Incêndio Florestal (visão CBMERJ) · 2 páginas
Junta três fontes por quartel (hoje + 3 dias):
  1. Risco de Fogo previsto do INPE (Programa Queimadas, RF.PREV.T0 a T3), amostrado em volta do quartel;
  2. Fórmula de Monte Alegre alterada (FMA+, Nunes, Soares e Batista, 2006), calculada com umidade e vento
     das 13h e chuva diária do Open-Meteo (45 dias de histórico + 4 de previsão);
  3. Ocorrências de fogo em vegetação no Sisgeo (90, 30 e 14 dias), atribuídas ao quartel mais próximo.
Os arquivos de entrada ficam fora do repositório (pasta MEC_FOGO). Uso:
  MEC_DATA=data.json MEC_FOGO=pasta python3 rif.py NUM "EMISSAO" SAIDA.pdf
"""
import json, os, sys, math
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
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Image, Spacer, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import painel

NUM, EMIT, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(os.environ.get('MEC_DATA', 'data.json'))); U = D['obm']['u']
DIR = os.environ['MEC_FOGO']; META_S = json.load(open(os.path.join(DIR, 'sisgeo_fv_meta.json'))); META_I = json.load(open(os.path.join(DIR, 'inpe_meta.json')))
FD = '/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DV', FD + 'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('DVB', FD + 'DejaVuSans-Bold.ttf'))
plt.rcParams['font.family'] = 'DejaVu Sans'
DIAS = ['05/12', '06/12', '07/12', '08/12', '09/12', '10/12', '11/12']  # posições 3 a 6 = hoje + 3 dias
HOJE = 3

def fcls(v): return 'nulo' if v <= 3.0 else 'pequeno' if v <= 8.0 else 'médio' if v <= 14.0 else 'alto' if v <= 24.0 else 'muito alto'
def rcls(v): return 'mínimo' if v < 0.15 else 'baixo' if v < 0.40 else 'médio' if v < 0.70 else 'alto' if v < 0.95 else 'crítico'
def fm(x, n=1): return f'{x:.{n}f}'.replace('.', ',')

# ---------- entradas ----------
F = {}
for l in open(os.path.join(DIR, 'fma_quarteis.txt')):
    p = l.strip().split('|'); i = int(p[0])
    F[i] = dict(fma=[float(x) for x in p[1].split(',')], rh=[int(x) for x in p[2].split(',')], w=[int(x) for x in p[3].split(',')],
                pr=[float(x) for x in p[4].split(',')], t=[int(x) for x in p[5].split(',')], dsr=int(p[6]), p30=int(p[7]))
R = {}
for tk in open(os.path.join(DIR, 'inpe_rf.txt')).read().split():
    k, v = tk.split(':'); a = [int(x) for x in v.split('.')]; R[int(k)] = dict(hoje=a[0] / 100, max=a[1] / 100, pix=a[2] / 100)
O = {}
for tk in open(os.path.join(DIR, 'sisgeo_fv_por_quartel.txt')).read().split():
    a = [int(x) for x in tk.split('.')]; O[a[0]] = dict(n90=a[1], n30=a[2], n14=a[3], desp=a[4])

# ---------- nível por quartel ----------
# ALTO: INPE alto ou crítico (>= 0,70) com FMA+ médio ou mais (> 8,0), ou FMA+ alto (> 14,0).
# MODERADO: INPE alto ou crítico sozinho, INPE médio (0,40 a 0,70) com FMA+ pequeno ou mais (> 3,0), ou FMA+ médio.
# BAIXO: o resto. Pontos só para ordenar (não aparecem): INPE x 100 + FMA+ x 3 + ocorrências em 30 dias x 2.
Q = []
for i, u in enumerate(U):
    if u.get('esp') or i not in F: continue
    f = F[i]; r = R[i]; o = O.get(i, dict(n90=0, n30=0, n14=0, desp=0))
    fut = f['fma'][HOJE:]; fx = max(fut); fxd = DIAS[HOJE + fut.index(fx)]
    rx = r['max']
    if (rx >= 0.70 and fx > 8.0) or fx > 14.0: nv = 3
    elif rx >= 0.70 or (rx >= 0.40 and fx > 3.0) or fx > 8.0: nv = 2
    else: nv = 1
    Q.append(dict(u=u, i=i, nv=nv, pts=rx * 100 + fx * 3 + o['n30'] * 2, rh=r['hoje'], rx=rx, fh=f['fma'][HOJE], fx=fx, fxd=fxd, fma=f['fma'],
                  urmin=min(f['rh'][HOJE:]), tmax=max(f['t'][HOJE:]), wmax=max(f['w'][HOJE:]), pr4=sum(f['pr'][HOJE:]), p30=f['p30'], **o))
Q.sort(key=lambda q: -q['pts'])
NV = {3: 'ALTO', 2: 'MODERADO', 1: 'BAIXO'}
COR = {3: '#d9480f', 2: '#f0b400', 1: '#2b8a3e'}
cnt = {k: sum(1 for q in Q if q['nv'] == k) for k in (3, 2, 1)}
ALTO = [q for q in Q if q['nv'] == 3]; MOD = [q for q in Q if q['nv'] == 2]

# ---------- mapa ----------
def mapa(path):
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    for f in D['mun']['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for pl in polys: ax.add_patch(MPoly(pl[0], closed=True, fc='#f1f3f5', ec='#ced4da', lw=.35))
    for q in sorted(Q, key=lambda q: q['nv']):
        ms = 4.5 if q['nv'] == 1 else 7.5
        ax.plot(q['u']['lo'], q['u']['la'], 'o', ms=ms, mfc=COR[q['nv']], mec='white', mew=.8, zorder=4 + q['nv'])
    for q in ALTO + MOD[:4]:
        ax.annotate(q['u']['d'].split(' ', 2)[-1], (q['u']['lo'], q['u']['la']), xytext=(5, 3), textcoords='offset points', fontsize=6.2, zorder=9,
                    bbox=dict(boxstyle='round,pad=.12', fc='white', ec='none', alpha=.8))
    ax.set_xlim(-44.9, -40.9); ax.set_ylim(-23.4, -20.75); ax.set_aspect(1 / math.cos(math.radians(22))); ax.axis('off')
    h = [Line2D([], [], marker='o', ls='', mfc=COR[k], mec='w', ms=7, label=f'{NV[k].lower()} ({cnt[k]})') for k in (3, 2, 1)]
    ax.legend(handles=h, loc='lower right', fontsize=7, framealpha=.95, title='Quartel: risco de incêndio em vegetação', title_fontsize=7.2)
    plt.tight_layout(pad=.2); plt.savefig(path, dpi=200); plt.close()

# ---------- PDF ----------
W = A4[0] - 24 * mm
ST = dict(B=ParagraphStyle('b', fontName='DV', fontSize=8.4, leading=10.8, alignment=TA_JUSTIFY),
          S=ParagraphStyle('s', fontName='DV', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#495057'), alignment=TA_JUSTIFY),
          K=ParagraphStyle('k', fontName='DV', fontSize=6.8, leading=8.5, textColor=colors.HexColor('#495057'), alignment=TA_CENTER),
          J=ParagraphStyle('j', fontName='DV', fontSize=7.4, leading=8.9, alignment=TA_JUSTIFY),
          H=ParagraphStyle('h', fontName='DVB', fontSize=10.3, leading=12.8, spaceBefore=5, spaceAfter=3, textColor=colors.HexColor('#1b2430')),
          T=ParagraphStyle('t', fontName='DVB', fontSize=7, leading=8.4, textColor=colors.white, alignment=TA_CENTER),
          C=ParagraphStyle('c', fontName='DV', fontSize=7.2, leading=8.7, alignment=TA_CENTER),
          CB=ParagraphStyle('cb', fontName='DVB', fontSize=7.2, leading=8.7, alignment=TA_CENTER))
P = Paragraph
def hdr(c, d):
    w, h = A4
    c.setFillColor(colors.HexColor('#1b2430')); c.rect(0, h - 20 * mm, w, 20 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor('#d9480f')); c.rect(0, h - 21.2 * mm, w, 1.2 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont('DVB', 12); c.drawString(12 * mm, h - 9 * mm, 'CBMERJ · RELATÓRIO DE RISCO DE INCÊNDIO FLORESTAL')
    c.setFont('DV', 8); c.drawString(12 * mm, h - 14.5 * mm, f'Nº {NUM} · emitido em {EMIT} · hoje (08/12) e próximos 3 dias · visão operacional do CBMERJ')
    c.setFont('DVB', 8); c.drawRightString(w - 12 * mm, h - 9 * mm, 'EMG · BM/4 · USO INTERNO')
    c.setFont('DV', 6.5); c.setFillColor(colors.HexColor('#868e96'))
    c.drawString(12 * mm, 8 * mm, 'Apoio à decisão. Índices de risco e previsão de modelo; não substitui os avisos do INMET, do INPE e da Defesa Civil.')
    c.drawRightString(w - 12 * mm, 8 * mm, f'Página {d.page} de 2')
    painel.rodape(c, 12 * mm, 4.5 * mm, w)
def kpi(v, l, cor): return [P(f'<font size=15 color="{cor}"><b>{v}</b></font>', ST['C']), P(l, ST['K'])]
def tab(rows, cw, st=()):
    t = Table(rows, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b2430')), ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#dee2e6')),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'), ('TOPPADDING', (0, 0), (-1, -1), 1.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5),
                           ('LEFTPADDING', (0, 0), (-1, -1), 2.5), ('RIGHTPADDING', (0, 0), (-1, -1), 2.5)] + list(st)))
    return t
def nome(q): return q['u']['d']

S = []
n30 = sum(q['n30'] for q in Q); n7 = len(META_S['ultimos7d'])
topf = max(Q, key=lambda q: q['fx']); crit = [q for q in Q if q['rx'] >= 0.95]
k = [kpi(f"{cnt[3]} · {cnt[2]}", 'quartéis em risco alto · moderado (de 109)', COR[3]),
     kpi(f"{len([q for q in Q if q['rx'] >= 0.70])}", f"quartéis com risco do INPE alto ou crítico ({len(crit)} crítico)", COR[3]),
     kpi(fm(topf['fx']), f"maior FMA+ até 11/12 ({fcls(topf['fx'])}): {topf['u']['d'].split(' ', 2)[-1]}, {topf['fxd']}", COR[2] if topf['fx'] > 8 else COR[1]),
     kpi(f"{META_I['focos48h']} · {n7}", 'focos de calor do INPE em 48 h · ocorrências no Sisgeo em 7 dias', COR[1])]
t = Table([[x[0] for x in k], [x[1] for x in k]], colWidths=[W / 4] * 4)
t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#f8f9fa')), ('LINEAFTER', (0, 0), (-2, -1), 1.5, colors.white),
                       ('LINEABOVE', (0, 0), (1, 0), 3, colors.HexColor(COR[3])), ('LINEABOVE', (2, 0), (2, 0), 3, colors.HexColor(COR[2] if topf['fx'] > 8 else COR[1])),
                       ('LINEABOVE', (3, 0), (3, 0), 3, colors.HexColor(COR[1])), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('BOTTOMPADDING', (0, -1), (-1, -1), 4)]))
S.append(t); S.append(Spacer(1, 3)); S.append(painel.caixa(ST['J'], W))

regs = sorted({q['u']['cba'] for q in ALTO + MOD})
sit = (f"<b>Situação:</b> estação chuvosa, com risco baixo em {cnt[1]} dos 109 quartéis. O risco se concentra no <b>Norte e no Noroeste Fluminense "
       f"({', '.join(regs)})</b>: o INPE dá risco alto ou crítico nessa área, onde choveu menos nos últimos 30 dias (95 a 131 mm na baixada de Campos, "
       f"contra 290 a 450 mm na Serrana) e a temperatura chega a 30-33 °C. O índice local (FMA+) fica de nulo a médio, porque choveu nos últimos dias, "
       f"e sobe até 11/12 na baixada de Campos. A demanda real está baixa: {n30} ocorrências de fogo em vegetação no estado em 30 dias, {n7} nos últimos 7, e nenhum foco de calor do INPE em 48 h.")
S.append(Spacer(1, 3)); S.append(P(sit, ST['B']))

S.append(P('1. Onde está o risco', ST['H']))
mapa('/tmp/rif_mapa.png'); S.append(Image('/tmp/rif_mapa.png', width=W * 0.84, height=W * 0.84 * 3.9 / 8.2))

S.append(P('2. Quartéis em risco alto e moderado', ST['H']))
hd = ['Quartel', 'CBA', 'Risco INPE\nhoje → máx.', 'FMA+\nhoje → máx. (dia)', 'UR mín.\n13h', 'T máx.', 'Chuva prev.\n08 a 11/12', 'Fogo em veg.\n30 d · 90 d', 'Nível']
rows = [[P(h.replace('\n', '<br/>'), ST['T']) for h in hd]]; st = []
for j, q in enumerate(ALTO + MOD, 1):
    rows.append([P(nome(q), ST['C']), q['u']['cba'], P(f"{fm(q['rh'], 2)} → <b>{fm(q['rx'], 2)}</b><br/>{rcls(q['rx'])}", ST['C']),
                 P(f"{fm(q['fh'])} → <b>{fm(q['fx'])}</b> ({q['fxd'][:2]})<br/>{fcls(q['fx'])}", ST['C']), f"{q['urmin']}%", f"{q['tmax']} °C", f"{fm(q['pr4'], 0)} mm",
                 f"{q['n30']} · {q['n90']}", P(f"<b>{NV[q['nv']]}</b>", ST['CB'])])
    st += [('BACKGROUND', (8, j), (8, j), colors.HexColor('#ffd8a8' if q['nv'] == 3 else '#fff3bf'))]
S.append(tab(rows, [46 * mm, 13 * mm, 22 * mm, 26 * mm, 13 * mm, 12 * mm, 16 * mm, 17 * mm, W - 165 * mm], st))
S.append(P('Ordem: do maior para o menor risco combinado. Risco INPE: mediana dos pixels válidos num quadrado de cerca de 12 x 12 km em volta do quartel (área urbana e água não têm valor). '
           'FMA+: índice no ponto do quartel. UR, temperatura e chuva: modelo Open-Meteo de hoje a 11/12. Fogo em vegetação: ocorrências do Sisgeo atribuídas ao quartel mais próximo.', ST['S']))

# ---------- página 2 ----------
S.append(P('3. Tendência do índice local (FMA+) por CBA', ST['H']))
cbas = sorted({q['u']['cba'] for q in Q}, key=lambda c: ['CBA I', 'CBA II', 'CBA III', 'CBA IV', 'CBA V', 'CBA VI', 'CBA VII', 'CBA IX', 'CBA VIII', 'CBA X'].index(c) if c in ['CBA I', 'CBA II', 'CBA III', 'CBA IV', 'CBA V', 'CBA VI', 'CBA VII', 'CBA IX', 'CBA VIII', 'CBA X'] else 99)
def fcol(v): return '#d3f9d8' if v <= 3 else '#fff3bf' if v <= 8 else '#ffd8a8' if v <= 14 else '#ffc9c9'
rows = [[P(h, ST['T']) for h in ['CBA', 'Quartéis', 'Alto · mod.', 'Maior risco INPE', '08/12', '09/12', '10/12', '11/12', 'Fogo em veg. 30 d', 'Quartel de maior risco']]]; st = []
for j, c in enumerate(cbas, 1):
    qs = [q for q in Q if q['u']['cba'] == c]
    mx = [max(q['fma'][d] for q in qs) for d in range(HOJE, HOJE + 4)]
    rr = max(q['rx'] for q in qs); top = max(qs, key=lambda q: q['pts'])
    rows.append([c, str(len(qs)), f"{sum(q['nv'] == 3 for q in qs)} · {sum(q['nv'] == 2 for q in qs)}", P(f"{fm(rr, 2)} ({rcls(rr)})", ST['C'])] + [fm(v) for v in mx] +
                [str(sum(q['n30'] for q in qs)), P(nome(top), ST['C'])])
    st += [('BACKGROUND', (4 + d, j), (4 + d, j), colors.HexColor(fcol(v))) for d, v in enumerate(mx)]
S.append(tab(rows, [15 * mm, 15 * mm, 16 * mm, 26 * mm, 13 * mm, 13 * mm, 13 * mm, 13 * mm, 19 * mm, W - 143 * mm], st))
S.append(P('Maior FMA+ entre os quartéis de cada CBA, por dia (verde: nulo; amarelo: pequeno; laranja: médio; vermelho: alto ou muito alto). Hoje e os dias seguintes usam a previsão do modelo.', ST['S']))

S.append(P('4. O que fazer', ST['H']))
nomes_a = '; '.join(f"{nome(q)} ({q['u']['cba']})" for q in ALTO)
dec = [['1', f'Atenção a incêndio em vegetação nos quartéis em risco alto: {nomes_a}. Viatura de combate a incêndio florestal pronta e abafadores conferidos.', 'Cmts dos CBA IV e V', 'Hoje'],
       ['2', 'Nos quartéis em risco moderado (Noroeste, Carapebus, Conceição de Macabu e São Francisco de Itabapoana), manter a rotina: a chuva prevista de 12 a 34 mm até 11/12 deve baixar o risco do INPE.', 'Cmts dos CBA IV e V', 'Até 11/12'],
       ['3', 'Registrar no Sisgeo o subtipo correto (mata, encosta, beira de via, terreno baldio) e as coordenadas: o dado alimenta a validação deste modelo.', 'Todos os CBA', 'Contínuo'],
       ['4', 'Reavaliar se o INPE detectar 3 ou mais focos de calor na área de um quartel em 24 h, ou se o FMA+ passar de 14 (alto).', 'EMG · BM/4', 'Diário']]
rows = [[P(h, ST['T']) for h in ['Nº', 'Ação', 'Quem decide', 'Prazo']]] + [[a, P(b, ST['J']), P(c, ST['C']), d] for a, b, c, d in dec]
S.append(tab(rows, [8 * mm, W - 68 * mm, 36 * mm, 24 * mm]))

S.append(P('5. Validação com as ocorrências reais (Sisgeo)', ST['H']))
m = META_S['por_mes']; sb = META_S['subtipo90']
S.append(P(f"Fogo em vegetação de {META_S['periodo'].replace(' a ', ' a ')}: <b>{META_S['total']}</b> ocorrências, {META_S['com_despacho']} com viatura despachada. Por mês: "
           + '; '.join(f'{k} {v}' for k, v in m.items()) + '. Por subtipo: ' + '; '.join(f'{k} {v}' for k, v in sb.items()) + '. '
           f"Nos últimos 7 dias: {n7} ocorrências, 5 delas na capital (Méier, Jacarepaguá, Recreio), 1 em Maricá e 1 em Itaperuna. "
           f"Nos quartéis em risco alto, foram {sum(q['n30'] for q in ALTO)} ocorrências em 30 dias e {sum(q['n90'] for q in ALTO)} em 90. "
           "A maior parte da demanda de 90 dias é urbana (terreno baldio e beira de via), que o índice do INPE não cobre: ele mede o risco da vegetação e deixa as cidades sem valor. "
           "Por isso o modelo deve ser lido junto com o histórico de cada quartel, e não sozinho.", ST['B']))

S.append(P('6. Como o risco é calculado', ST['H']))
S.append(P('<b>Risco de Fogo do INPE</b> (0 a 1; mínimo abaixo de 0,15, baixo até 0,40, médio até 0,70, alto até 0,95, crítico acima): índice oficial do Programa Queimadas, '
           'calculado pelos dias sem chuva, tipo de vegetação, temperatura, umidade e focos. Usado aqui o previsto para hoje e os 3 dias seguintes (arquivos de 08/12, 06h31). '
           '<b>FMA+</b> (Fórmula de Monte Alegre alterada): soma de 100 dividido pela umidade relativa das 13h em cada dia sem chuva, multiplicada por e elevado a 0,04 vezes o vento das 13h (m/s). '
           'A chuva do dia corta a soma: 2,5 a 4,9 mm tira 30%; 5 a 9,9 mm tira 60%; 10 a 12,9 mm tira 80%; acima de 12,9 mm zera. Classes: nulo até 3,0; pequeno até 8,0; '
           'médio até 14,0; alto até 24,0; muito alto acima. Dados de umidade, vento e chuva: modelo Open-Meteo no ponto de cada quartel. '
           '<b>Nível do quartel</b>: alto quando o INPE está alto ou crítico e o FMA+ está médio ou acima, ou quando o FMA+ está alto; moderado quando só o INPE está alto ou crítico, '
           'ou o INPE está médio com FMA+ pequeno ou acima, ou o FMA+ está médio; baixo nos demais.', ST['J']))
S.append(P('<b>Limitações.</b> Os dois índices divergem nesta edição: o INPE pesa a chuva dos últimos meses e o tipo de vegetação (pasto e restinga no Norte), o FMA+ reage à chuva dos últimos dias. '
           'Umidade, vento e chuva vêm de modelo, não de estação. O FMA+ foi calibrado no Paraná e é usado no Sudeste sem ajuste local. A atribuição das ocorrências ao quartel é pela distância, '
           'não pela área oficial de atuação. Em dezembro, estação chuvosa, o número de ocorrências é baixo para validar o modelo; a validação plena exige a estação seca (julho a outubro). '
           'Conferência: o FMA+ de um quartel (São João da Barra) foi recalculado à parte com os dados brutos e deu o mesmo resultado.', ST['S']))
S.append(P(f"<b>Fontes:</b> {META_I['fonte']}; focos de calor do INPE (todos os satélites) na rodada do monitor de {D['gerado_txt']}; Open-Meteo (consulta de 08/12, 08h45); "
           f"Sisgeo, consulta de fogo em vegetação de {META_S['consulta']} (USO INTERNO); quartéis: cadastro de Unidades Operacionais do Sisgeo.", ST['S']))

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm, topMargin=25 * mm, bottomMargin=14 * mm,
                        title=f'CBMERJ · Relatório de Risco de Incêndio Florestal nº {NUM}', author='CBMERJ · EMG · BM/4')
doc.build(S, onFirstPage=hdr, onLaterPages=hdr)
print('ok', cnt, [nome(q) for q in ALTO])

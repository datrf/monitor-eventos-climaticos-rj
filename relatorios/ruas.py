"""Seção 'Alagamentos e queimadas nas ruas' dos relatórios (USO INTERNO).

Lê um CSV exportado do Sisgeo (tipos Inundação/Alagamento e Fogo em Vegetação), com uma linha por ocorrência:
  ocorrencia;tipo(I|F);subtipo;criacao(dd/mm HH:MM);despacho(HH:MM);chegada(HH:MM);unidade;endereco;lat;lon;situacao
Conta só as ocorrências com viatura despachada (critério dos levantamentos do CBMERJ).
Nunca leva nome, telefone ou documento de solicitante: o CSV não tem esses campos.

Uso:  from ruas import flow;  S += flow(P, styles, W, csv, periodo, consulta, curto=False)
"""
import json, os, re, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
from matplotlib.lines import Line2D
import shapely.geometry as sg
from reportlab.platypus import Table, TableStyle, Image, KeepTogether, Spacer, Paragraph
from reportlab.lib import colors
from reportlab.lib.units import mm

AZ = '#1971c2'; LJ = '#d9480f'
TIPO = {'I': 'Alagamento', 'F': 'Fogo em vegetação'}

def _mun_index(D):
    out = []
    for f in D['mun']['features']:
        out.append((f['properties']['n'], sg.shape(f['geometry'])))
    return out

def _mun(idx, la, lo):
    p = sg.Point(lo, la)
    for n, g in idx:
        if g.contains(p): return n
    n, g = min(idx, key=lambda x: x[1].distance(p))
    return n if g.distance(p) < 0.02 else 'fora do RJ'

def _local(end):
    e = re.sub(r'\s+,', ',', re.sub(r'\s+', ' ', end)).strip(' ,-')
    e = re.split(r' - |, [A-ZÁÉÍÓÚÂÊÔÃÕÇ ]+ - RJ', e)[0]
    return e.title().replace(' S/N', '').replace(' Sn', '')

def ler(csv, D):
    idx = _mun_index(D); R = []
    for l in open(csv, encoding='utf-8').read().strip().split('\n'):
        c = l.split(';')
        if len(c) < 11: continue
        la, lo = float(c[8]), float(c[9])
        R.append(dict(o=c[0], t=c[1], sub=c[2], cr=c[3], desp=c[4], ch=c[5], un=c[6], loc=_local(c[7]),
                      la=la, lo=lo, sit=c[10], mun=_mun(idx, la, lo)))
    R.sort(key=lambda x: (x['cr'][3:5], x['cr'][:2], x['cr'][6:]), reverse=True)
    return R

def mapa(R, D, out):
    fig, ax = plt.subplots(figsize=(9, 4.9))
    for f in D['mun']['features']:
        g = f['geometry']; polys = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]
        for p in polys: ax.add_patch(MP(p[0], closed=True, fc='#efece6', ec='#b9b3a8', lw=.4, zorder=1))
    for r in R:
        if not r['desp']: continue
        if r['t'] == 'I': ax.scatter(r['lo'], r['la'], s=60, marker='o', c=AZ, edgecolors='white', linewidths=1, zorder=5)
        else: ax.scatter(r['lo'], r['la'], s=75, marker='^', c=LJ, edgecolors='white', linewidths=1, zorder=5)
    seen = set()
    for r in R:
        if r['desp'] and r['mun'] not in seen:
            seen.add(r['mun']); ax.annotate(r['mun'], (r['lo'], r['la']), xytext=(7, 5), textcoords='offset points', fontsize=8, color='#222', zorder=6)
    ax.set_xlim(-44.95, -40.9); ax.set_ylim(-23.4, -20.7); ax.set_aspect(1 / 0.92); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_color('#999')
    ax.legend(handles=[Line2D([], [], marker='o', ls='', mfc=AZ, mec='white', ms=8, label='Alagamento'),
                       Line2D([], [], marker='^', ls='', mfc=LJ, mec='white', ms=9, label='Fogo em vegetação')],
              loc='lower right', fontsize=8, frameon=True)
    plt.tight_layout(); plt.savefig(out, dpi=170); plt.close()

def _tab(rows, widths, TH, TC, head=colors.HexColor('#14202b')):
    t = Table([[Paragraph(str(x), TH) for x in rows[0]]] + [[Paragraph(str(x), TC) for x in r] for r in rows[1:]],
              colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), head), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                           ('GRID', (0, 0), (-1, -1), .3, colors.HexColor('#d8d3ca')),
                           ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f1ec')]),
                           ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3)]))
    return t

def flow(P, st, W, csv, periodo, consulta, titulo='Alagamentos e queimadas nas ruas', curto=False, D=None, png='ruas_map.png'):
    """st: dict com B, SM, H1, TH, TC. Devolve a lista de flowables da seção."""
    D = D or json.load(open('/home/claude/site/data.json'))
    R = ler(csv, D); OK = [r for r in R if r['desp']]; SD = [r for r in R if not r['desp']]
    A = [r for r in OK if r['t'] == 'I']; F = [r for r in OK if r['t'] == 'F']
    mA = sorted({r['mun'] for r in A}); mF = sorted({r['mun'] for r in F})
    n = lambda k, s, p: f'{k} {s if k == 1 else p}'
    resumo = (f'De {periodo}: {n(len(OK), "ocorrência", "ocorrências")} com viatura despachada. '
              f'{n(len(A), "alagamento", "alagamentos")} em {n(len(mA), "município", "municípios")}'
              + (f' ({", ".join(mA)})' if mA else '') + '. '
              f'{n(len(F), "fogo", "fogos")} em vegetação em {n(len(mF), "município", "municípios")}'
              + (f' ({", ".join(mF)})' if mF else '') + '.'
              + (f' {n(len(SD), "registro", "registros")} sem despacho de viatura não {"entra" if len(SD) == 1 else "entram"} na contagem.' if SD else ''))
    S = [Paragraph(titulo, st['H1']), P(resumo, st['B'])]
    # por município
    M = {}
    for r in OK:
        m = M.setdefault(r['mun'], [0, 0, ''])
        m[0 if r['t'] == 'I' else 1] += 1
        if not m[2]: m[2] = r['cr'].replace(' ', ', ').replace(':', 'h')
    rows = [['Município', 'Alagamentos', 'Fogo em vegetação', 'Último registro']] + \
           [[k, v[0] or '-', v[1] or '-', v[2]] for k, v in sorted(M.items(), key=lambda x: (-sum(x[1][:2]), x[0]))]
    if len(rows) > 1: S.append(_tab(rows, [W * .40, W * .18, W * .20, W * .22], st['TH'], st['TC']))
    if not curto and OK:
        S.append(Spacer(1, 4))
        det = [['Data e hora', 'Município', 'Local', 'Tipo', 'Quartel', 'Chegada']]
        for r in OK:
            det.append([r['cr'].replace(':', 'h'), r['mun'], r['loc'], TIPO[r['t']], r['un'], (r['ch'] or '-').replace(':', 'h')])
        S.append(_tab(det, [W * .13, W * .15, W * .33, W * .14, W * .15, W * .10], st['TH'], st['TC']))
        mapa(R, D, png)
        S.append(KeepTogether([Spacer(1, 4), Image(png, width=W, height=W * 4.9 / 9)]))
    foc = ''
    if D.get('focos') and D['focos'].get('f') is not None:
        foc = f' Focos de calor por satélite (INPE, 48 h): {len(D["focos"]["f"])}; o satélite não capta fogo pequeno em terreno.'
    S.append(P(f'Fonte: Sisgeo (Inundação/Alagamento e Fogo em Vegetação), consulta de {consulta}. Conta só ocorrência com viatura despachada. '
               f'O local é o endereço do evento, sem dados de solicitante.{foc} '
               'Para ver a situação das ruas agora, use o botão "Ruas agora (Waze)" do monitor; os alertas do Waze não entram nesta contagem.', st['SM']))
    return S

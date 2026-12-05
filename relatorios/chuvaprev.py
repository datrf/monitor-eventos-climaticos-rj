"""Seção "Chuva que vem": previsão por área cruzada com o solo encharcado e os avisos do INMET.
Lê só dados públicos do monitor (data.json). Usado pelos relatórios gestor, sintético e analítico."""
import json
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import Table, TableStyle, Image, Spacer

import os
D = json.load(open(os.environ.get('MEC_DATA', '/home/claude/site/data.json')))
F = {p['n']: p for p in D['forecast']['pts']}
LAR_HOJE = set(D.get('inmet_laranja') or [])
# laranja do dia seguinte: lista guardada pelo coletor (inmet_lar_dias); sem ela, usa a lista de hoje
import datetime as _dt
_am = (_dt.datetime.strptime(D['forecast']['ts'][:10], '%d/%m/%Y') + _dt.timedelta(days=1)).strftime('%d/%m')
LAR_AMANHA = set()
for _a in D.get('inmet_lar_dias') or []:
    _k = lambda t: (t[3:5], t[:2])
    if _k(_a['ini']) <= _k(_am) <= _k(_a['fim']): LAR_AMANHA |= set(_a['ms'])
if not D.get('inmet_lar_dias'): LAR_AMANHA = set(LAR_HOJE)
# solo: maior chuva de 72 h medida pelo CEMADEN no município (só estações com leitura de até 2 h)
SOLO = {}
OBS6 = {}  # chuva medida nas últimas 6 h (CEMADEN), entra no nível de risco
for s in D['plu']['st']:
    if s[3] == 'RJ' and s[16] <= 120 and s[13] is not None:
        SOLO[s[2]] = max(SOLO.get(s[2], 0), s[13])
        if s[9] is not None: OBS6[s[2]] = max(OBS6.get(s[2], 0), s[9])

# área -> (ponto de previsão, município do solo/aviso)
AREAS = [
    ('Médio Paraíba', 'Resende', 'Resende'), ('Médio Paraíba', 'Barra Mansa', 'Barra Mansa'),
    ('Centro-Sul', 'Vassouras', 'Vassouras'), ('Centro-Sul', 'Três Rios', 'Três Rios'),
    ('Costa Verde', 'Angra dos Reis', 'Angra dos Reis'), ('Costa Verde', 'Mangaratiba', 'Mangaratiba'), ('Costa Verde', 'Paraty', 'Paraty'),
    ('Serrana', 'Petrópolis', 'Petrópolis'), ('Serrana', 'Teresópolis', 'Teresópolis'), ('Serrana', 'Nova Friburgo', 'Nova Friburgo'),
    ('Baixada e Oeste', 'Itaguaí', 'Itaguaí'), ('Baixada e Oeste', 'Nova Iguaçu', 'Nova Iguaçu'),
    ('Capital', 'Rio de Janeiro (Campo Grande)', 'Rio de Janeiro'), ('Capital', 'Rio de Janeiro (Centro)', 'Rio de Janeiro'),
    ('Leste Metropolitano', 'Guapimirim', 'Guapimirim'), ('Leste Metropolitano', 'Cachoeiras de Macacu', 'Cachoeiras de Macacu'),
    ('Noroeste (Muriaé)', 'Itaperuna', 'Itaperuna'), ('Noroeste (Muriaé)', 'Bom Jesus do Itabapoana', 'Bom Jesus do Itabapoana'),
    ('Cabeceiras em MG', 'Muriaé (MG)', None), ('Cabeceiras em MG', 'Carangola (MG)', None), ('Cabeceiras em MG', 'Cataguases (MG)', None),
    ('Norte', 'Campos dos Goytacazes', 'Campos dos Goytacazes'),
]


def nivel(c36, solo):
    """Regra simples e explícita: chuva prevista de agora até o fim de amanhã e solo de 72 h."""
    if c36 >= 40 or (c36 >= 25 and solo >= 70): return 'Alto'
    if c36 >= 20 or (c36 >= 15 and solo >= 70): return 'Moderado'
    return 'Baixo'


def linhas():
    out = []
    for reg, pt, mun in AREAS:
        p = F.get(pt)
        if not p: continue
        v = p['v']; c36 = v[0] + v[1]; solo = SOLO.get(mun) if mun else None; o6 = OBS6.get(mun, 0) if mun else 0
        av = ('L' if mun in LAR_HOJE else 'A') + '/' + ('L' if mun in LAR_AMANHA else 'A') if mun else '-'
        out.append(dict(reg=reg, pt=pt.replace('Rio de Janeiro ', 'Capital ').replace('(MG)', 'MG'), v=v, tot=p['tot'], c36=c36, solo=solo,
                        av=av, o6=o6, niv=nivel(c36 + o6, solo or 0), mun=mun))
    return out


def _cor(x):
    if x >= 40: return colors.HexColor('#f3b3b3')
    if x >= 25: return colors.HexColor('#f8d9a8')
    if x >= 15: return colors.HexColor('#cfe1f3')
    if x >= 5: return colors.HexColor('#eaf2fa')
    return colors.white


NC = {'Alto': colors.HexColor('#c92a2a'), 'Moderado': colors.HexColor('#e0701f'), 'Baixo': colors.HexColor('#2b8a3e')}


def tabela(P, TH, TC, W, curto=False):
    L = linhas()
    if curto: L = [x for x in L if x['niv'] != 'Baixo' or x['reg'] in ('Capital', 'Cabeceiras em MG')]
    d = D['forecast']['days']
    hd = ['Área', 'Ponto', 'Medida 6 h', d[0].replace('–', '-'), d[1], d[2], d[3], d[4], 'Solo 72 h', 'Aviso hoje/amanhã', 'Nível']
    rows = [[P(h, TH) for h in hd]]; st = []
    for i, x in enumerate(L, 1):
        f = lambda n: f'{n:.0f}'
        rows.append([P(x['reg'], TC), P(x['pt'], TC), P('-' if not x['mun'] else f(x['o6']), TC)] + [P(f(n), TC) for n in x['v']] + [
                    P(('-' if not x['mun'] else 's/d') if x['solo'] is None else f(x['solo']), TC), P(x['av'], TC), P(f"<b>{x['niv']}</b>", TC)])
        st.append(('BACKGROUND', (2, i), (2, i), _cor(x['o6'])))
        for j, n in enumerate(x['v']): st.append(('BACKGROUND', (3 + j, i), (3 + j, i), _cor(n)))
        if x['solo'] and x['solo'] >= 70: st.append(('BACKGROUND', (8, i), (8, i), colors.HexColor('#e9d8c4')))
        st.append(('TEXTCOLOR', (10, i), (10, i), NC[x['niv']]))
    cw = [24 * mm, 27 * mm] + [12 * mm] * 6 + [13 * mm, 15 * mm]; cw.append(W - sum(cw))
    t = Table(rows, colWidths=cw, repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1b2430')), ('GRID', (0, 0), (-1, -1), .35, colors.HexColor('#c9c4bb')),
                           ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('TOPPADDING', (0, 0), (-1, -1), 1.5), ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5)] + st))
    return t


LEG = ('Valores em mm, modelo Open-Meteo de ' + D['forecast']['ts'][11:].replace(':', 'h') + ' de ' + D['forecast']['ts'][:5] + ' (não é previsão oficial). Cores: azul 5 a 25 mm; laranja 25 a 40 mm; vermelho 40 mm ou mais. '
       'Solo 72 h: maior chuva medida pelo CEMADEN no município (destacado com 70 mm ou mais). Aviso INMET: L laranja, A amarelo. '
       'Nível: soma a chuva medida nas últimas 6 h com a prevista de agora até o fim de ' + D['forecast']['days'][1] + '. Alto com 40 mm ou mais, ou 25 mm ou mais sobre solo com 70 mm ou mais; Moderado com 20 mm ou mais, ou 15 mm ou mais sobre solo encharcado. '
       'O modelo suaviza a chuva: pancadas de 30 a 60 mm em 1 h (faixa do aviso laranja) podem acontecer em qualquer ponto da área do aviso.')


def figura(path='prev_vs_solo.png'):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams['font.family'] = 'DejaVu Sans'
    L = [x for x in linhas() if x['solo'] is not None]
    L = sorted(L, key=lambda x: x['c36'] + x['o6'] + 0.4 * x['solo'])
    fig, ax = plt.subplots(figsize=(9, 5.2))
    y = range(len(L))
    ax.barh([i - .2 for i in y], [x['solo'] for x in L], height=.38, color='#b89a74', label='Chuva que já caiu (72 h, CEMADEN)')
    ax.barh([i + .2 for i in y], [x['c36'] + x['o6'] for x in L], height=.38, color=[NC[x['niv']].hexval().replace('0x', '#') for x in L], label='Chuva medida em 6 h + prevista: ' + D['forecast']['days'][0].replace('–', '-').lower() + ' e ' + D['forecast']['days'][1])
    ax.set_yticks(list(y)); ax.set_yticklabels([x['pt'] for x in L], fontsize=8)
    ax.axvline(40, color='#c92a2a', ls='--', lw=.8); ax.text(40.5, len(L) - .7, '40 mm', color='#c92a2a', fontsize=7)
    ax.axvline(70, color='#7a5a32', ls=':', lw=.8); ax.text(70.5, len(L) - .7, 'solo encharcado (70 mm)', color='#7a5a32', fontsize=7)
    for i, x in enumerate(L): ax.text(x['c36'] + x['o6'] + 1, i + .2, f"{x['c36'] + x['o6']:.0f}", va='center', fontsize=6.8)
    ax.set_xlabel('mm'); ax.legend(loc='lower right', fontsize=7.5, framealpha=.95)
    ax.spines[['top', 'right']].set_visible(False); ax.set_ylim(-.7, len(L) - .2)
    plt.tight_layout(); plt.savefig(path, dpi=180); plt.close(); return path


if __name__ == '__main__':
    for x in linhas(): print(x['reg'], x['pt'], [round(n) for n in x['v']], round(x['c36']), x['solo'], x['av'], x['niv'])
    print(figura())

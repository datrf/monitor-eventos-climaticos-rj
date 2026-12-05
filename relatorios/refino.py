"""Agente de refino das ocorrências da operação especial do Sisgeo (ex.: CHUVAS DEZEMBRO 2026).

Só código. Os dados do Sisgeo e a planilha do Gabinete ficam fora do repositório (USO INTERNO).

Entradas (arquivos de texto, um registro por linha, campos separados por "|"):
  vinculadas:   ocorr6|dd/mm HH:MM|T|subtipo|unidade|municipio|lat|lon|vitimas|despacho(0/1)|fim|rel|flags|cena
  naovinc:      ocorr6|dd/mm HH:MM|T|subtipo|unidade|municipio|lat|lon|vitimas|rel|flags
     T: A árvore, D deslizamento/desabamento, I inundação/alagamento, S salvamento, F fogo em via pública,
        V fogo em vegetação, B busca, P apoio operacional, X acidentes diversos, E eventos especiais
     flags (lidas da cena pela extração): ob óbito, fe feridos, so soterramento, da desalojados/desabrigados,
        des deslizamento, arv árvore, agu água; ",dalN"/",dabN" = número de desalojados/desabrigados
  base (opcional): a última planilha tratada pelo Gabinete (.xlsx). Os valores que a equipe validou
        (bairro, vítimas, observação, validação geográfica) prevalecem sobre os do Sisgeo.
  municipios: data.json do monitor (limites municipais) para validar a localização.

Saídas: planilha .xlsx no formato da equipe (+ Pendências, Não vinculadas e Leia-me) e um resumo .json
para os relatórios (ocorrências, vítimas, óbitos, por tipo e por município).

Uso:
  python3 refino.py --vinc V.txt --naovinc N.txt --base gabinete.xlsx --mun data.json \
     --ano 2026 --hoje 05/12/2026 --corte "05/12/2026 07:00" --op "CHUVAS DEZEMBRO 2026" \
     --out Refino.xlsx --resumo resumo.json
"""
import argparse, datetime as dt, json, math, re, unicodedata
from collections import Counter, defaultdict

TIPO = {'A': 'Corte de Árvore', 'D': 'DESLIZAMENTO/DESABAMENTO', 'I': 'Inundação/Alagamento', 'S': 'Salvamento de Pessoa',
        'F': 'Fogo em Via Pública', 'V': 'Fogo em Vegetação', 'B': 'Busca de Pessoas', 'P': 'Apoio Operacional',
        'X': 'Acidentes Diversos', 'E': 'Eventos Especiais'}
CHUVA = set('ADI')            # tipos que, por si, indicam evento de chuva
DUP_M, DUP_H = 300, 2         # duplicada provável: mesmo tipo, até 300 m e até 2 h


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s or '') if unicodedata.category(c) != 'Mn').upper().strip()


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def num(x):
    try: return float(x)
    except Exception: return None


def quando(s, ano):
    d, h = s.split(' ')
    return dt.datetime.strptime(f'{d}/{ano} {h}', '%d/%m/%Y %H:%M')


def ler(path, campos):
    R = []
    for l in open(path, encoding='utf-8').read().strip().split('\n'):
        c = (l.split('|') + [''] * len(campos))[:len(campos)]
        R.append(dict(zip(campos, [x.strip() for x in c])))
    return R


def municipios(path):
    import shapely.geometry as sg
    D = json.load(open(path, encoding='utf-8'))
    M = [(f['properties']['n'], sg.shape(f['geometry'])) for f in D['mun']['features']]
    nome = {sem_acento(n): n for n, _ in M}
    return M, nome, sg


def base_gabinete(path):
    if not path: return {}
    import openpyxl
    ws = openpyxl.load_workbook(path, data_only=True)['Base tratada']
    H = [c.value for c in ws[1]]; B = {}
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r[H.index('Ocorrencia')]: continue
        g = dict(zip(H, r)); B[str(g['Ocorrencia'])[-6:]] = g
    return B


RX = {'ob': r'\b(óbitos?|obitos?|sem vida|cad[áa]ver|falec\w*|morreu|morte)\b', 'fe': r'ferid|lesionad|escoria|fratur|politrauma',
      'so': r'soterrad', 'da': r'desalojad|desabrigad',
      'des': r'desliz|barranco|barreira|\bencostas?\b|desabament|desabou|desmoron|\bcedeu\b', 'arv': r'árvore|arvore|galho|tronco|vegetal|bambu',
      'agu': r'alag|inunda|enchente|transbord'}


def flags_cena(t):
    return {k for k, rx in RX.items() if re.search(rx, t or '', re.I)}


def prep(R, ano, M, nome, sg, B=None):
    for r in R:
        r['o'] = 'C' + str(ano) + '0' + r['o'] if len(r['o']) == 6 else r['o']
        r['t'] = quando(r['dt'], ano)
        r['tipo'] = TIPO.get(r['T'], r['T'])
        r['mun'] = nome.get(sem_acento(r['mun']), r['mun'].title())
        r['la'], r['lo'] = num(r.get('la')), num(r.get('lo'))
        g0 = (B or {}).get(r['o'][-6:])
        if g0 and r['la'] is None and g0.get('Posicao'):
            try: r['la'], r['lo'] = map(float, str(g0['Posicao']).split(','))
            except Exception: pass
        if g0 and r['un'] in ('', '?'): r['un'] = g0.get('Unidade') or r['un']
        fl = r.get('flags', ''); r['fl'] = set(re.split(r'[+,]', fl.split(',')[0])) - {''} if fl else set()
        if r.get('cena'): r['fl'] = (r['fl'] - {'des', 'arv', 'agu'}) | flags_cena(r['cena'])
        m = re.search(r'dal(\d+)', fl); r['dal'] = int(m.group(1)) if m else ''
        m = re.search(r'dab(\d+)', fl); r['dab'] = int(m.group(1)) if m else ''
        r['vit_sis'] = int(num(r.get('vit')) or 0)
        # localização: o ponto cai no município informado?
        r['geo'] = 'sem coordenada'; r['mun_ponto'] = ''
        if r['la'] is not None and r['lo'] is not None:
            p = sg.Point(r['lo'], r['la'])
            dentro = [n for n, g in M if g.contains(p)]
            if not dentro:   # ponto na orla ou na margem: fica com o município mais próximo até ~1 km
                n, g = min(M, key=lambda x: x[1].distance(p))
                dentro = [n] if g.distance(p) < 0.01 else []
            r['mun_ponto'] = dentro[0] if dentro else 'fora do RJ'
            r['geo'] = 'confere' if r['mun_ponto'] == r['mun'] else f'ponto em {r["mun_ponto"]}'
        g = (B or {}).get(r['o'][-6:])
        r['bairro'] = (g or {}).get('Bairro') or 'A Confirmar'
        r['obs'] = (g or {}).get('Observação') or r.get('cena', '')
        r['vit'] = int(num((g or {}).get('VitimaQtd')) or 0) if g else r['vit_sis']
        r['fonte_vit'] = 'planilha do Gabinete (validada)' if g else 'Sisgeo'
        r['valid'] = (g or {}).get('Validação geográfica') or ''
    return R


def pendencias(V, N, B, hoje, op):
    P = []
    add = lambda r, cat, txt, pri='média': P.append(dict(o=r['o'], dt=r['t'].strftime('%d/%m %H:%M'), mun=r['mun'], tipo=r['tipo'], cat=cat, txt=txt, pri=pri))
    V = sorted(V, key=lambda r: r['t'])
    for i, a in enumerate(V):
        for b in V[i + 1:]:
            if (b['t'] - a['t']).total_seconds() > DUP_H * 3600: break
            if a['T'] == b['T'] and a['la'] and b['la'] and km((a['la'], a['lo']), (b['la'], b['lo'])) * 1000 <= DUP_M:
                add(b, 'Duplicada provável', f'Mesmo tipo de {a["o"]}, a {km((a["la"], a["lo"]), (b["la"], b["lo"])) * 1000:.0f} m e {(b["t"] - a["t"]).seconds // 60} min depois. Conferir se é o mesmo evento.', 'alta')
        fl = a['fl']
        if 'ob' in fl: add(a, 'Óbito', 'A cena cita óbito. Confirmar e registrar no relatório.', 'alta')
        if ('fe' in fl or 'so' in fl) and a['vit'] == 0: add(a, 'Vítimas', 'A cena cita ferido ou soterrado, mas o número de vítimas está zerado.', 'alta')
        if 'da' in fl: add(a, 'Desalojados/desabrigados', f'A cena cita desalojados ou desabrigados{" (" + str(a["dal"] or a["dab"]) + ")" if a["dal"] or a["dab"] else ""}. Confirmar o número.', 'alta')
        if a['T'] == 'A' and 'des' in fl and 'arv' not in fl: add(a, 'Tipo a revisar', 'Registrado como queda de árvore, mas a cena descreve deslizamento ou desabamento.')
        if a['T'] == 'D' and 'arv' in fl and 'des' not in fl: add(a, 'Tipo a revisar', 'Registrado como deslizamento, mas a cena descreve só queda de árvore.')
        if a['T'] in 'EPX' and fl & {'arv', 'des', 'agu'}: add(a, 'Tipo a revisar', f'Tipo genérico ({a["tipo"]}); a cena descreve {", ".join(sorted({"arv": "árvore", "des": "deslizamento", "agu": "água"}[k] for k in fl & {"arv", "des", "agu"}))}.', 'baixa')
        if a['geo'].startswith('ponto em'): add(a, 'Localização', f'Município informado {a["mun"]}, mas o ponto cai em {a["mun_ponto"]}. Corrigir município ou coordenada.')
        if a['geo'] == 'sem coordenada': add(a, 'Localização', 'Sem coordenada no Sisgeo.', 'baixa')
        if a['rel'].upper().startswith('N'): add(a, 'Vínculo', 'Vinculada à operação, mas a guarnição marcou "não relacionada a chuva". Confirmar o vínculo.', 'baixa')
        if a['bairro'] == 'A Confirmar': add(a, 'Bairro', 'Bairro não informado.', 'baixa')
    ids = {r['o'][-6:] for r in V}
    for k, g in (B or {}).items():
        if k not in ids:
            P.append(dict(o=str(g['Ocorrencia']), dt=str(g.get('DataCriacao', ''))[:16], mun=g.get('Municipio', ''), tipo=g.get('Tipo', ''), cat='Fora da operação',
                          txt=f'Consta na planilha anterior, mas não está mais vinculada à {op} no Sisgeo. Retirar da contagem ou vincular de novo.', pri='alta'))
    for r in N:
        if 'ob' in r['fl']:
            P.append(dict(o=r['o'], dt=r['t'].strftime('%d/%m %H:%M'), mun=r['mun'], tipo=r['tipo'], cat='Óbito não vinculado',
                          txt='Ocorrência fora da operação cuja cena ou ações citam óbito' + (' e marcada pela guarnição como relacionada a chuva' if r['rel'].upper().startswith('S') else '') + '. Decidir se entra na operação.', pri='alta'))
    ordem = {'alta': 0, 'média': 1, 'baixa': 2, 'decidida': 3}
    return sorted(P, key=lambda p: (ordem[p['pri']], p['cat'], p['dt']))


def prioridade_nv(r, V):
    perto = [v for v in V if v['T'] == r['T'] and v['la'] and r['la'] and abs((v['t'] - r['t']).total_seconds()) <= DUP_H * 3600
             and km((v['la'], v['lo']), (r['la'], r['lo'])) * 1000 <= DUP_M]
    if perto: return 'baixa', f'Parece duplicada de {perto[0]["o"]} (vinculada).'
    rel = r['rel'].upper()
    if 'ob' in r['fl']: return 'alta', 'Cita óbito.'
    if rel.startswith('S') and r['T'] in CHUVA: return 'alta', 'Tipo de chuva e guarnição marcou "relacionada a chuva".'
    if rel.startswith('S'): return 'média', 'Guarnição marcou "relacionada a chuva".'
    if r['T'] in CHUVA and not rel: return 'média', 'Tipo de chuva; campo "relacionada a chuva" em branco.'
    return 'baixa', 'Guarnição marcou "não relacionada a chuva".' if rel.startswith('N') else 'Sem indício claro.'


def planilha(V, N, P, hoje, corte, op, out):
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    NAVY = PatternFill('solid', fgColor='14202B'); SUB = PatternFill('solid', fgColor='E9EEF4')
    W = Font(color='FFFFFF', bold=True); B = Font(bold=True); fino = Side(style='thin', color='D0D7DE')
    def cab(ws, row, vals):
        for j, v in enumerate(vals, 1):
            c = ws.cell(row, j, v); c.fill = NAVY; c.font = W; c.alignment = Alignment(wrap_text=True, vertical='center')
    def larg(ws, ws_w):
        for j, w in enumerate(ws_w, 1): ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = w
    def resumo(ws, R, titulo):
        ws['A1'] = titulo; ws['A1'].font = Font(bold=True, size=13)
        ws['A2'] = f'USO INTERNO · Operação {op} · dados do Sisgeo até {corte}'
        ob = sum(1 for r in R if 'ob' in r['fl'])
        ws['A3'], ws['B3'], ws['D3'], ws['E3'], ws['G3'], ws['H3'] = 'TOTAL DE OCORRÊNCIAS', len(R), 'TOTAL DE VÍTIMAS', sum(r['vit'] for r in R), 'ÓBITOS (a confirmar)', ob
        for c in ('A3', 'D3', 'G3'): ws[c].font = B
        row = 5
        cab(ws, row, ['Tipo', 'Ocorrências', 'Vítimas']); cab_m = ['Município', 'Ocorrências', 'Vítimas']
        for j, v in enumerate(cab_m, 5): c = ws.cell(row, j, v); c.fill = NAVY; c.font = W
        T = defaultdict(lambda: [0, 0]); Mu = defaultdict(lambda: [0, 0])
        for r in R: T[r['tipo']][0] += 1; T[r['tipo']][1] += r['vit']; Mu[r['mun']][0] += 1; Mu[r['mun']][1] += r['vit']
        tl = sorted(T.items(), key=lambda x: -x[1][0]) + [('TOTAL', [len(R), sum(r['vit'] for r in R)])]
        ml = sorted(Mu.items(), key=lambda x: (-x[1][0], x[0])) + [('TOTAL', [len(R), sum(r['vit'] for r in R)])]
        for i, (k, v) in enumerate(tl, row + 1): ws.cell(i, 1, k); ws.cell(i, 2, v[0]); ws.cell(i, 3, v[1])
        for i, (k, v) in enumerate(ml, row + 1): ws.cell(i, 5, k); ws.cell(i, 6, v[0]); ws.cell(i, 7, v[1])
        row = row + max(len(tl), len(ml)) + 2
        cab(ws, row, ['Tipo / subtipo', 'Ocorrências', 'Vítimas'])
        S = defaultdict(lambda: [0, 0])
        for r in R: S[f'{r["tipo"]} / {r["sub"]}'][0] += 1; S[f'{r["tipo"]} / {r["sub"]}'][1] += r['vit']
        for i, (k, v) in enumerate(sorted(S.items(), key=lambda x: -x[1][0]), row + 1): ws.cell(i, 1, k); ws.cell(i, 2, v[0]); ws.cell(i, 3, v[1])
        row = i + 2
        cab(ws, row, ['Município / bairro', 'Ocorrências', 'Vítimas'])
        Bq = defaultdict(lambda: [0, 0])
        for r in R: Bq[f'{r["mun"]} / {r["bairro"]}'][0] += 1; Bq[f'{r["mun"]} / {r["bairro"]}'][1] += r['vit']
        for i, (k, v) in enumerate(sorted(Bq.items(), key=lambda x: (-x[1][0], x[0])), row + 1): ws.cell(i, 1, k); ws.cell(i, 2, v[0]); ws.cell(i, 3, v[1])
        larg(ws, [48, 12, 10, 18, 24, 12, 10, 8])
    def detalhado(ws, R, titulo):
        ws['A1'] = titulo; ws['A1'].font = Font(bold=True, size=13)
        cab(ws, 3, ['Nº ocorrência', 'Data e hora', 'Tipo / Subtipo', 'Bairro', 'Município', 'Vítimas', 'Óbito citado', 'Observações (resumo da ocorrência)'])
        for i, r in enumerate(sorted(R, key=lambda r: r['t'], reverse=True), 4):
            for j, v in enumerate([r['o'], r['t'].strftime('%d/%m/%Y %H:%M'), f'{r["tipo"]} / {r["sub"]}', r['bairro'], r['mun'], r['vit'], 'sim (confirmar)' if 'ob' in r['fl'] else '', r['obs']], 1):
                c = ws.cell(i, j, v); c.alignment = Alignment(wrap_text=True, vertical='top')
        larg(ws, [15, 16, 40, 18, 20, 8, 12, 70]); ws.freeze_panes = 'A4'
    Rh = [r for r in V if r['t'].date() == hoje]
    resumo(wb.create_sheet('Acumulado'), V, f'SisGeO | ACUMULADO · até {corte}')
    resumo(wb.create_sheet(f'Hoje {hoje:%d-%m}'), Rh, f'SisGeO | HOJE {hoje:%d/%m/%Y} · até {corte}')
    detalhado(wb.create_sheet('Detalhado acumulado'), V, 'RELAÇÃO DE OCORRÊNCIAS | DETALHADO ACUMULADO')
    detalhado(wb.create_sheet('Detalhado hoje'), Rh, f'RELAÇÃO DE OCORRÊNCIAS | DETALHADO {hoje:%d/%m}')
    ws = wb.create_sheet('Base tratada')
    H = ['Ocorrencia', 'DataCriacao', 'Unidade', 'Bairro', 'Municipio', 'Posicao', 'Tipo', 'Subtipo', 'VitimaQtd', 'Fonte vítimas', 'Vítimas no Sisgeo',
         'Óbito citado na cena', 'Desalojados (cena)', 'Desabrigados (cena)', 'DataFinalizacao', 'Relacionada a chuva (guarnição)', 'Observação',
         'Validação geográfica', 'Município pelo ponto', 'Mapa para conferência']
    cab(ws, 1, H)
    for i, r in enumerate(sorted(V, key=lambda r: r['t'], reverse=True), 2):
        pos = f'{r["la"]},{r["lo"]}' if r['la'] else ''
        for j, v in enumerate([r['o'], r['t'].strftime('%d/%m/%Y %H:%M'), r['un'], r['bairro'], r['mun'], pos, r['tipo'], r['sub'], r['vit'], r['fonte_vit'], r['vit_sis'],
                               'sim' if 'ob' in r['fl'] else '', r['dal'], r['dab'], r.get('fim', ''), r['rel'], r['obs'], r['valid'] or r['geo'], r['mun_ponto'],
                               f'https://www.google.com/maps?q={pos}' if pos else ''], 1):
            ws.cell(i, j, v)
    larg(ws, [15, 16, 24, 18, 20, 22, 24, 30, 9, 22, 9, 9, 9, 9, 16, 10, 60, 26, 20, 40]); ws.freeze_panes = 'B2'
    ws = wb.create_sheet('Pendências')
    ab = sum(1 for p in P if p['pri'] != 'decidida')
    ws['A1'] = f'PENDÊNCIAS DO REFINO · {ab} abertas e {len(P) - ab} já decididas (o agente não altera o Sisgeo)'; ws['A1'].font = Font(bold=True, size=13)
    cab(ws, 3, ['Prioridade', 'Categoria', 'Nº ocorrência', 'Data e hora', 'Município', 'Tipo', 'O que conferir', 'Decisão da equipe'])
    for i, p in enumerate(P, 4):
        for j, v in enumerate([p['pri'], p['cat'], p['o'], p['dt'], p['mun'], p['tipo'], p['txt'], p.get('dec', '')], 1):
            c = ws.cell(i, j, v); c.alignment = Alignment(wrap_text=True, vertical='top')
            if p['pri'] == 'alta' and j == 1: c.font = Font(bold=True, color='C92A2A')
    larg(ws, [10, 22, 15, 12, 20, 24, 70, 30]); ws.freeze_panes = 'A4'
    ws = wb.create_sheet('Não vinculadas')
    ws['A1'] = f'OCORRÊNCIAS COM INDÍCIO DE CHUVA FORA DA OPERAÇÃO · {len(N)} · para decidir se vinculam'; ws['A1'].font = Font(bold=True, size=13)
    cab(ws, 3, ['Prioridade', 'Motivo', 'Nº ocorrência', 'Data e hora', 'Tipo / Subtipo', 'Unidade', 'Município', 'Vítimas (Sisgeo)', 'Relacionada a chuva (guarnição)', 'Mapa', 'Decisão (vincular / não)'])
    ordem = {'alta': 0, 'média': 1, 'baixa': 2}
    for i, r in enumerate(sorted(N, key=lambda r: (ordem[r['pri']], r['t'])), 4):
        pos = f'{r["la"]},{r["lo"]}' if r['la'] else ''
        for j, v in enumerate([r['pri'], r['motivo'], r['o'], r['t'].strftime('%d/%m/%Y %H:%M'), f'{r["tipo"]} / {r["sub"]}', r['un'], r['mun'], r['vit_sis'], r['rel'],
                               f'https://www.google.com/maps?q={pos}' if pos else '', r.get('dec', '')], 1):
            c = ws.cell(i, j, v); c.alignment = Alignment(wrap_text=True, vertical='top')
    larg(ws, [10, 40, 15, 16, 34, 22, 20, 9, 12, 36, 18]); ws.freeze_panes = 'A4'
    ws = wb.create_sheet('Leia-me')
    for i, t in enumerate([
        f'Refino automático da operação {op} · gerado pelo monitor da BM/4 · USO INTERNO',
        'Fonte: Sisgeo, Painel de Operações Especiais (lista da operação) e Consulta de Ocorrências (detalhes).',
        'Número oficial = ocorrências vinculadas à operação no Sisgeo, desde o início da operação.',
        'Vítimas: valor validado pela equipe na planilha anterior, quando existe; senão, o campo "vítimas" do Sisgeo.',
        'Óbitos: o agente só marca quando a cena ou as ações citam óbito. Todo óbito precisa de confirmação da equipe.',
        f'Duplicada provável: mesmo tipo, até {DUP_M} m e até {DUP_H} h de diferença.',
        'Localização: confere se o ponto do Sisgeo cai no município informado (limites do IBGE).',
        'Não vinculadas: tipos de chuva (árvore, deslizamento, alagamento) ou marcadas pela guarnição como relacionadas a chuva, com viatura despachada.',
        'O agente não altera nada no Sisgeo nem na planilha da equipe: só aponta. A coluna "Decisão" é para a equipe preencher.',
        'Não há nome, telefone ou documento de solicitante nesta planilha.'], 1):
        ws.cell(i, 1, t)
    ws.column_dimensions['A'].width = 120
    wb.move_sheet('Leia-me', offset=-(len(wb.sheetnames) - 1))
    wb.save(out)


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--vinc', required=True); a.add_argument('--naovinc', required=True); a.add_argument('--base')
    a.add_argument('--mun', required=True); a.add_argument('--ano', type=int, required=True)
    a.add_argument('--hoje', required=True); a.add_argument('--corte', required=True); a.add_argument('--op', required=True)
    a.add_argument('--out', required=True); a.add_argument('--resumo', required=True)
    a.add_argument('--decisoes', help='JSON {"C2026...": "decisão tomada"}: a pendência sai da fila e a decisão aparece na planilha')
    x = a.parse_args()
    M, nome, sg = municipios(x.mun); B = base_gabinete(x.base)
    V = prep(ler(x.vinc, ['o', 'dt', 'T', 'sub', 'un', 'mun', 'la', 'lo', 'vit', 'desp', 'fim', 'rel', 'flags', 'cena']), x.ano, M, nome, sg, B)
    N = prep(ler(x.naovinc, ['o', 'dt', 'T', 'sub', 'un', 'mun', 'la', 'lo', 'vit', 'rel', 'flags']), x.ano, M, nome, sg)
    for r in N: r['pri'], r['motivo'] = prioridade_nv(r, V)
    hoje = dt.datetime.strptime(x.hoje, '%d/%m/%Y').date()
    P = pendencias(V, N, B, hoje, x.op)
    DEC = json.load(open(x.decisoes, encoding='utf-8')) if x.decisoes else {}
    for p in P:
        if p['o'] in DEC: p['dec'] = DEC[p['o']]; p['pri'] = 'decidida'
    for r in N: r['dec'] = DEC.get(r['o'], '')
    P = [p for p in P if p['pri'] != 'decidida'] + [p for p in P if p['pri'] == 'decidida']
    planilha(V, N, P, hoje, x.corte, x.op, x.out)
    S = dict(op=x.op, corte=x.corte, ocorrencias=len(V), vitimas=sum(r['vit'] for r in V),
             obitos_citados=sum(1 for r in V if 'ob' in r['fl']),
             por_tipo=Counter(r['tipo'] for r in V).most_common(), vitimas_por_tipo={k: sum(r['vit'] for r in V if r['tipo'] == k) for k in {r['tipo'] for r in V}},
             por_mun=Counter(r['mun'] for r in V).most_common(), vitimas_por_mun={k: sum(r['vit'] for r in V if r['mun'] == k) for k in {r['mun'] for r in V}},
             hoje=dict(data=x.hoje, ocorrencias=sum(1 for r in V if r['t'].date() == hoje), vitimas=sum(r['vit'] for r in V if r['t'].date() == hoje)),
             pendencias=Counter(p['cat'] for p in P if p['pri'] != 'decidida').most_common(), pend_alta=sum(1 for p in P if p['pri'] == 'alta'),
             decididas=sum(1 for p in P if p['pri'] == 'decidida'),
             nao_vinculadas=len(N), nv_prioridade=Counter(r['pri'] for r in N).most_common(),
             ids=[r['o'] for r in V], vit={r['o']: r['vit'] for r in V if r['vit']}, obito={r['o']: 1 for r in V if 'ob' in r['fl']})
    json.dump(S, open(x.resumo, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in S.items() if k != 'ids'}, ensure_ascii=False)[:1500])


if __name__ == '__main__':
    main()

# Seção de impacto possível (pessoas e comunidades) para os relatórios
import json, os
from reportlab.platypus import Table, TableStyle, Paragraph
from reportlab.lib import colors
def _lista_sir(L):
    # Agrupa por município: com mais de 4 sirenes sem comunicação num município, mostra só a contagem.
    from collections import OrderedDict
    G=OrderedDict()
    for x in L: G.setdefault(x[4],[]).append(x[2])
    return '; '.join(f"{len(v)} em {m}, sistema todo" if len(v)>4 else ', '.join(v)+f' ({m})' for m,v in G.items())

def nf(v): return f'{int(round(v)):,}'.replace(',','.')
def impact_flow(P, B, SM, W, head=None, compact=False):
    d=json.load(open(os.environ.get('MEC_DATA','data.json'))); I=d.get('impacto') or {}
    out=[]
    if head: out.append(head)
    ch=I.get('chuva',[])
    t=I.get('tot',{})
    out.append(P(f"Área: raio de 5 km em volta de cada pluviômetro com chuva forte (10 mm em 1 h, 30 mm em 3 h ou 25 mm em 6 h). Conta só os setores censitários classificados como <b>muito alto</b> nos índices do CEPEDEC/SEDEC-RJ, com a população do Censo 2022. É quem mora em área mais crítica, não o número de pessoas atingidas. Total agora: <b>{nf(t.get('expP',0))}</b> pessoas ({nf(t.get('ridP',0))} em deslizamento e {nf(t.get('rinP',0))} em inundação; {t.get('nfcu',0)} comunidades).",SM if compact else B))
    rows=[[P('<b>Área de chuva forte</b>',SM),P('<b>Chuva medida</b>',SM),P('<b>Desliz. MA</b>',SM),P('<b>Inund. MA</b>',SM),P('<b>Até 9 · 70+ · PcD</b>',SM),P('<b>Comunidades</b>',SM)]]
    for z in ch:
        rows.append([P(f"<b>{z['mun']}</b>",SM),P(f"{', '.join(z['est'])}: {z['r1']:.0f} mm/1 h, {z['r3']:.0f} mm/3 h, {z['r6']:.0f} mm/6 h".replace('.',','),SM),
            P(nf(z['ridP']),SM),P(nf(z['rinP']),SM),P(f"{nf(z['c9'])} · {nf(z['i70'])} · {nf(z['pcd'])}",SM),
            P('; '.join(f"{n} ({nf(p)})" for n,p in z['fcu'][:3])+(f' e mais {z["nfcu"]-3}' if z['nfcu']>3 else '') or '—'.replace('—','nenhuma'),SM)])
    tb=Table(rows,colWidths=[W*.15,W*.27,W*.1,W*.1,W*.14,W*.24],repeatRows=1)
    tb.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.HexColor('#c9ced6')),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e9edf2')),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),2),('BOTTOMPADDING',(0,0),(-1,-1),2)]))
    out.append(tb)
    S=(d.get('sirenes') or {}).get('s',[]); nT=[s for s in S if s[5]=='tocando']; nA=[s for s in S if s[5]=='atrasada']
    out.append(P(f"<b>Sirenes ({d['sirenes']['ts'][-5:]}):</b> "+(f"{len(nT)} tocando: "+'; '.join(f'{s[2]} ({s[4]})' for s in nT)+'. ' if nT else 'nenhuma tocando. ')+f"{len(S)-len(nT)-len(nA)} em espera e {len(nA)} sem comunicação recente"+(f" ({_lista_sir(nA)})" if nA else '')+'.',SM if compact else B))
    out.append(P('Fontes: índices RiD e RIN do CEPEDEC/SEDEC-RJ; setores e favelas e comunidades urbanas do IBGE, Censo 2022; sistema estadual de sirenes (CEMADEN-RJ).',SM))
    return out

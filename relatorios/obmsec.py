import json, os
OB=json.load(open(os.environ.get('MEC_DATA','data.json')))['obm']
AU=[u for u in OB['u'] if not u['esp']]
AL=sorted([u for u in AU if u.get('nv')],key=lambda u:(-u['nv'],u['ab']))
WL=sorted([u for u in AU if not u.get('nv') and u.get('w')],key=lambda u:-u['p4'])
ESP=[u for u in OB['u'] if u['esp']]
def grd(u):
    g=u.get('gs')
    if not g: return '<b>'+(u.get('gt') or '—')+'</b>'
    if g.get('sec'): return f"<b>Acionar apoio secundário do {g['cba']}</b><br/>Decisão: CHEMG ou Subchefe Operacional"
    return f"<b>{'GRD adicional' if u.get('grd') else 'GRD'} do {g['de']}</b><br/>{g['cba']} · {g['tt']} por estrada<br/>Partir até {g['partir']}<br/>Decisão: {g['dec']}"
def obm_table(W,P,TC,TH,NAVY,LINE,colors,Table,TableStyle,mm,full=True):
    rows=[[P(h,TH) for h in (['Quartel','Motivo','Alertar até','GRD sugerida (PTO Extremos)'])]]
    sty=[('BACKGROUND',(0,0),(-1,0),NAVY),('GRID',(0,0),(-1,-1),.4,LINE),('VALIGN',(0,0),(-1,-1),'TOP')]
    for i,u in enumerate(AL,1):
        nv='<font color="#c92a2a"><b>Nível 2</b></font>' if u['nv']==2 else '<font color="#9a7200"><b>Nível 1</b></font>'
        rows.append([P(f"{nv} · <b>{u['d']}</b><br/>{u['cba']} · área: {', '.join(u['mu'])}",TC),P((lambda x:x[0].upper()+x[1:])('; '.join(u['cond']))+'.',TC),P(f"<b>{u['ab']}</b>",TC),P(grd(u),TC)])
        if u['nv']==2: sty.append(('BACKGROUND',(0,i),(-1,i),colors.HexColor('#fbe9e9')))
    t=Table(rows,colWidths=[46*mm,W-46*mm-18*mm-48*mm,18*mm,48*mm],repeatRows=1); t.setStyle(TableStyle(sty)); return t

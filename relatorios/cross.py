import json,math,os,datetime as dt
from shapely.geometry import shape,Point
D=json.load(open(os.environ.get('MEC_DATA','data.json')))
mun=[(f['properties']['n'],shape(f['geometry'])) for f in D['mun']['features']]
def munof(la,lo):
    p=Point(lo,la)
    for n,g in mun:
        if g.contains(p): return n
    return min(mun,key=lambda x:x[1].distance(p))[0]
def km(a,b,c,d): return math.hypot((a-c)*111,(b-d)*111*math.cos(math.radians(a)))
ST=[s for s in D['plu']['st'] if s[16]<=120]
EDGES=[0,1,3,6,12,24,48,72,96]
def bins(s):
    v=[0 if x is None else x for x in s[7:15]]
    out=[];prev=0
    for k in range(8):
        out.append((EDGES[k],EDGES[k+1],max(0,v[k]-prev))); prev=max(prev,v[k])
    t0=dt.datetime(REF.year,int(s[15][3:5]),int(s[15][:2]),int(s[15][6:8]),int(s[15][9:11]))
    return t0,out
def rain(s,T,h):
    t0,B=bins(s); tot=0
    for a,b,mm in B:
        s1=t0-dt.timedelta(hours=b); e1=t0-dt.timedelta(hours=a)
        s2=T-dt.timedelta(hours=h); e2=T
        ov=(min(e1,e2)-max(s1,s2)).total_seconds()/3600
        if ov>0: tot+=mm*ov/(b-a)
    return tot
# hora de referência do corte (AAAA-MM-DD HH:MM)
REF=dt.datetime.strptime(os.environ.get('MEC_REF', dt.datetime.now().strftime('%Y-%m-%d %H:%M')),'%Y-%m-%d %H:%M')
res=[]
for l in open(os.environ.get('MEC_OCC','ocorrencias.csv'),encoding='utf-8').read().strip().split('\n'):
    o,la,lo,t,u,tp,sub,d,sit=l.split(';'); la=float(la);lo=float(lo)
    T=dt.datetime.strptime(t,'%Y-%m-%d %H:%M')
    near=sorted(((km(la,lo,s[4],s[5]),s) for s in ST),key=lambda x:x[0])
    w=[x for x in near if x[0]<=8]
    m=munof(la,lo)
    if w:
        r3=max(rain(s,T,3) for _,s in w); r24=max(rain(s,T,24) for _,s in w); r72=max(rain(s,T,72) for _,s in w)
        dn=w[0][0]; nn=w[0][1][1]+' ('+w[0][1][2]+')'
    else: r3=r24=r72=None; dn=near[0][0]; nn=near[0][1][1]
    age=(REF-T).total_seconds()/3600
    coarse=age>21  # janela de 3 h cai em bin de 24 h
    if r3 is None: v='Inconclusivo'; why=f'Sem pluviômetro ativo a menos de 8 km (mais próximo a {dn:.0f} km)'
    elif 'Desliz' in tp and 'Desabamento de edif' not in sub:
        if r72>=40 or r24>=25: v='Compatível'; why=f'{r24:.0f} mm em 24 h e {r72:.0f} mm em 72 h antes da ocorrência'
        else: v='Pouca sustentação'; why=f'{r24:.0f} mm em 24 h e {r72:.0f} mm em 72 h'
    elif 'Desabamento de edif' in sub:
        v='Possível (estrutural)'; why=f'{r24:.0f} mm em 24 h; desabamento pode ter causa estrutural'
    else:
        if coarse:
            if r24>=10: v='Compatível (hora não resolvida)'; why=f'{r24:.0f} mm nas 24 h anteriores; dado horário indisponível para esse período'
            else: v='Pouca sustentação'; why=f'{r24:.1f} mm nas 24 h anteriores'
        else:
            if r3>=5: v='Compatível'; why=f'{r3:.0f} mm nas 3 h anteriores'
            elif r3>=1: v='Fraca (vento provável)'; why=f'{r3:.1f} mm nas 3 h anteriores'
            elif r24>=10: v='Fraca (solo úmido/vento)'; why=f'sem chuva em 3 h; {r24:.0f} mm em 24 h'
            else: v='Sem chuva medida'; why=f'{r3:.1f} mm em 3 h e {r24:.1f} mm em 24 h no entorno'
    res.append(dict(o=o,t=t[8:10]+'/'+t[5:7]+' '+t[11:],m=m,u=u,tp=tp,sub=sub,d=int(d),sit=sit,r3=r3,r24=r24,r72=r72,dn=round(dn,1),nn=nn,v=v,why=why,la=la,lo=lo))
json.dump(res,open('cross.json','w'),ensure_ascii=False,indent=0)
for r in res: print(r['t'],r['m'][:18].ljust(18),r['tp'][:6],r['sub'][:14].ljust(14),r['d'],None if r['r3'] is None else (round(r['r3'],1),round(r['r24'],1),round(r['r72'],1)),r['dn'],r['v'])

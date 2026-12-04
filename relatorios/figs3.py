import json,sys,os,matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP
from matplotlib.lines import Line2D
import shapely.geometry as sg
from classify import vinc
DIA=os.environ.get('MEC_DIA','02/12'); DIA_ANT=os.environ.get('MEC_DIA_ANT','01/12')
D=json.load(open(os.environ.get('MEC_DATA','data.json'))); R=json.load(open('cross2.json'))
R=[x for x in R if x['tp'] in('Corte de','DESLIZAM','Inundaçã') or x['rel']=='SIM']
OVR=json.load(open('ovr.json')) if __import__('os').path.exists('ovr.json') else {}
for x in R: x['v']=OVR.get(x['o'],{}).get('v') or vinc(x)
plt.rcParams['font.family']='DejaVu Sans'
ST=[s for s in D['plu']['st'] if s[16]<=120]
VC={'forte':'#c92a2a','conf':'#e0701f','fraca':'#d4a514','seca':'#a9cbbd','sd':'#dcd8d0'}
def vk(m):
    ss=[s for s in ST if s[2]==m and s[3]=='RJ']
    if not ss: return 'sd'
    h1=max(s[7] or 0 for s in ss); h6=max(s[9] or 0 for s in ss)
    return 'forte' if h1>=10 or h6>=25 else 'conf' if h6>=5 else 'fraca' if h6>=1 else 'seca'
OC={'Compatível':'#7a0000','Compatível (hora não resolvida)':'#7a0000','Possível (estrutural)':'#7a0000','Fraca (vento provável)':'#1f5f99','Fraca (solo úmido/vento)':'#1f5f99','Sem chuva medida':'#1f5f99','Pouca sustentação':'#1f5f99','Inconclusivo':'#666'}
def base(ax,box):
    for f in D['mun']['features']:
        g=f['geometry']; polys=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
        for p in polys: ax.add_patch(MP(p[0],closed=True,fc=VC[vk(f['properties']['n'])],ec='#ffffff',lw=.5,zorder=1))
    for s in D['plu']['st']:
        if s[3]!='RJ': continue
        act=s[16]<=120; mk='s' if s[6]=='R' else 'o'
        ax.scatter(s[5],s[4],s=6 if act else 4,marker=mk,c='#1d1d1d' if act else 'none',edgecolors='#1d1d1d',linewidths=.4,zorder=3,alpha=.7)
    for r in R:
        mk='^' if r['tp']=='DESLIZAM' else 'o'
        ax.scatter(r['lo'],r['la'],s=55 if r['d'] else 35,marker=mk,c='#ffffff' if r['t'].startswith(DIA_ANT) else OC[r['v']],edgecolors=OC[r['v']],linewidths=1.6,zorder=5)
    ax.set_xlim(box[0],box[1]); ax.set_ylim(box[2],box[3]); ax.set_aspect(1/0.92); ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_color('#999')
# simple
fig,ax=plt.subplots(figsize=(10,5.6)); base(ax,(-44.95,-40.9,-23.4,-20.7)); plt.tight_layout(); plt.savefig('map_rj_simple.png',dpi=170); plt.close()
# full with legend
fig,ax=plt.subplots(figsize=(10,6.2)); base(ax,(-44.95,-40.9,-23.4,-20.7))
ax.add_patch(plt.Rectangle((-43.85,-23.1),1.05,0.55,fill=False,ec='#333',lw=1,ls='--',zorder=6))
leg=[MP([[0,0]],fc=VC[k],ec='none',label=t) for k,t in [('forte','Chuva forte confirmada (6 h)'),('conf','Chuva confirmada'),('fraca','Chuva fraca'),('seca','Sem chuva, com pluviômetro'),('sd','Sem pluviômetro ativo')]]
leg+=[Line2D([],[],marker='.',ls='',color='#1d1d1d',label='Pluviômetro CEMADEN (quadrado: Alerta Rio)'),
      Line2D([],[],marker='o',ls='',mfc='#7a0000',mec='#7a0000',label='Ocorrência '+DIA+' com chuva compatível'),
      Line2D([],[],marker='o',ls='',mfc='#1f5f99',mec='#1f5f99',label='Ocorrência '+DIA+' com pouca ou nenhuma chuva'),
      Line2D([],[],marker='o',ls='',mfc='#666',mec='#666',label='Ocorrência inconclusiva (sem pluviômetro a 8 km)'),
      Line2D([],[],marker='o',ls='',mfc='white',mec='#7a0000',label='Ocorrência '+DIA_ANT+' (contorno = vínculo)'),
      Line2D([],[],marker='^',ls='',mfc='white',mec='#333',label='Triângulo = deslizamento/desabamento')]
ax.legend(handles=leg,loc='upper left',fontsize=7.2,frameon=True,framealpha=.92)
plt.tight_layout(); plt.savefig('map_rj.png',dpi=200); plt.close()
# metro detail
PC=[(25,'#c92a2a'),(15,'#e0701f'),(5,'#d4a514'),(1,'#3d8fd1')]
def pc(v):
    for t,c in PC:
        if v>=t: return c
    return '#b9b3a8'
fig,ax=plt.subplots(figsize=(10,5.4)); B=(-43.85,-42.75,-23.08,-22.55)
for f in D['mun']['features']:
    g=f['geometry']; polys=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
    for p in polys: ax.add_patch(MP(p[0],closed=True,fc='#f1eee8',ec='#9a948a',lw=.6,zorder=1))
for f in D['mun']['features']:
    c=sg.shape(f['geometry']).representative_point()
    if B[0]<c.x<B[1] and B[2]<c.y<B[3] and f['properties']['n'] in ('Rio de Janeiro','Niterói','São Gonçalo','Duque de Caxias','Nova Iguaçu','Itaguaí','Seropédica','Magé','Belford Roxo','Maricá','Itaboraí','Queimados','Japeri','Guapimirim','Tanguá','Rio Bonito'):
        ax.text(c.x,c.y,f['properties']['n'],fontsize=7,color='#7d776d',ha='center',zorder=2,style='italic')
for s in ST:
    if B[0]<s[5]<B[1] and B[2]<s[4]<B[3]:
        v=s[9] if s[9] is not None else (s[11] or 0)
        ax.scatter(s[5],s[4],s=18+min(160,v*7),marker='s' if s[6]=='R' else 'o',c=pc(v),edgecolors='white',linewidths=.6,zorder=3)
        if v>=5: ax.annotate(f"{v:.0f}",(s[5],s[4]),xytext=(0,-11),textcoords='offset points',fontsize=7,ha='center',color='#7a0000',weight='bold',zorder=6)
for r in R:
    if not(B[0]<r['lo']<B[1] and B[2]<r['la']<B[3]): continue
    mk='^' if r['tp']=='DESLIZAM' else 'o'; today=r['t'].startswith(DIA)
    ax.scatter(r['lo'],r['la'],s=60 if today else 34,marker=mk,c=OC[r['v']] if today else 'white',edgecolors=OC[r['v']],linewidths=1.5,zorder=5)
    if today and r['d']: ax.annotate(r['t'][-5:],(r['lo'],r['la']),xytext=(5,4),textcoords='offset points',fontsize=6.8,weight='bold',color='#222',zorder=7)
ax.set_xlim(B[0],B[1]); ax.set_ylim(B[2],B[3]); ax.set_aspect(1/0.92); ax.set_xticks([]); ax.set_yticks([])
leg=[Line2D([],[],marker='o',ls='',mfc=c,mec='white',ms=8,label=l) for c,l in [('#c92a2a','≥ 25 mm em 6 h'),('#e0701f','15 a 25'),('#d4a514','5 a 15'),('#3d8fd1','1 a 5'),('#b9b3a8','< 1 mm')]]
leg+=[Line2D([],[],marker='s',ls='',mfc='#888',mec='white',ms=7,label='Quadrado: Alerta Rio'),Line2D([],[],marker='o',ls='',mfc='#7a0000',mec='#7a0000',label='Ocorrência '+DIA+' compatível'),Line2D([],[],marker='o',ls='',mfc='#1f5f99',mec='#1f5f99',label='Ocorrência '+DIA+' pouca/sem chuva'),Line2D([],[],marker='o',ls='',mfc='#666',mec='#666',label='Inconclusiva'),Line2D([],[],marker='^',ls='',mfc='white',mec='#333',label='Deslizamento/desabamento')]
ax.legend(handles=leg,loc='lower right',fontsize=6.8,title=os.environ.get('MEC_JANELA','Chuva nas últimas 6 h'),title_fontsize=7.3,framealpha=.93)
plt.tight_layout(); plt.savefig('map_metro.png',dpi=200); plt.close(); print('ok')

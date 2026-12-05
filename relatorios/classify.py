import json
def vinc(x):
    tp=x['tp']; sub=x['sub']
    old=x['coarse'] if 'coarse' in x else ((x['t'][:5]=='01/12') or int(x['t'][6:8])<5)
    if x['r24'] is None: return 'Inconclusivo'
    if tp=='DESLIZAM':
        if 'DESABAMENTO DE E' in sub: return 'Possível (estrutural)'
        return 'Compatível' if (x['r72']>=40 or x['r24']>=25) else 'Pouca sustentação'
    if old:
        return 'Compatível (hora não resolvida)' if x['r24']>=10 else 'Pouca sustentação'
    if x['r3']>=5: return 'Compatível'
    if x['r3']>=1: return 'Fraca (vento provável)'
    if x['r24']>=10: return 'Fraca (solo úmido/vento)'
    return 'Sem chuva medida'

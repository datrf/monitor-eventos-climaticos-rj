"""Liga os relatórios à operação especial do Sisgeo (número oficial = ocorrências vinculadas).

Só código; os arquivos de dados ficam fora do repositório (USO INTERNO).

1) occ: converte a lista de vinculadas (formato do refino.py) para o formato que o cruzamento chuva x ocorrência lê
   (id;tipo8;subtipo16;dd/mm HH:MM;despacho;chegada;rel;cond;vitimas;lat;lon;deslocou), para que TODAS as vinculadas
   entrem no cruzamento, inclusive tipos que a consulta por tipo não pegava (Fogo em Via Pública, Apoio Operacional etc.).
      python3 operacao.py occ VINC.txt ANO > occ_operacao.csv
2) filtra(C2, resumo): devolve só as ocorrências vinculadas (ids do resumo do refino.py).
   Nos geradores: if os.environ.get('MEC_OP_RESUMO'): DD = filtra(C2, json.load(open(os.environ['MEC_OP_RESUMO'])))
"""
import sys

TIPO8 = {'A': 'Corte de', 'D': 'DESLIZAM', 'I': 'Inundaçã', 'S': 'Salvamen', 'F': 'Fogo em ', 'V': 'Fogo em ',
         'B': 'Busca de', 'P': 'Apoio Op', 'X': 'Acidente', 'E': 'Eventos '}


def occ(vinc, ano):
    out = []
    for l in open(vinc, encoding='utf-8').read().strip().split('\n'):
        c = (l.split('|') + [''] * 14)[:14]
        o, quando, T, sub, un, mun, la, lo, vit, desp = c[:10]
        rel = c[11].strip().upper()
        rel = 'SIM' if rel.startswith('S') else ('N' if rel.startswith('N') else '')
        o = o if o.startswith('C') else f'C{ano}0{o}'
        out.append(';'.join([o, TIPO8.get(T, T[:8]), sub[:16], quando, '', '', rel, '', vit or '0', la, lo, '1']))
    return out


def filtra(C2, resumo):
    ids = set(resumo['ids'])
    return [x for x in C2 if x['o'] in ids]


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == 'occ':
        print('\n'.join(occ(sys.argv[2], sys.argv[3])))
    else:
        print(__doc__)

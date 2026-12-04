# Relatórios internos (só código)

Programas que montam os relatórios Gestor, Sintético e Analítico a partir dos dados públicos do monitor e das ocorrências do Sisgeo.

**Regra:** esta pasta guarda só código. Ocorrências do Sisgeo, arquivos de cruzamento (`cross*.json`), figuras e PDFs nunca entram no repositório. O `.gitignore` desta pasta bloqueia qualquer arquivo que não seja `.py` ou este README. Os PDFs gerados são de USO INTERNO.

## Módulos

| Arquivo | O que faz |
|---|---|
| `cross.py` | Cruza cada ocorrência com a chuva medida pelos pluviômetros num raio de 8 km (3 h, 24 h e 72 h antes) e classifica o vínculo. |
| `classify.py` | Regra de classificação do vínculo chuva x ocorrência. |
| `obmsec.py` | Tabela de quartéis em alerta (nível 1 e 2) com a GRD sugerida pelo PTO Operação Extremos. |
| `impsec.py` | Seção de impacto possível: população em setores de risco muito alto num raio de 5 km da chuva forte e situação das sirenes. |
| `common.py` | Fontes, cores, estilos e cabeçalho "USO INTERNO" dos PDFs. |
| `figs3.py` | Mapas do estado e da Região Metropolitana com chuva e ocorrências. |
| `reg.py` | Municípios por região de governo. |

## Entradas (ficam fora do repositório)

- `MEC_DATA`: caminho do `data.json` do monitor (baixe de https://datrf.github.io/monitor-eventos-climaticos-rj/data.json).
- `MEC_OCC`: CSV das ocorrências exportadas do Sisgeo, sem nome nem telefone de solicitante. Colunas separadas por `;`: ocorrência, latitude, longitude, data e hora (AAAA-MM-DD HH:MM), unidade, tipo, subtipo, despacho (0/1), situação.
- `MEC_REF`: hora de corte do relatório (AAAA-MM-DD HH:MM).
- `MEC_NUM` e `MEC_EMIT`: número e data/hora de emissão impressos no cabeçalho.
- `MEC_DIA`, `MEC_DIA_ANT` e `MEC_JANELA`: rótulos dos mapas.

O texto narrativo de cada relatório (fatos do dia, ocorrências graves, recomendações) é escrito a cada rodada e não fica aqui, porque contém informação do Sisgeo.

## Alagamentos e queimadas nas ruas (ruas.py)

Seção dos relatórios com as ocorrências do Sisgeo dos tipos Inundação/Alagamento e Fogo em Vegetação.
Conta só ocorrência com viatura despachada. O CSV de entrada fica fora do repositório (USO INTERNO).
Variáveis: `MEC_RUAS` (caminho do CSV), `MEC_RUAS_PER` (período por extenso), `MEC_RUAS_CONS` (data e hora da consulta).
Formato de cada linha: `ocorrencia;tipo(I|F);subtipo;criacao(dd/mm HH:MM);despacho;chegada;unidade;endereco;lat;lon;situacao`.

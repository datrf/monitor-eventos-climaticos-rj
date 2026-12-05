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
| `rdeo.py` | Relatório de Decisão Estratégica Operacional (2 páginas, cores): chuva prevista em 72 h com mapa e tendência até o 5º dia, rios com nível e tendência, quartéis em vermelho, laranja e amarelo (monitor + previsão + rio + aviso INMET) e decisões. Só dados públicos. Uso: `MEC_DATA=data.json [MEC_PREV=anterior.json] python3 rdeo.py 001/2026 "05/12/2026 às 17h45" saida.pdf` |
| `notrav.py` | Troca o travessão por hífen em todo texto dos relatórios (regra de redação). |
| `painel.py` | Caixa "Confirme no painel antes de agir" e rodapé com o link clicável do painel, usados em todos os relatórios. |
| `chuvaprev.py` | Seção "A chuva que vem": previsão por área (5 dias) cruzada com o solo encharcado (72 h) e os avisos do INMET, com nível de risco em 36 h, tabela e gráfico. Só dados públicos. |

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

## Refino da operação especial (refino.py e operacao.py)

O número oficial dos relatórios é o de ocorrências vinculadas à operação especial do Sisgeo
(ex.: CHUVAS DEZEMBRO 2026), contado desde o início da operação.

- `refino.py`: lê a lista da operação e os detalhes da Consulta de Ocorrências (exportados pelo navegador,
  arquivos fora do repositório), usa a última planilha tratada pelo Gabinete como base (valores validados pela
  equipe prevalecem) e gera a planilha no formato da equipe, mais as abas Pendências (duplicada provável, tipo a
  revisar, localização fora do município, óbito, vítimas, desalojados, ocorrência que saiu da operação) e
  Não vinculadas (indício de chuva fora da operação, com prioridade). Gera também um resumo .json para os relatórios.
- `operacao.py`: converte a lista de vinculadas para o formato do cruzamento chuva x ocorrência e filtra os
  relatórios pelos ids da operação (variável `MEC_OP_RESUMO`).

O agente não altera nada no Sisgeo: só aponta. Nenhum dado do Sisgeo, nome, telefone ou documento entra neste repositório.

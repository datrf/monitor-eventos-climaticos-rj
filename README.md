# Monitor de eventos climáticos · RJ

Painel público com chuva medida (CEMADEN e Alerta Rio), níveis de rios (ANA), avisos do INMET,
previsão (Open-Meteo), sirenes, risco por município (CEMADEN-RJ), quartéis do CBMERJ em alerta com
sugestão de GRD e impacto possível sobre a população (CEPEDEC/SEDEC-RJ e IBGE).

O GitHub Actions roda `collector/collect.py` a cada 15 minutos e publica a pasta `site/` no GitHub Pages.
Se uma fonte falhar, o painel mantém o último dado obtido e mostra a falha na faixa de atualização.

Não contém dados do Sisgeo nem de outros sistemas internos.

# Índice de Propensão de Compra de Veículos

Trabalho final da disciplina de Ciência de Dados — Bacharelado em Sistemas de Informação,
IFSULDEMINAS Campus Machado (2026).

Heurística que combina **calendário**, **clima** e **economia** para decidir em quais meses
concentrar estoque e promoção de cada categoria de veículo, em cada unidade da federação.

```
IPC = S × F_cal × F_clima × F_eco
```

O índice ordena os meses e uma regra gulosa distribui um orçamento limitado entre eles,
respeitando piso e teto por mês. A avaliação compara a heurística com a prática de repetir a
distribuição do ano anterior, em backtest de origem móvel (2023, 2024 e 2025).

## Fontes de dados (todas públicas)

| Dado | Fonte |
| --- | --- |
| Frota mensal por UF e tipo de veículo (base dos emplacamentos) | Senatran / Renavam |
| IPCA, Selic, crédito e juros para veículos, confiança do consumidor | Banco Central – SGS (séries 433, 4189, 20673, 20749, 4393) |
| Temperatura máxima e chuva diárias das 27 capitais | Open-Meteo, reanálise ERA5 |
| Feriados nacionais | biblioteca `holidays` |

## Estrutura

```
app.py                  dashboard Streamlit
pipeline.py             limpeza → transformação → modelagem
src/coleta.py           download das fontes (requer internet)
src/limpeza.py          leitura das planilhas e séries brutas
src/transformacao.py    emplacamentos, calendário, indicador econômico, junção
src/modelo.py           IPC, alocação gulosa e backtest
data/raw/               dados brutos, como baixados (planilhas da Senatran em senatran_frota_uf_tipo.zip)
data/processed/         dados tratados e resultados
```

## Como executar

```bash
pip install -r requirements-pipeline.txt
python -m src.coleta        # opcional: baixa de novo os dados brutos
python pipeline.py          # gera data/processed/
streamlit run app.py        # abre o dashboard
```

O dashboard usa apenas `data/processed/base_modelo.csv` e `requirements.txt`, o que permite
publicá-lo no Streamlit Community Cloud.

## Relatório

O relatório em PDF (padrão ABNT) está em `relatorio/`, junto com os scripts que geram as figuras.

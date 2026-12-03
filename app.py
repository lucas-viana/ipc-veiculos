"""Dashboard do Índice de Propensão de Compra (IPC) de veículos.

Execução local:  streamlit run app.py
"""
from __future__ import annotations

import re
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import NOMES_UF, ORDEM_CATEGORIAS, PROCESSED
from src.modelo import alocacao_gulosa, avaliar, calibrar, ipc, resumo

st.set_page_config(page_title="IPC de Veículos", layout="wide")

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]
COR_REAL, COR_IPC, COR_BASE = "#3a3a3a", "#1f5fa8", "#a8a8a8"


@st.cache_data
def carregar_base() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "base_modelo.csv", dtype={"mes": str})


@st.cache_data
def calibracao(ano: int, meia_vida):
    return calibrar(carregar_base(), ano, meia_vida=meia_vida)


@st.cache_data
def backtest(anos: tuple, fatores: tuple, modo: str, piso: float, teto: float, meia_vida):
    base = carregar_base()
    calibs = {a: calibracao(a, meia_vida) for a in anos}
    bt, _ = avaliar(base, list(anos), ativos=fatores, modo=modo, calibs=calibs, piso=piso, teto=teto)
    return bt


def br(texto: str) -> str:
    """Troca o ponto decimal (entre dígitos) por vírgula."""
    return re.sub(r"(?<=\d)\.(?=\d)", ",", texto)


def layout(fig, altura=360, titulo_y=None):
    fig.update_layout(height=altura, margin=dict(l=10, r=10, t=30, b=10), plot_bgcolor="white",
                      separators=",.",
                      legend=dict(orientation="h", y=1.12, x=0), hovermode="x unified")
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#e6e6e6", title=titulo_y)
    return fig


base = carregar_base()
anos_disp = sorted(a for a in base["ano"].unique() if a >= 2023)

# ------------------------------------------------------------------ barra lateral
st.sidebar.title("Parâmetros")
categoria = st.sidebar.selectbox("Categoria de veículo", ORDEM_CATEGORIAS)
ufs = sorted(base["uf"].unique())
uf_sel = st.sidebar.selectbox("Unidade da federação", ["Brasil (todas)"] + ufs,
                              format_func=lambda u: u if u.startswith("Brasil") else f"{u} – {NOMES_UF[u]}")
ano = st.sidebar.radio("Ano planejado", anos_disp, index=len(anos_disp) - 2 if len(anos_disp) > 1 else 0,
                       horizontal=True)
if categoria == "Ônibus":
    st.sidebar.warning("Ônibus tem contagens pequenas por UF e a série é muito ruidosa; "
                       "interprete com cautela.")

MEIAS_VIDAS = {0.5: "Forte – meia-vida de 6 meses (padrão)", 1.0: "Média – meia-vida de 1 ano",
               3.0: "Fraca – meia-vida de 3 anos", None: "Nenhum – todos os anos iguais"}
meia_vida = st.sidebar.selectbox("Peso dos anos recentes na sazonalidade", list(MEIAS_VIDAS),
                                 format_func=MEIAS_VIDAS.get,
                                 help="Escolhido na validação 2017–2019: meia-vida de 6 meses.")

st.sidebar.subheader("Fatores do índice")
f_cal = st.sidebar.checkbox("Calendário (dias úteis)", True)
f_clima = st.sidebar.checkbox("Clima (temperatura e chuva)", True)
f_eco = st.sidebar.checkbox("Economia (juros, crédito, confiança)", True)
ativos = tuple(f for f, on in [("cal", f_cal), ("clima", f_clima), ("eco", f_eco)] if on)

st.sidebar.subheader("Informação disponível")
modo = st.sidebar.radio(
    "Clima e economia do ano planejado",
    ["Desconhecidos (ex ante)", "Observados (ex post)", "Cenário"],
    help="Ex ante: plano feito em dezembro do ano anterior, sem saber o clima e a economia do ano seguinte. "
         "Ex post: usa os valores que de fato ocorreram. Cenário: você define as anomalias.",
)
cenario = None
if modo == "Cenário":
    cenario = {
        "temp": st.sidebar.slider("Anomalia de temperatura (°C)", -3.0, 3.0, 0.0, 0.5),
        "chuva": st.sidebar.slider("Anomalia de chuva (%)", -60, 60, 0, 10) / 100,
        "eco": st.sidebar.slider("Indicador econômico z", -2.0, 2.0, 0.0, 0.25,
                                 help="Positivo: juros menores, mais crédito e mais confiança."),
    }
elif modo.startswith("Desconhecidos"):
    cenario = {"temp": 0.0, "chuva": 0.0, "eco": 0.0}

st.sidebar.subheader("Orçamento")
piso = st.sidebar.slider("Piso por mês (% do orçamento)", 0, 8, 4) / 100
teto = st.sidebar.slider("Teto por mês (% do orçamento)", 10, 30, 15) / 100

# ------------------------------------------------------------------ cálculo
cal = calibracao(int(ano), meia_vida)
d = ipc(base, cal, ativos, cenario=cenario)
d = d[d["categoria"] == categoria]
ant = base[(base["ano"] == ano - 1) & (base["categoria"] == categoria)]

if uf_sel.startswith("Brasil"):
    peso = ant.groupby("uf")["emplac"].sum()
    peso = peso / peso.sum()
    d["IPC_w"] = d["IPC"] * d["uf"].map(peso).fillna(0)
    mensal = d.groupby("mes_ano").agg(real=("emplac", "sum"), IPC=("IPC_w", "sum"),
                                      F_cal=("F_cal", "mean"), S=("S", "mean")).reindex(range(1, 13))
    mensal["F_clima"] = d.assign(x=d["F_clima"] * d["uf"].map(peso)).groupby("mes_ano")["x"].sum()
    mensal["F_eco"] = d.groupby("mes_ano")["F_eco"].mean()
    anterior = ant.groupby("mes_ano")["emplac"].sum().reindex(range(1, 13))
    local = "Brasil"
else:
    g = d[d["uf"] == uf_sel].set_index("mes_ano").reindex(range(1, 13))
    mensal = g.rename(columns={"emplac": "real"})[["real", "IPC", "S", "F_cal", "F_clima", "F_eco"]]
    anterior = ant[ant["uf"] == uf_sel].set_index("mes_ano")["emplac"].reindex(range(1, 13))
    local = NOMES_UF[uf_sel]

mensal["p_ipc"] = mensal["IPC"] / mensal["IPC"].sum()
mensal["p_base"] = anterior / anterior.sum()
ano_completo = mensal["real"].notna().all()
mensal["p_real"] = mensal["real"] / mensal["real"].sum() if ano_completo else np.nan
mensal["aloc_ipc"] = alocacao_gulosa(mensal["p_ipc"].values, piso=piso, teto=teto)
mensal["aloc_base"] = alocacao_gulosa(mensal["p_base"].fillna(1 / 12).values, piso=piso, teto=teto)

# ------------------------------------------------------------------ cabeçalho e KPIs
st.title("Índice de Propensão de Compra de Veículos")
st.caption(f"{categoria} · {local} · plano para {ano} · calibrado com dados até {ano - 1} "
           f"(sem 2020–2021) · fonte dos emplacamentos: Senatran")

k1, k2, k3, k4 = st.columns(4)
k1.metric(f"Emplacamentos em {ano}" + ("" if ano_completo else " (até o último mês)"),
          f"{mensal['real'].sum():,.0f}".replace(",", "."))
k2.metric("Mês de maior propensão (IPC)", MESES[int(np.nanargmax(mensal["p_ipc"].values))])
if ano_completo:
    p_real = mensal["p_real"].values
    cap = lambda a: float(np.sum(a * p_real))
    c_or = cap(alocacao_gulosa(p_real, piso=piso, teto=teto))
    c_un = cap(alocacao_gulosa(np.ones(12), piso=piso, teto=teto))
    efic = lambda a: (cap(a) - c_un) / (c_or - c_un) if c_or - c_un > 1e-12 else float("nan")
    e_h, e_b = efic(mensal["aloc_ipc"].values), efic(mensal["aloc_base"].values)
    k3.metric("Eficiência da alocação", f"{e_h:.0%}", f"{(e_h - e_b) * 100:+.0f} p.p. vs repetir {ano - 1}".replace("+-", "-"),
              help="0% = dividir o orçamento igualmente; 100% = alocação ideal, conhecendo as vendas do ano.")
    w_h = np.sum(np.abs(mensal["p_ipc"].values - p_real)) * 100
    w_b = np.sum(np.abs(mensal["p_base"].fillna(1 / 12).values - p_real)) * 100
    k4.metric("Erro do formato do ano (WAPE)", br(f"{w_h:.1f}%"), br(f"{w_h - w_b:+.1f} p.p. vs repetir {ano - 1}"),
              delta_color="inverse", help="Soma dos erros absolutos das participações mensais.")
else:
    k3.metric("Eficiência da alocação", "ano incompleto")
    k4.metric("Erro do formato do ano (WAPE)", "ano incompleto")

aba1, aba2, aba3, aba4 = st.tabs(["Plano do ano", "Fatores", "Backtest", "Dados"])

# ------------------------------------------------------------------ aba 1: plano
with aba1:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Participação de cada mês nas vendas do ano")
        fig = go.Figure()
        if ano_completo:
            fig.add_bar(x=MESES, y=mensal["p_real"], name=f"Real {ano}", marker_color="#d9d9d9")
        else:
            fig.add_bar(x=MESES, y=mensal["real"] / anterior.sum(), name=f"Real {ano} (parcial)",
                        marker_color="#d9d9d9")
        fig.add_scatter(x=MESES, y=mensal["p_ipc"], name="IPC (heurística)", mode="lines+markers",
                        line=dict(color=COR_IPC, width=2.5))
        fig.add_scatter(x=MESES, y=mensal["p_base"], name=f"Repetir {ano - 1}", mode="lines",
                        line=dict(color=COR_BASE, width=2, dash="dash"))
        st.plotly_chart(layout(fig).update_yaxes(tickformat=".0%"), width="stretch")
    with c2:
        st.subheader("Alocação gulosa do orçamento")
        fig = go.Figure()
        fig.add_bar(x=MESES, y=mensal["aloc_ipc"], name="Heurística", marker_color=COR_IPC)
        fig.add_bar(x=MESES, y=mensal["aloc_base"], name=f"Repetir {ano - 1}", marker_color=COR_BASE)
        fig.add_hline(y=teto, line_dash="dot", line_color="#888", annotation_text="teto",
                      annotation_position="top left")
        st.plotly_chart(layout(fig).update_layout(barmode="group").update_yaxes(tickformat=".0%"),
                        width="stretch")
    ordem = mensal.sort_values("aloc_ipc", ascending=False).head(3).index
    st.markdown(
        "Os três meses que mais recebem orçamento são **" + ", ".join(MESES[i - 1] for i in ordem) +
        f"**. Cada mês recebe pelo menos {piso:.0%} e no máximo {teto:.0%} do orçamento; "
        "o restante vai, bloco a bloco, para o mês de maior ganho marginal."
    )

# ------------------------------------------------------------------ aba 2: fatores
with aba2:
    st.subheader("Decomposição do índice por mês")
    fig = go.Figure()
    for col, nome, cor in [("S", "Sazonalidade S", "#1f5fa8"), ("F_cal", "Calendário", "#6a9fd8"),
                           ("F_clima", "Clima", "#e08a2c"), ("F_eco", "Economia", "#3d9970")]:
        fig.add_scatter(x=MESES, y=mensal[col], name=nome, mode="lines+markers", line=dict(color=cor))
    fig.add_hline(y=1, line_color="#999", line_width=1)
    st.plotly_chart(layout(fig, titulo_y="multiplicador (1 = sem efeito)"), width="stretch")
    st.caption("Valores acima de 1 aumentam a propensão de compra no mês; abaixo de 1, reduzem.")

    st.subheader(f"Coeficientes estimados (calibração para {ano})")
    coef = cal.coef.set_index("categoria").reindex(ORDEM_CATEGORIAS).reset_index()
    coef = coef.rename(columns={
        "categoria": "Categoria", "delta": "δ dias úteis (elasticidade)", "beta": "β temperatura (por °C)",
        "rho": "ρ chuva (por 100% de anomalia)", "gamma": "γ economia (por desvio-padrão)", "r2": "R² do resíduo"})
    st.dataframe(coef.style.format({c: "{:.3f}" for c in coef.columns if c != "Categoria"}, decimal=","),
                 hide_index=True, width="stretch")
    st.caption(f"Defasagem escolhida para o indicador econômico: {cal.defasagem} mês(es). "
               "Um β de 0,02 significa cerca de 2% a mais de emplacamentos por grau acima do normal.")

# ------------------------------------------------------------------ aba 3: backtest
with aba3:
    anos_bt = tuple(a for a in anos_disp if base[base["ano"] == a]["mes_ano"].nunique() == 12)
    modo_bt = "ex_ante" if modo.startswith("Desconhecidos") else "ex_post"
    st.subheader(f"Backtest de origem móvel ({', '.join(map(str, anos_bt))})")
    st.caption("Para cada ano Y, os fatores são calibrados só com os anos anteriores e o plano é comparado "
               "com a referência ingênua (repetir a distribuição mensal do ano anterior). "
               f"Modo: {'ex ante' if modo_bt == 'ex_ante' else 'ex post'}. Médias ponderadas pelo volume.")
    bt = backtest(anos_bt, ativos, modo_bt, piso, teto, meia_vida)
    r = resumo(bt).set_index("categoria").reindex(ORDEM_CATEGORIAS).reset_index()
    fig = go.Figure()
    fig.add_bar(x=r["categoria"], y=r["efic_heur"], name="Heurística", marker_color=COR_IPC)
    fig.add_bar(x=r["categoria"], y=r["efic_base"], name="Repetir ano anterior", marker_color=COR_BASE)
    fig.add_hline(y=0, line_color="#666", line_width=1)
    st.plotly_chart(layout(fig, titulo_y="eficiência da alocação").update_layout(barmode="group")
                    .update_yaxes(tickformat=".0%"), width="stretch")
    st.caption("Eficiência: 0% equivale a dividir o orçamento igualmente entre os meses; "
               "100% equivale ao oráculo, que conhece as vendas reais do ano.")
    tab = r.rename(columns={
        "categoria": "Categoria", "efic_heur": "Eficiência heurística", "efic_base": "Eficiência referência",
        "wape_heur": "WAPE heurística (%)", "wape_base": "WAPE referência (%)",
        "topk_heur": "Top-3 heurística", "topk_base": "Top-3 referência",
        "captura_heur": "Captura heurística", "captura_base": "Captura referência",
        "n": "Casos (UF × ano)"}).drop(columns=["ganho_captura_pp"])
    st.dataframe(tab.style.format({
        "Eficiência heurística": "{:.0%}", "Eficiência referência": "{:.0%}",
        "WAPE heurística (%)": "{:.1f}", "WAPE referência (%)": "{:.1f}", "Top-3 heurística": "{:.0%}",
        "Top-3 referência": "{:.0%}", "Captura heurística": "{:.1%}", "Captura referência": "{:.1%}",
        "Casos (UF × ano)": "{:.0f}"}, decimal=","), hide_index=True, width="stretch")

# ------------------------------------------------------------------ aba 4: dados
with aba4:
    st.subheader("Série histórica de emplacamentos")
    h = base[base["categoria"] == categoria]
    if not uf_sel.startswith("Brasil"):
        h = h[h["uf"] == uf_sel]
    serie = h.groupby("mes", as_index=False).agg(emplac=("emplac", "sum"), bruto=("emplac_bruto", "sum"))
    fig = go.Figure()
    fig.add_scatter(x=serie["mes"], y=serie["emplac"], name="Emplacamentos (tratado)", line=dict(color=COR_REAL))
    fig.add_vrect(x0="2020-03", x1="2021-12", fillcolor="#e9e9e9", opacity=0.6, line_width=0, layer="below",
                  annotation_text="pandemia (fora da calibração)", annotation_position="top left")
    st.plotly_chart(layout(fig, 320, "veículos/mês"), width="stretch")
    cols = ["mes", "uf", "categoria", "frota", "emplac_bruto", "emplac", "outlier", "lacuna", "dias_uteis",
            "temp_max_media", "chuva_total", "selic", "juros_veic_pf", "icc", "z_eco"]
    st.dataframe(h[cols].sort_values(["mes", "uf"], ascending=[False, True]), hide_index=True,
                 width="stretch", height=300)
    st.download_button("Baixar dados filtrados (CSV)", h[cols].to_csv(index=False).encode("utf-8"),
                       file_name=f"ipc_{categoria}_{uf_sel[:2]}.csv", mime="text/csv")

"""Etapa de modelagem: Índice de Propensão de Compra (IPC) e alocação gulosa.

IPC[c,u,t] = S[c,u,m(t)] × F_cal[c,t] × F_clima[c,u,t] × F_eco[c,t]

* S: índice sazonal (participação média do mês m no ano, ×12), por categoria e UF;
* F_cal = (dias úteis do mês / média de dias úteis daquele mês) ^ δ_c;
* F_clima = exp(β_c · anomalia de temperatura + ρ_c · anomalia relativa de chuva);
* F_eco = exp(γ_c · z_{t-ℓ}), z = indicador econômico padronizado e defasado ℓ meses.

Os coeficientes δ, β, ρ e γ são estimados por mínimos quadrados sobre o resíduo
logarítmico (log y − log nível anual − log S), em conjunto para todas as UFs de
uma mesma categoria, usando apenas os anos anteriores ao ano planejado.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .config import PANDEMIA

FATORES = ("cal", "clima", "eco")


@dataclass
class Calibracao:
    ano_planejado: int
    sazonal: pd.DataFrame                         # categoria, uf, mes_ano, S
    coef: pd.DataFrame                            # categoria, delta, beta, rho, gamma, r2
    defasagem: int
    clim_temp: pd.DataFrame = field(repr=False)   # normal de temperatura por uf e mês
    tendencia: pd.DataFrame | None = field(default=None, repr=False)  # categoria, uf, g
    opcoes: dict = field(default_factory=dict)


def _fora_pandemia(df: pd.DataFrame) -> pd.Series:
    return ~df["mes"].between(*PANDEMIA)


def _indice_sazonal(t2: pd.DataFrame, ano: int, meia_vida: float | None) -> pd.DataFrame:
    """Média ponderada (anos recentes pesam mais) da razão mensal, por categoria e UF."""
    t2 = t2.copy()
    t2["w_ano"] = 0.5 ** ((ano - 1 - t2["ano"]) / meia_vida) if meia_vida else 1.0
    t2["wp"] = t2["w_ano"] * t2["part"]
    S = (t2.groupby(["categoria", "uf", "mes_ano"])[["wp", "w_ano"]].sum()
           .assign(S=lambda d: d["wp"] / d["w_ano"])["S"].reset_index())
    nac = (t2.groupby(["categoria", "mes_ano"])[["wp", "w_ano"]].sum()
             .assign(S_nac=lambda d: d["wp"] / d["w_ano"])["S_nac"].reset_index())
    # UFs com pouco volume são puxadas para o padrão nacional da categoria
    S = S.merge(nac, on=["categoria", "mes_ano"])
    peso = t2.groupby(["categoria", "uf"])["emplac"].sum().rename("vol").reset_index()
    peso["w"] = (peso["vol"] / peso.groupby("categoria")["vol"].transform("max")).clip(0, 1) ** 0.25
    S = S.merge(peso[["categoria", "uf", "w"]], on=["categoria", "uf"])
    S["S"] = S["w"] * S["S"] + (1 - S["w"]) * S["S_nac"]
    S["S"] = S["S"] / S.groupby(["categoria", "uf"])["S"].transform("mean")  # média 1
    return S[["categoria", "uf", "mes_ano", "S"]]


def _razoes(hist: pd.DataFrame, metodo_s: str, serie: str) -> pd.DataFrame:
    """Razão de cada mês ao nível local da série (média móvel 2×12 ou média do ano)."""
    h = hist.copy()
    h["y"] = h[serie]
    if metodo_s == "media_movel":
        h = h.sort_values(["categoria", "uf", "mes"])
        g = h.groupby(["categoria", "uf"])["y"]
        m12 = g.transform(lambda v: v.rolling(12, center=True).mean())
        h["nivel"] = (m12 + m12.groupby([h["categoria"], h["uf"]]).shift(-1)) / 2
    else:
        completos = h.groupby(["categoria", "uf", "ano"])["mes_ano"].transform("nunique") == 12
        h = h[completos]
        h["nivel"] = h.groupby(["categoria", "uf", "ano"])["y"].transform("mean")
    h["part"] = h["y"] / h["nivel"]
    h = h[_fora_pandemia(h) & (h["y"] > 0) & (h["nivel"] > 0)]
    return h.dropna(subset=["part"])


# Variante escolhida na validação (2017–2019): maior eficiência entre as que reduzem o
# WAPE em pelo menos 5% frente à referência ingênua. Ver data/processed/validacao_variantes.csv
PADRAO = {"metodo_s": "participacao", "meia_vida": 0.5, "tendencia": 0.0}


def calibrar(base: pd.DataFrame, ano: int, defasagens=(1, 2, 3), metodo_s: str = PADRAO["metodo_s"],
             meia_vida: float | None = PADRAO["meia_vida"], tendencia: float = PADRAO["tendencia"]) -> Calibracao:
    """Estima S, os coeficientes e a tendência só com os dados de anos < ano.

    metodo_s: "media_movel" (razão à média móvel centrada 2×12, que retira a tendência
              de dentro do ano) ou "participacao" (razão à média do próprio ano).
    meia_vida: anos para o peso de um ano cair pela metade no cálculo de S
               (None = todos os anos com o mesmo peso).
    tendencia: fração do crescimento do último ano projetada para dentro do ano
               planejado (0 = sem tendência).

    Dois passos: no primeiro estima-se o efeito dos dias úteis (δ); no segundo, S é
    recalculado sobre a série já ajustada pelos dias úteis, para que o calendário
    de anos passados não contamine o índice sazonal (como no ajuste de dias úteis
    do X-13) e os demais coeficientes são reestimados.
    """
    hist = base[base["ano"] < ano].copy()
    clim = (hist[_fora_pandemia(hist)].groupby(["uf", "mes_ano"])
            .agg(temp_normal=("temp_max_media", "mean"), chuva_normal=("chuva_total", "mean")).reset_index())

    delta = None
    for passo in (1, 2):
        if delta is None:
            hist["serie"] = hist["emplac"]
        else:
            fator = (hist["dias_uteis"] / hist["dias_uteis_normal"]) ** hist["categoria"].map(delta)
            hist["serie"] = hist["emplac"] / fator
        t2 = _razoes(hist, metodo_s, "serie")
        S = _indice_sazonal(t2, ano, meia_vida)

        t3 = t2.merge(S, on=["categoria", "uf", "mes_ano"]).merge(clim, on=["uf", "mes_ano"])
        t3 = t3[t3["S"] > 0]
        # resíduo da série ORIGINAL: o que S (já sem calendário) não explica
        t3["resid"] = np.log(t3["emplac"]) - np.log(t3["nivel"]) - np.log(t3["S"])
        t3["x_cal"] = np.log(t3["dias_uteis"] / t3["dias_uteis_normal"])
        t3["x_temp"] = t3["temp_max_media"] - t3["temp_normal"]
        t3["x_chuva"] = (t3["chuva_total"] - t3["chuva_normal"]) / (t3["chuva_normal"] + 10)
        t3 = t3.replace([np.inf, -np.inf], np.nan)

        melhor = None
        for lag in defasagens:
            t3["x_eco"] = t3[f"z_eco_l{lag}"]
            linhas, sse = [], 0.0
            cols = ["x_cal", "x_temp", "x_chuva", "x_eco"]
            for cat, g in t3.dropna(subset=cols + ["resid"]).groupby("categoria"):
                w = np.sqrt(g["nivel"].values)  # UFs maiores pesam mais
                X = g[cols].values
                y = g["resid"].values - np.average(g["resid"].values, weights=w)
                Xc = X - np.average(X, axis=0, weights=w)
                b, *_ = np.linalg.lstsq(Xc * w[:, None], y * w, rcond=None)
                e = y - Xc @ b
                sse += float(np.sum((e * w) ** 2))
                r2 = 1 - np.sum((e * w) ** 2) / np.sum((y * w) ** 2)
                linhas.append({"categoria": cat, "delta": b[0], "beta": b[1], "rho": b[2],
                               "gamma": b[3], "r2": r2})
            if melhor is None or sse < melhor[0]:
                melhor = (sse, lag, pd.DataFrame(linhas))
        _, lag, coef = melhor
        delta = coef.set_index("categoria")["delta"]

    # Tendência: crescimento do último ano completo sobre o anterior (conhecido em dezembro)
    ult = hist[hist["ano"].isin([ano - 1, ano - 2])].groupby(["categoria", "uf", "ano"])["emplac"].sum().unstack()
    tend = None
    if tendencia and {ano - 1, ano - 2} <= set(ult.columns):
        g_ = (ult[ano - 1] / ult[ano - 2] - 1).clip(-0.4, 0.4) * tendencia
        tend = g_.rename("g").reset_index()

    return Calibracao(ano, S, coef, lag, clim, tend,
                      {"metodo_s": metodo_s, "meia_vida": meia_vida, "tendencia": tendencia})


def ipc(base: pd.DataFrame, cal: Calibracao, ativos=FATORES, cenario: dict | None = None) -> pd.DataFrame:
    """Calcula o IPC do ano planejado.

    cenario (opcional) substitui as variáveis exógenas por suposições do usuário:
    {"temp": anomalia °C, "chuva": anomalia relativa, "eco": z}. Sem cenário,
    usam-se os valores observados (avaliação ex post).
    """
    d = base[base["ano"] == cal.ano_planejado].copy()
    d = d.merge(cal.sazonal, on=["categoria", "uf", "mes_ano"], how="left")
    d = d.merge(cal.clim_temp, on=["uf", "mes_ano"], how="left").merge(cal.coef, on="categoria", how="left")
    d["S"] = d["S"].fillna(1.0)
    x_temp = d["temp_max_media"] - d["temp_normal"]
    x_chuva = (d["chuva_total"] - d["chuva_normal"]) / (d["chuva_normal"] + 10)
    x_eco = d[f"z_eco_l{cal.defasagem}"]
    if cenario is not None:
        x_temp = pd.Series(cenario.get("temp", 0.0), index=d.index)
        x_chuva = pd.Series(cenario.get("chuva", 0.0), index=d.index)
        x_eco = pd.Series(cenario.get("eco", 0.0), index=d.index)
    d["F_cal"] = np.exp(d["delta"] * np.log(d["dias_uteis"] / d["dias_uteis_normal"])) if "cal" in ativos else 1.0
    d["F_clima"] = np.exp(d["beta"] * x_temp.fillna(0) + d["rho"] * x_chuva.fillna(0)) if "clima" in ativos else 1.0
    d["F_eco"] = np.exp(d["gamma"] * x_eco.fillna(0)) if "eco" in ativos else 1.0
    # tendência dentro do ano: o crescimento recente distribuído do primeiro ao último mês
    if cal.tendencia is not None:
        d = d.merge(cal.tendencia, on=["categoria", "uf"], how="left")
        d["F_tend"] = (1 + d["g"].fillna(0)) ** ((d["mes_ano"] - 6.5) / 12)
    else:
        d["F_tend"] = 1.0
    d["IPC"] = d["S"] * d["F_tend"] * d["F_cal"] * d["F_clima"] * d["F_eco"]
    return d


def alocacao_gulosa(score: np.ndarray, blocos: int = 100, piso: float = 0.04, teto: float = 0.15) -> np.ndarray:
    """Distribui `blocos` entre os meses pelo maior ganho marginal.

    ganho_t = score_t × (1 − alocado_t / teto_t). Cada mês recebe primeiro o piso.
    Retorna a fração do orçamento destinada a cada mês (soma = 1).
    """
    n = len(score)
    piso_b = int(round(piso * blocos))
    teto_b = max(int(round(teto * blocos)), piso_b + 1)
    a = np.full(n, piso_b, dtype=float)
    restante = blocos - a.sum()
    s = np.asarray(score, dtype=float)
    while restante > 0:
        ganho = s * (1 - a / teto_b)
        ganho[a >= teto_b] = -np.inf
        if np.all(np.isinf(ganho)):
            break
        a[int(np.argmax(ganho))] += 1
        restante -= 1
    return a / a.sum()


def _top_k(v: np.ndarray, k: int) -> set:
    return set(np.argsort(-v)[:k])


def avaliar(base: pd.DataFrame, anos, ativos=FATORES, k: int = 3, modo: str = "ex_post",
            calibs: dict | None = None, **kw_aloc) -> tuple[pd.DataFrame, dict]:
    """Backtest de origem móvel: calibra com anos < Y e decide o ano Y.

    Compara três regras: a heurística (IPC), a referência ingênua (repetir o
    padrão mensal do ano anterior) e o oráculo (conhecendo as vendas reais).

    modo="ex_ante": o plano é feito em dezembro do ano anterior, quando clima e
    economia do ano seguinte são desconhecidos; usam-se anomalia climática zero e
    z econômico constante (só sazonalidade e calendário diferenciam os meses).
    modo="ex_post": usam-se os valores observados de clima e economia, o que mede
    quanto esses fatores explicam a demanda.
    """
    linhas = []
    calibs = dict(calibs or {})
    for ano in anos:
        if ano not in calibs:
            calibs[ano] = calibrar(base, ano)
        cal = calibs[ano]
        cen = {"temp": 0.0, "chuva": 0.0, "eco": 0.0} if modo == "ex_ante" else None
        d = ipc(base, cal, ativos, cenario=cen)
        ant = base[base["ano"] == ano - 1][["categoria", "uf", "mes_ano", "emplac"]].rename(columns={"emplac": "emplac_ant"})
        d = d.merge(ant, on=["categoria", "uf", "mes_ano"], how="left")
        for (cat, uf), g in d.groupby(["categoria", "uf"]):
            g = g.sort_values("mes_ano")
            if len(g) < 12 or g["emplac"].sum() <= 0 or g["emplac_ant"].isna().any():
                continue
            real = g["emplac"].clip(lower=0).values
            p_real = real / real.sum()
            p_h = g["IPC"].values / g["IPC"].sum()
            ant_v = g["emplac_ant"].clip(lower=0).values
            p_b = ant_v / ant_v.sum() if ant_v.sum() > 0 else np.full(12, 1 / 12)
            a_h = alocacao_gulosa(p_h, **kw_aloc)
            a_b = alocacao_gulosa(p_b, **kw_aloc)
            a_o = alocacao_gulosa(p_real, **kw_aloc)
            cap = lambda a: float(np.sum(a * p_real))
            a_u = alocacao_gulosa(np.ones(12), **kw_aloc)  # distribuição sem informação
            escala = cap(a_o) - cap(a_u)
            efic = lambda a: (cap(a) - cap(a_u)) / escala if escala > 1e-12 else np.nan
            linhas.append({
                "ano": ano, "categoria": cat, "uf": uf, "volume": real.sum(),
                # WAPE: erro absoluto somado sobre o total (as participações somam 1)
                "wape_heur": float(np.sum(np.abs(p_h - p_real))) * 100,
                "wape_base": float(np.sum(np.abs(p_b - p_real))) * 100,
                "topk_heur": len(_top_k(p_h, k) & _top_k(p_real, k)) / k,
                "topk_base": len(_top_k(p_b, k) & _top_k(p_real, k)) / k,
                "captura_heur": cap(a_h) / cap(a_o),
                "captura_base": cap(a_b) / cap(a_o),
                "efic_heur": efic(a_h),
                "efic_base": efic(a_b),
            })
    return pd.DataFrame(linhas), calibs


def resumo(bt: pd.DataFrame, por=("categoria",)) -> pd.DataFrame:
    """Médias ponderadas pelo volume de emplacamentos."""
    cols = ["wape_heur", "wape_base", "topk_heur", "topk_base", "captura_heur", "captura_base",
            "efic_heur", "efic_base"]

    def wavg(g):
        g = g.dropna(subset=["efic_heur", "efic_base"])
        w = g["volume"]
        return pd.Series({c: np.average(g[c], weights=w) for c in cols} | {"n": len(g)})

    r = bt.groupby(list(por)).apply(wavg, include_groups=False).reset_index()
    r["ganho_captura_pp"] = (r["captura_heur"] - r["captura_base"]) * 100
    return r

"""Etapa de transformação: monta o conjunto de dados UF × mês × categoria.

Entradas (data/processed/, geradas pela limpeza):
  frota_uf_tipo.csv   mes, uf, tipo, frota
  bcb_mensal.csv      mes, ipca, selic, concessoes_veic_pf, juros_veic_pf, icc
  clima_mensal.csv    mes, uf, temp_max_media, chuva_total

Saída: data/processed/base_modelo.csv
"""
from __future__ import annotations

import holidays
import numpy as np
import pandas as pd

from .config import CATEGORIAS, FIM, INICIO, PROCESSED, REGIAO_UF


def emplacamentos(frota: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Emplacamentos líquidos = variação mensal da frota, por UF e categoria.

    Meses com variação negativa ou muito distante da mediana móvel (provável
    revisão cadastral da Senatran) são marcados e substituídos por interpolação.
    """
    f = frota.copy()
    f["categoria"] = f["tipo"].map(CATEGORIAS)
    f = f.dropna(subset=["categoria"]).groupby(["uf", "categoria", "mes"], as_index=False)["frota"].sum()
    f = f.sort_values(["uf", "categoria", "mes"])

    # garante meses consecutivos: uma lacuna de arquivo não pode virar um salto de dois meses
    meses = pd.period_range(INICIO, FIM, freq="M").strftime("%Y-%m")
    idx = pd.MultiIndex.from_product([f["uf"].unique(), f["categoria"].unique(), meses],
                                     names=["uf", "categoria", "mes"])
    f = f.set_index(["uf", "categoria", "mes"]).reindex(idx).reset_index()
    f = f.sort_values(["uf", "categoria", "mes"]).reset_index(drop=True)
    g = f.groupby(["uf", "categoria"])
    f["emplac_bruto"] = g["frota"].diff()
    # mês sem arquivo publicado, ou mês seguinte a ele: variação não observável
    f["lacuna"] = f["frota"].isna() | g["frota"].shift(1).isna()

    x = f["emplac_bruto"]
    # nível local: mediana móvel centrada de 13 meses (robusta a meses atípicos)
    med = x.groupby([f["uf"], f["categoria"]]).transform(
        lambda v: v.rolling(13, center=True, min_periods=6).median())
    # Anomalia administrativa (baixas em lote, recadastramentos, compensações): variação
    # negativa, abaixo de 25% ou acima de 3 vezes o nível local. Fevereiro e meses com
    # feriados ficam tipicamente entre 70% e 90% do nível e não são afetados.
    f["outlier"] = x.notna() & ((x < 0.25 * med) | (x > 3 * med))
    # meses sem arquivo também são imputados pelo nível local
    f["emplac"] = x.mask(f["outlier"] | f["lacuna"]).fillna(med.where(f["outlier"] | f["lacuna"]))
    f["emplac"] = f.groupby(["uf", "categoria"])["emplac"].transform(
        lambda v: v.interpolate(limit_direction="both"))
    f = f[f["mes"] > INICIO].copy()  # o primeiro mês não tem variação
    log = f[f["outlier"]][["uf", "categoria", "mes", "emplac_bruto", "emplac"]]
    cols = ["uf", "categoria", "mes", "frota", "emplac_bruto", "emplac", "outlier", "lacuna"]
    return f[cols], log


def calendario() -> pd.DataFrame:
    """Dias úteis por mês (segunda a sexta, menos feriados nacionais)."""
    dias = pd.date_range(f"{INICIO}-01", pd.Period(FIM).end_time.normalize(), freq="D")
    fer = holidays.Brazil(years=range(dias.year.min(), dias.year.max() + 1))
    util = (dias.weekday < 5) & ~dias.isin(pd.to_datetime(list(fer.keys())))
    c = pd.DataFrame({"mes": dias.strftime("%Y-%m"), "util": util}).groupby("mes", as_index=False)["util"].sum()
    c = c.rename(columns={"util": "dias_uteis"})
    c["mes_ano"] = c["mes"].str[5:].astype(int)
    c["dias_uteis_normal"] = c.groupby("mes_ano")["dias_uteis"].transform("mean")
    c["feriados"] = [sum(1 for d in fer if d.strftime("%Y-%m") == m and d.weekday() < 5) for m in c["mes"]]
    return c


def indicador_economico(bcb: pd.DataFrame) -> pd.DataFrame:
    """z econômico: média de três componentes padronizados de forma expandida
    (só com o passado, sem olhar o futuro):
      + confiança do consumidor;
      − taxa de juros do financiamento de veículos;
      + crescimento real em 12 meses das concessões de crédito para veículos.
    """
    b = bcb.sort_values("mes").copy()
    b["ipca_indice"] = (1 + b["ipca"] / 100).cumprod()
    b["credito_real"] = b["concessoes_veic_pf"] / b["ipca_indice"]
    b["credito_real_12m"] = np.log(b["credito_real"].rolling(12).sum()).diff(12)

    def zexp(s):
        m = s.expanding(min_periods=24).mean()
        d = s.expanding(min_periods=24).std()
        return (s - m) / d

    comp = pd.DataFrame({"c_icc": zexp(b["icc"]), "c_juros": -zexp(b["juros_veic_pf"]),
                         "c_credito": zexp(b["credito_real_12m"])})
    b["z_eco"] = comp.mean(axis=1, skipna=False)
    for lag in (1, 2, 3):
        b[f"z_eco_l{lag}"] = b["z_eco"].shift(lag)
    return b


def montar_base() -> pd.DataFrame:
    frota = pd.read_csv(PROCESSED / "frota_uf_tipo.csv", dtype={"mes": str})
    bcb = pd.read_csv(PROCESSED / "bcb_mensal.csv", dtype={"mes": str})
    clima = pd.read_csv(PROCESSED / "clima_mensal.csv", dtype={"mes": str})

    emp, log = emplacamentos(frota)
    log.to_csv(PROCESSED / "log_outliers_emplacamentos.csv", index=False)
    cal = calendario()
    eco = indicador_economico(bcb)

    base = (emp.merge(cal, on="mes", how="left")
               .merge(clima, on=["mes", "uf"], how="left")
               .merge(eco, on="mes", how="left"))
    base["ano"] = base["mes"].str[:4].astype(int)
    base["regiao"] = base["uf"].map(REGIAO_UF)
    base = base.sort_values(["categoria", "uf", "mes"]).reset_index(drop=True)
    base.to_csv(PROCESSED / "base_modelo.csv", index=False)
    return base


if __name__ == "__main__":
    b = montar_base()
    print(b.shape, b["mes"].min(), b["mes"].max())

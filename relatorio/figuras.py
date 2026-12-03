"""Gera as figuras do relatório (tons de cinza, padrão acadêmico)."""
import sys
sys.path.insert(0, ".")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from src.config import ORDEM_CATEGORIAS, PROCESSED
from src.modelo import calibrar

plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#444", "axes.linewidth": 0.7,
                     "xtick.color": "#333", "ytick.color": "#333", "axes.titlesize": 9.5,
                     "axes.titleweight": "bold", "savefig.dpi": 300})
fmt_mil = matplotlib.ticker.FuncFormatter(lambda x, _: f"{x/1000:,.0f}".replace(",", ".") + " mil" if x else "0")
base = pd.read_csv(PROCESSED / "base_modelo.csv", dtype={"mes": str})

# Figura 2: série nacional por categoria
nac = base.groupby(["categoria", "mes"])[["emplac_bruto", "emplac"]].sum(min_count=1).reset_index()
nac["data"] = pd.to_datetime(nac["mes"])
fig, axs = plt.subplots(3, 2, figsize=(6.3, 6.4))
for ax, cat in zip(axs.flat, ORDEM_CATEGORIAS):
    g = nac[nac.categoria == cat]
    ax.axvspan(pd.Timestamp("2020-03-01"), pd.Timestamp("2021-12-31"), color="#ececec", lw=0)
    ax.plot(g.data, g.emplac_bruto, color="#b0b0b0", lw=0.8, label="variação bruta da frota")
    ax.plot(g.data, g.emplac, color="black", lw=1.0, label="série tratada")
    ax.set_title(cat, loc="left")
    ax.yaxis.set_major_formatter(fmt_mil)
    ax.tick_params(labelsize=7.5)
    ax.grid(axis="y", color="#e5e5e5", lw=0.5)
axs.flat[-1].axis("off")
h, l = axs.flat[0].get_legend_handles_labels()
axs.flat[-1].legend(h + [matplotlib.patches.Patch(color="#ececec")], l + ["pandemia (fora da calibração)"],
                    loc="center", frameon=False, fontsize=8.5)
fig.tight_layout()
fig.savefig("relatorio/fig2_series.png")

# Figura 3: índice sazonal nacional (calibração para 2025), ponderado pelo volume das UFs
cal = calibrar(base, 2025)
vol = base[base.ano == 2024].groupby(["categoria", "uf"]).emplac.sum().rename("vol").reset_index()
S = cal.sazonal.merge(vol, on=["categoria", "uf"])
S = S.assign(x=S.S * S.vol).groupby(["categoria", "mes_ano"]).apply(lambda d: d.x.sum() / d.vol.sum(), include_groups=False).unstack(0)
fig, ax = plt.subplots(figsize=(6.3, 2.9))
estilos = {"Automóveis": ("black", "-", "o"), "Comerciais leves": ("#555", "--", "s"),
           "Motocicletas": ("#888", "-", "^"), "Caminhões": ("#333", ":", "D")}
for cat, (c, ls, mk) in estilos.items():
    ax.plot(range(1, 13), S[cat], color=c, ls=ls, marker=mk, ms=3.5, lw=1.1, label=cat)
ax.axhline(1, color="#999", lw=0.6)
ax.set_xticks(range(1, 13), ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"])
ax.set_ylabel("índice sazonal S")
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}".replace(".", ",")))
ax.grid(axis="y", color="#e5e5e5", lw=0.5)
ax.legend(ncol=4, frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, 1.13))
fig.tight_layout()
fig.savefig("relatorio/fig3_sazonal.png")

# Figura 4: resultados do teste (ex ante)
r = pd.read_csv(PROCESSED / "backtest_resumo_ex_ante.csv").set_index("categoria").reindex(ORDEM_CATEGORIAS)
fig, axs = plt.subplots(1, 2, figsize=(6.3, 2.8))
x = np.arange(len(r)); w = 0.38
for ax, (ch, cb, tit, pct) in zip(axs, [("wape_heur", "wape_base", "Erro do formato do ano (WAPE, %)", False),
                                        ("efic_heur", "efic_base", "Eficiência da alocação", True)]):
    vh, vb = r[ch] * (100 if pct else 1), r[cb] * (100 if pct else 1)
    ax.bar(x - w / 2, vh, w, color="black", label="Heurística")
    ax.bar(x + w / 2, vb, w, color="#b5b5b5", label="Repetir ano anterior")
    ax.set_xticks(x, ["Autom.", "Com. leves", "Motos", "Caminh.", "Ônibus"], fontsize=7.5)
    ax.set_title(tit + (" (%)" if pct else ""), loc="left")
    ax.grid(axis="y", color="#e5e5e5", lw=0.5)
    for i, (a, b) in enumerate(zip(vh, vb)):
        ax.text(i - w / 2, a + (0.6 if not pct else 1.2), f"{a:.0f}" if pct else f"{a:.1f}".replace(".", ","),
                ha="center", fontsize=6.5)
axs[0].legend(frameon=False, fontsize=7.5, loc="upper left")
fig.tight_layout()
fig.savefig("relatorio/fig4_resultados.png")
print("ok")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
matplotlib.rcParams["mathtext.fontset"] = "stix"
eqs = {
 "eq1": r"$\mathrm{IPC}_{c,u,t} = S_{c,u,m(t)} \times F^{\mathrm{cal}}_{c,t} \times F^{\mathrm{clima}}_{c,u,t} \times F^{\mathrm{eco}}_{c,t}$",
 "eq2": r"$F^{\mathrm{cal}}_{c,t} = \left(\dfrac{DU_t}{\overline{DU}_{m(t)}}\right)^{\delta_c}$",
 "eq3": r"$F^{\mathrm{clima}}_{c,u,t} = \exp\left(\beta_c\, A^{\mathrm{temp}}_{u,t} + \rho_c\, A^{\mathrm{chuva}}_{u,t}\right)$",
 "eq4": r"$F^{\mathrm{eco}}_{c,t} = \exp\left(\gamma_c\, z_{t-\ell}\right)$",
 "eq5": r"$S_{c,u,m} = \dfrac{\sum_{a} w_a\, r_{c,u,a,m}}{\sum_{a} w_a}, \qquad w_a = 0{,}5^{\,(Y-1-a)/h}$",
 "eq6": r"$G_{c,u,t} = \mathrm{IPC}_{c,u,t} \times \left(1 - \dfrac{a_{c,u,t}}{T}\right)$",
 "eq7": r"$\mathrm{WAPE} = 100 \times \sum_{t=1}^{12} \left|\hat{p}_t - p_t\right|$",
 "eq8": r"$E = \dfrac{C(\mathrm{regra}) - C(\mathrm{uniforme})}{C(\mathrm{or\acute{a}culo}) - C(\mathrm{uniforme})}, \qquad C(x) = \sum_{t=1}^{12} x_t\, p_t$",
}
for k, e in eqs.items():
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, e, fontsize=13)
    fig.savefig(f"{k}.png", dpi=300, bbox_inches="tight", pad_inches=0.03, facecolor="white")
    plt.close(fig)
print("ok")

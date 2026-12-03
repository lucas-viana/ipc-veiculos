"""Seleção da variante da heurística em anos de validação (2017–2019).

Os anos de teste (2023–2025) não são usados aqui. Regra de escolha, fixada antes de
olhar o teste: maior eficiência de alocação entre as variantes que reduzem o WAPE em
pelo menos 5% em relação à referência ingênua (repetir o ano anterior).
Categoria Ônibus fora da seleção (contagens pequenas, série muito ruidosa).
"""
import itertools

import pandas as pd

from .config import PROCESSED
from .modelo import avaliar, calibrar, resumo

ANOS_VALIDACAO = [2017, 2018, 2019]


def rodar(base: pd.DataFrame) -> pd.DataFrame:
    res = []
    for metodo, mv, tend in itertools.product(["participacao", "media_movel"],
                                              [None, 3.0, 1.5, 1.0, 0.5], [0.0, 0.5, 1.0]):
        calibs = {a: calibrar(base, a, metodo_s=metodo, meia_vida=mv, tendencia=tend) for a in ANOS_VALIDACAO}
        bt, _ = avaliar(base, ANOS_VALIDACAO, modo="ex_ante", calibs=calibs)
        bt = bt[bt["categoria"] != "Ônibus"]
        r = resumo(bt)
        w = r["n"] / r["n"].sum()
        linha = {"metodo_s": metodo, "meia_vida": mv if mv else "todos", "tendencia": tend}
        for c in ["efic_heur", "efic_base", "wape_heur", "wape_base", "topk_heur", "topk_base"]:
            linha[c] = float((r[c] * w).sum())
        res.append(linha)
    v = pd.DataFrame(res)
    v["elegivel"] = v["wape_heur"] <= 0.95 * v["wape_base"]
    v["escolhida"] = False
    eleg = v[v["elegivel"]]
    if len(eleg):
        v.loc[eleg["efic_heur"].idxmax(), "escolhida"] = True
    v = v.sort_values("efic_heur", ascending=False)
    v.to_csv(PROCESSED / "validacao_variantes.csv", index=False)
    return v


if __name__ == "__main__":
    base = pd.read_csv(PROCESSED / "base_modelo.csv", dtype={"mes": str})
    print(rodar(base).round(3).to_string(index=False))

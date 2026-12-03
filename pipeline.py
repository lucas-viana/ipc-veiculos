"""Executa o pipeline completo: limpeza → transformação → modelagem.

A coleta (src/coleta.py) é separada porque depende de acesso à internet;
os arquivos brutos já coletados estão em data/raw/.

Uso:  python pipeline.py
"""
from src.config import ANOS_TESTE, PROCESSED
from src.limpeza import limpar_bcb, limpar_clima, limpar_senatran
from src.modelo import avaliar, resumo
from src.transformacao import montar_base
from src.validacao import rodar as validar


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    print("1/3 Limpeza")
    print("   frota:", limpar_senatran().shape)
    print("   bcb:  ", limpar_bcb().shape)
    print("   clima:", limpar_clima().shape)

    print("2/3 Transformação")
    base = montar_base()
    print("   base: ", base.shape, base["mes"].min(), "a", base["mes"].max())

    print("3/3 Modelagem: seleção da variante (validação 2017–2019) e backtest (teste 2023–2025)")
    v = validar(base)
    print("   variante escolhida:", v[v["escolhida"]][["metodo_s", "meia_vida", "tendencia"]].to_dict("records"))
    coefs = []
    for modo in ("ex_ante", "ex_post"):
        bt, calibs = avaliar(base, ANOS_TESTE, modo=modo)
        bt.to_csv(PROCESSED / f"backtest_{modo}.csv", index=False)
        r = resumo(bt)
        r.to_csv(PROCESSED / f"backtest_resumo_{modo}.csv", index=False)
        print(f"   {modo}:")
        print(r[["categoria", "efic_heur", "efic_base", "topk_heur", "topk_base",
                 "wape_heur", "wape_base", "captura_heur", "captura_base", "n"]].round(3).to_string(index=False))
        if modo == "ex_post":
            for ano, c in calibs.items():
                coefs.append(c.coef.assign(ano_planejado=ano, defasagem=c.defasagem))
    import pandas as pd
    pd.concat(coefs).to_csv(PROCESSED / "coeficientes.csv", index=False)


if __name__ == "__main__":
    main()

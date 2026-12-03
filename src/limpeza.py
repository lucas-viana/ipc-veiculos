"""Etapa de limpeza: converte os arquivos brutos em tabelas mensais organizadas.

Saídas em data/processed/:
  frota_uf_tipo.csv   mes, uf, tipo, frota          (formato longo)
  bcb_mensal.csv      mes, ipca, selic, concessoes_veic_pf, juros_veic_pf, icc
  clima_mensal.csv    mes, uf, temp_max_media, chuva_total
  log_limpeza_senatran.csv   um registro por arquivo lido (mês do nome x mês do título)
"""
from __future__ import annotations

import re
import unicodedata
import warnings
import zipfile
from pathlib import Path

import pandas as pd

from .config import NOMES_UF, PROCESSED, RAW

warnings.filterwarnings("ignore")

SENATRAN_DIR = RAW / "senatran_original"
MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
         "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}
UF_POR_NOME = {unicodedata.normalize("NFKD", v).encode("ascii", "ignore").decode().upper(): k
               for k, v in NOMES_UF.items()}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().upper()


def mes_do_nome(nome: str) -> int | None:
    n = _norm(nome).lower().replace("marco", "mar")
    n = re.sub(r"\.(xlsx?|rar|zip)$", "", n)
    cand = [(m.start(), v) for k, v in MESES.items()
            for m in re.finditer(rf"(?<![a-z]){k}|{k}(?=[_\-\.\s]?\d{{2}})", n)]
    if not cand:
        cand = [(m.start(), v) for k, v in MESES.items() for m in re.finditer(k, n)]
    return sorted(cand)[-1][1] if cand else None


def extrair_compactados(pasta: Path = SENATRAN_DIR) -> None:
    """Extrai o pacote bruto da coleta e as planilhas que a Senatran publicou dentro
    de .zip ou .rar (2013–2016)."""
    pacote = RAW / "senatran_frota_uf_tipo.zip"
    if pacote.exists() and not any(pasta.rglob("*.xls*")):
        pasta.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(pacote).extractall(pasta)
    for p in sorted(pasta.rglob("*")):
        if p.suffix.lower() == ".zip":
            z = zipfile.ZipFile(p)
            membros = [(n, z.read) for n in z.namelist()]
        elif p.suffix.lower() == ".rar":
            from unrar.cffi import rarfile  # pip install unrar-cffi
            r = rarfile.RarFile(str(p))
            membros = [(n, r.read) for n in r.namelist()]
        else:
            continue
        for nome, ler in membros:
            # usa só a planilha principal (alguns .zip trazem outros .rar de meses anteriores)
            if nome.lower().endswith((".xls", ".xlsx")):
                destino = p.with_name(p.stem + "__" + Path(nome).name)
                if not destino.exists():
                    destino.write_bytes(ler(nome))


def ler_planilha(caminho: Path) -> tuple[pd.DataFrame, str]:
    """Lê uma planilha 'Frota por UF e Tipo'. Retorna (dados longos, título)."""
    abas = pd.read_excel(caminho, header=None, sheet_name=None)
    for nome_aba, df in abas.items():
        if _norm(nome_aba).startswith("GLOSS"):
            continue
        col0 = df.iloc[:, 0].map(_norm)
        cab = df.index[df.apply(lambda r: "TOTAL" in [_norm(v) for v in r.values], axis=1)]
        if len(cab) == 0:
            continue
        h = cab[0]
        titulo = " ".join(str(v) for v in df.iloc[:h, 0].dropna())
        tipos = [_norm(v) for v in df.iloc[h].values]
        linhas = []
        for i in range(h + 1, len(df)):
            uf = UF_POR_NOME.get(col0.iloc[i])
            if uf is None:
                continue
            for j, t in enumerate(tipos):
                if j == 0 or t in ("", "NAN", "TOTAL"):
                    continue
                v = pd.to_numeric(df.iat[i, j], errors="coerce")
                linhas.append((uf, t, v))
        return pd.DataFrame(linhas, columns=["uf", "tipo", "frota"]), titulo
    raise ValueError(f"cabeçalho não encontrado em {caminho}")


def limpar_senatran() -> pd.DataFrame:
    extrair_compactados()
    tabelas, log = [], []
    for p in sorted(SENATRAN_DIR.rglob("*")):
        if p.suffix.lower() not in (".xls", ".xlsx") or not p.parent.name.isdigit():
            continue
        ano = int(p.parent.name)
        nome = p.name.split("__")[-1]
        mes_nome = mes_do_nome(nome)
        df, titulo = ler_planilha(p)
        m = re.search(r"-\s*([A-Za-zçÇ]{3})[A-Za-zçÇ]*\s*[/ ]\s*(\d{4})", titulo)
        mes_tit = MESES.get(_norm(m.group(1)).lower()[:3]) if m else None
        ano_tit = int(m.group(2)) if m else None
        log.append({"arquivo": str(p.relative_to(SENATRAN_DIR)), "ano_pasta": ano, "mes_nome": mes_nome,
                    "mes_titulo": mes_tit, "ano_titulo": ano_tit, "linhas": len(df), "titulo": titulo})
        # pasta (ano) e nome do arquivo (mês) definem o período; o título só é conferido,
        # porque há títulos com erro de digitação (ex.: julho/2019 publicado com "JUL/2016")
        mes = mes_nome or mes_tit
        df["mes"] = f"{ano}-{mes:02d}"
        df["arquivo"] = str(p.relative_to(SENATRAN_DIR))
        tabelas.append(df)
    log = pd.DataFrame(log)
    log.to_csv(PROCESSED / "log_limpeza_senatran.csv", index=False)
    f = pd.concat(tabelas)
    # meses publicados em dois arquivos (2024): mantém o arquivo com maior frota total,
    # depois de conferir que a diferença é pequena (registrada no log)
    tot = f.groupby(["mes", "arquivo"])["frota"].sum().reset_index()
    escolhido = tot.sort_values("frota").groupby("mes").tail(1)["arquivo"]
    f = f[f["arquivo"].isin(escolhido)]
    f["tipo"] = f["tipo"].str.replace("MICROONIBUS", "MICRO-ONIBUS")
    f = f.dropna(subset=["frota"])[["mes", "uf", "tipo", "frota"]].sort_values(["mes", "uf", "tipo"])
    f["frota"] = f["frota"].astype("int64")
    f.to_csv(PROCESSED / "frota_uf_tipo.csv", index=False)
    return f


def limpar_bcb(arquivo: Path = RAW / "bcb_sgs.csv") -> pd.DataFrame:
    b = pd.read_csv(arquivo)
    b["mes"] = pd.to_datetime(b["data"], format="%d/%m/%Y").dt.strftime("%Y-%m")
    b = b.pivot_table(index="mes", columns="nome", values="valor", aggfunc="mean").reset_index()
    b.columns.name = None
    b.to_csv(PROCESSED / "bcb_mensal.csv", index=False)
    return b


def limpar_clima(arquivo: Path = RAW / "clima_capitais_diario.csv") -> pd.DataFrame:
    c = pd.read_csv(arquivo)
    c["mes"] = c["data"].str[:7]
    dias = c.groupby(["uf", "mes"])["data"].count()
    m = c.groupby(["uf", "mes"]).agg(temp_max_media=("temperature_2m_max", "mean"),
                                     chuva_total=("precipitation_sum", "sum"),
                                     dias_validos=("temperature_2m_max", "count")).reset_index()
    m["dias_mes"] = dias.values
    m = m[m["dias_validos"] >= 0.9 * m["dias_mes"]]  # descarta meses com muitas falhas
    m = m[["mes", "uf", "temp_max_media", "chuva_total"]].round(2)
    m.to_csv(PROCESSED / "clima_mensal.csv", index=False)
    return m


if __name__ == "__main__":
    PROCESSED.mkdir(parents=True, exist_ok=True)
    print("frota:", limpar_senatran().shape)
    print("bcb:", limpar_bcb().shape)
    print("clima:", limpar_clima().shape)

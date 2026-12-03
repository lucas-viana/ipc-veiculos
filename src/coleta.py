"""Etapa de coleta.

Baixa as três fontes públicas usadas pela heurística e grava os arquivos
brutos em data/raw/, sem nenhuma alteração de conteúdo:

* Senatran: planilhas mensais "Frota por UF e Tipo de Veículo" (2013 em diante);
* Banco Central (SGS): IPCA, Selic, crédito e juros para veículos, confiança do consumidor;
* Open-Meteo (reanálise ERA5): temperatura máxima e chuva diárias das 27 capitais,
  agregadas por mês.

Uso:  python -m src.coleta  [--so senatran|bcb|clima]
"""
from __future__ import annotations

import argparse
import re
import time
import unicodedata
import zipfile
from html.parser import HTMLParser

import pandas as pd
import requests

from .config import CAPITAIS, FIM, INICIO, RAW, RAW_SENATRAN, SERIES_BCB

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Mozilla/5.0 (trabalho academico IFSULDEMINAS)"

BASE_SENATRAN = "https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-Senatran/frota-de-veiculos-{ano}"
MESES = {
    "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
}


def _sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self._href, self._txt = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._txt = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._txt.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.links.append((" ".join(self._txt).strip(), self._href))
            self._href = None


def mes_do_arquivo(nome: str) -> int | None:
    """Extrai o mês do nome do arquivo (os nomes da Senatran não têm padrão fixo)."""
    n = _sem_acento(nome)
    for chave, mes in MESES.items():
        if re.search(rf"(^|[_\-\s]){chave}", n.replace("marco", "mar")):
            return mes
    return None


def coleta_senatran() -> None:
    RAW_SENATRAN.mkdir(parents=True, exist_ok=True)
    ano_ini, ano_fim = int(INICIO[:4]), int(FIM[:4])
    for ano in range(ano_ini, ano_fim + 1):
        html = SESSION.get(BASE_SENATRAN.format(ano=ano), timeout=60).text
        p = _Links()
        p.feed(html)
        alvos = [h for t, h in p.links if re.search(r"UF", t) and re.search(r"tipo", t, re.I)
                 and "munic" not in h.lower()]
        for url in alvos:
            nome = url.rstrip("/").replace("/@@download/file", "").split("/")[-1]
            mes = mes_do_arquivo(nome)
            if mes is None:
                print(f"  ignorado (mês não identificado): {nome}")
                continue
            ext = nome.rsplit(".", 1)[-1].lower()
            destino = RAW_SENATRAN / f"frota_uf_tipo_{ano}_{mes:02d}.{ext}"
            if destino.exists():
                continue
            destino.write_bytes(SESSION.get(url, timeout=120).content)
            print(f"  {destino.name}")
            time.sleep(0.5)
    # empacota os arquivos originais, como guardados no repositório
    with zipfile.ZipFile(RAW / "senatran_frota_uf_tipo.zip", "w") as z:
        for f in sorted(RAW_SENATRAN.rglob("*")):
            if f.is_file() and "__" not in f.name:
                z.write(f, f.relative_to(RAW_SENATRAN))


def coleta_bcb() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    ini = f"01/{INICIO[5:]}/{INICIO[:4]}"
    fim = f"28/{FIM[5:]}/{FIM[:4]}"
    tabelas = []
    for codigo, nome in SERIES_BCB.items():
        url = (f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
               f"?formato=json&dataInicial={ini}&dataFinal={fim}")
        df = pd.DataFrame(SESSION.get(url, timeout=60).json())
        df["data"] = pd.to_datetime(df["data"], format="%d/%m/%Y").dt.strftime("%Y-%m")
        tabelas.append(df.rename(columns={"valor": nome}).set_index("data")[nome])
    pd.concat(tabelas, axis=1).reset_index().to_csv(RAW / "bcb_sgs.csv", index=False)
    print("  bcb_sgs.csv")


def coleta_clima() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    linhas = []
    for uf, (cidade, lat, lon) in CAPITAIS.items():
        url = ("https://archive-api.open-meteo.com/v1/archive"
               f"?latitude={lat}&longitude={lon}&start_date={INICIO}-01&end_date={FIM}-28"
               "&daily=temperature_2m_max,precipitation_sum&timezone=America%2FSao_Paulo")
        d = SESSION.get(url, timeout=120).json()["daily"]
        df = pd.DataFrame(d)
        df["mes"] = df["time"].str[:7]
        m = df.groupby("mes").agg(temp_max_media=("temperature_2m_max", "mean"),
                                  chuva_total=("precipitation_sum", "sum")).reset_index()
        m.insert(0, "uf", uf)
        linhas.append(m)
        time.sleep(1)
    pd.concat(linhas).round(2).to_csv(RAW / "clima_capitais.csv", index=False)
    print("  clima_capitais.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--so", choices=["senatran", "bcb", "clima"])
    a = ap.parse_args()
    for nome, f in [("senatran", coleta_senatran), ("bcb", coleta_bcb), ("clima", coleta_clima)]:
        if a.so in (None, nome):
            print(f"Coletando {nome}...")
            f()

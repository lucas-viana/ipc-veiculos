"""Configurações compartilhadas pelo pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
RAW_SENATRAN = RAW / "senatran"

# Período analisado (a série da Senatran por UF e tipo começa em 2013)
INICIO = "2013-01"
FIM = "2026-10"

# Anos de teste do backtest (origem móvel) e período atípico da pandemia
ANOS_TESTE = [2023, 2024, 2025]
PANDEMIA = ("2020-03", "2021-12")

# Séries do Sistema Gerenciador de Séries Temporais (SGS) do Banco Central
SERIES_BCB = {
    433: "ipca",                  # IPCA, variação mensal (%)
    4189: "selic",                # Selic acumulada no mês, anualizada (% a.a.)
    20673: "concessoes_veic_pf",  # Concessões de crédito livre PF, aquisição de veículos (R$ milhões)
    20749: "juros_veic_pf",       # Taxa média de juros PF, aquisição de veículos (% a.a.)
    4393: "icc",                  # Índice de Confiança do Consumidor
}

# Tipos de veículo da Senatran agrupados nas categorias da heurística
CATEGORIAS = {
    "AUTOMOVEL": "Automóveis",
    "CAMINHONETE": "Comerciais leves",
    "CAMIONETA": "Comerciais leves",
    "UTILITARIO": "Comerciais leves",
    "MOTOCICLETA": "Motocicletas",
    "MOTONETA": "Motocicletas",
    "CICLOMOTOR": "Motocicletas",
    "CAMINHAO": "Caminhões",
    "CAMINHAO TRATOR": "Caminhões",
    "ONIBUS": "Ônibus",
    "MICRO-ONIBUS": "Ônibus",
    "MICROONIBUS": "Ônibus",
}
ORDEM_CATEGORIAS = ["Automóveis", "Comerciais leves", "Motocicletas", "Caminhões", "Ônibus"]

# Capitais usadas como ponto de referência climática de cada UF (latitude, longitude)
CAPITAIS = {
    "AC": ("Rio Branco", -9.97, -67.81), "AL": ("Maceió", -9.67, -35.74),
    "AP": ("Macapá", 0.03, -51.07), "AM": ("Manaus", -3.12, -60.02),
    "BA": ("Salvador", -12.97, -38.50), "CE": ("Fortaleza", -3.73, -38.53),
    "DF": ("Brasília", -15.79, -47.88), "ES": ("Vitória", -20.32, -40.34),
    "GO": ("Goiânia", -16.68, -49.25), "MA": ("São Luís", -2.53, -44.30),
    "MT": ("Cuiabá", -15.60, -56.10), "MS": ("Campo Grande", -20.44, -54.65),
    "MG": ("Belo Horizonte", -19.92, -43.94), "PA": ("Belém", -1.46, -48.49),
    "PB": ("João Pessoa", -7.12, -34.86), "PR": ("Curitiba", -25.43, -49.27),
    "PE": ("Recife", -8.05, -34.88), "PI": ("Teresina", -5.09, -42.80),
    "RJ": ("Rio de Janeiro", -22.91, -43.17), "RN": ("Natal", -5.79, -35.21),
    "RS": ("Porto Alegre", -30.03, -51.23), "RO": ("Porto Velho", -8.76, -63.90),
    "RR": ("Boa Vista", 2.82, -60.67), "SC": ("Florianópolis", -27.60, -48.55),
    "SP": ("São Paulo", -23.55, -46.63), "SE": ("Aracaju", -10.91, -37.07),
    "TO": ("Palmas", -10.18, -48.33),
}
NOMES_UF = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
    "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}
REGIAO_UF = {
    "AC": "Norte", "AP": "Norte", "AM": "Norte", "PA": "Norte", "RO": "Norte", "RR": "Norte", "TO": "Norte",
    "AL": "Nordeste", "BA": "Nordeste", "CE": "Nordeste", "MA": "Nordeste", "PB": "Nordeste",
    "PE": "Nordeste", "PI": "Nordeste", "RN": "Nordeste", "SE": "Nordeste",
    "DF": "Centro-Oeste", "GO": "Centro-Oeste", "MT": "Centro-Oeste", "MS": "Centro-Oeste",
    "ES": "Sudeste", "MG": "Sudeste", "RJ": "Sudeste", "SP": "Sudeste",
    "PR": "Sul", "RS": "Sul", "SC": "Sul",
}

const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell,
  AlignmentType, WidthType, BorderStyle, Header, PageNumber, PageBreak, Tab,
  TabStopType, HeadingLevel, VerticalAlign,
} = require("docx");

const pages = fs.existsSync("pages.json") ? JSON.parse(fs.readFileSync("pages.json", "utf8")) : {};
const LINKS = JSON.parse(fs.readFileSync("links.json", "utf8"));
const TEXT_W = 9071; // A4 (11906) - 3 cm - 2 cm
const FONT = "Arial";

// ---------- marcação inline: **negrito**, *itálico*, ^{sobrescrito}, _{subscrito}
function runs(text, base = {}) {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|\^\{[^}]+\}|_\{[^}]+\})/).filter(Boolean);
  return parts.map((p) => {
    if (p.startsWith("**")) return new TextRun({ ...base, text: p.slice(2, -2), bold: true });
    if (p.startsWith("*")) return new TextRun({ ...base, text: p.slice(1, -1), italics: true });
    if (p.startsWith("^{")) return new TextRun({ ...base, text: p.slice(2, -1), superScript: true });
    if (p.startsWith("_{")) return new TextRun({ ...base, text: p.slice(2, -1), subScript: true });
    return new TextRun({ ...base, text: p });
  });
}

const body = (t) => new Paragraph({
  children: runs(t), alignment: AlignmentType.JUSTIFIED,
  indent: { firstLine: 709 }, spacing: { line: 360, before: 0, after: 0 },
});
const semRecuo = (t) => new Paragraph({
  children: runs(t), alignment: AlignmentType.JUSTIFIED, spacing: { line: 360, before: 0, after: 0 },
});
const alinea = (t) => new Paragraph({
  children: (() => { const [l, rest] = t.split("\t"); return [new TextRun(l), new TextRun({ children: [new Tab()] }), ...runs(rest)]; })(),
  alignment: AlignmentType.JUSTIFIED,
  indent: { left: 1134, hanging: 425 }, spacing: { line: 360, before: 0, after: 0 },
});
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const centerTitle = (t) => new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 0, after: 360, line: 360 },
  children: [new TextRun({ text: t, bold: true })],
});
const blank = (before = 0) => new Paragraph({ spacing: { before, after: 0 }, children: [] });
const pageBreak = () => new Paragraph({ children: [new PageBreak()] });

const caption = (t) => new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 240, after: 60, line: 240 },
  keepNext: true, children: runs(t, { size: 20 }),
});
const fonte = (t = "Fonte: Elaborado pelos autores (2026).") => new Paragraph({
  alignment: AlignmentType.LEFT, spacing: { before: 60, after: 240, line: 240 },
  children: runs(t, { size: 20 }),
});

function pngSize(f) { const b = fs.readFileSync(f); return [b.readUInt32BE(16), b.readUInt32BE(20)]; }
const figura = (arq, larguraPx = 600) => {
  const [w, h] = pngSize(arq);
  return new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 0, after: 0 }, keepNext: true,
    children: [new ImageRun({ type: "png", data: fs.readFileSync(arq), transformation: { width: larguraPx, height: Math.round(larguraPx * h / w) } })],
  });
};
const equation = (n) => {
  const f = `eq${n}.png`, [w, h] = pngSize(f);
  return new Paragraph({
    tabStops: [{ type: TabStopType.CENTER, position: TEXT_W / 2 }, { type: TabStopType.RIGHT, position: TEXT_W }],
    spacing: { before: 160, after: 160 },
    children: [new TextRun({ children: [new Tab()] }),
      new ImageRun({ type: "png", data: fs.readFileSync(f), transformation: { width: Math.round(w * 96 / 300), height: Math.round(h * 96 / 300) } }),
      new TextRun({ children: [new Tab(), `(${n})`] })],
  });
};

// ---------- quadro (todas as bordas) e tabela (padrão IBGE: só linhas horizontais)
const L = { style: BorderStyle.SINGLE, size: 4, color: "000000" };
const N = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function grade(headers, rows, widths, tipo) {
  const ultima = rows.length - 1;
  const cell = (t, w, cab, i, j) => {
    let borders;
    if (tipo === "quadro") borders = { top: L, bottom: L, left: L, right: L };
    else borders = { top: cab ? L : N, bottom: cab || i === ultima ? L : N, left: N, right: N };
    return new TableCell({
      borders, width: { size: w, type: WidthType.DXA },
      margins: { top: 50, bottom: 50, left: 90, right: 90 }, verticalAlign: VerticalAlign.CENTER,
      children: [new Paragraph({
        spacing: { line: 240, before: 0, after: 0 },
        alignment: cab ? AlignmentType.CENTER : (tipo === "tabela" && j > 0 ? AlignmentType.RIGHT : AlignmentType.LEFT),
        children: runs(t, { size: 20, bold: cab }),
      })],
    });
  };
  return new Table({
    width: { size: TEXT_W, type: WidthType.DXA }, columnWidths: widths,
    rows: [
      new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, j) => cell(h, widths[j], true, -1, j)) }),
      ...rows.map((r, i) => new TableRow({ cantSplit: true, children: r.map((c, j) => cell(c, widths[j], false, i, j)) })),
    ],
  });
}
const quadro = (h, r, w) => grade(h, r, w, "quadro");
const tabela = (h, r, w) => grade(h, r, w, "tabela");

// ---------- sumário
const sumEntry = (t, primary) => new Paragraph({
  tabStops: [{ type: TabStopType.RIGHT, position: TEXT_W, leader: "dot" }],
  spacing: { line: 360, before: 0, after: 0 },
  children: [new TextRun({ text: t, bold: primary }), new TextRun({ children: [new Tab(), String(pages[t] ?? "0")], bold: primary })],
});

// =====================================================================
const autores = ["Lucas Viana da Silva", "Letícia Isabela de Carvalho", "Aryane Cassemiro", "Guilherme Henrique Tassinari"];
const tituloCaps = "HEURÍSTICA DE PROPENSÃO DE COMPRA DE VEÍCULOS";
const subtitulo = "calendário, clima e economia aplicados a dados abertos de emplacamentos no Brasil";
const centro = (t, opts = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: 360, ...(opts.spacing || {}) }, children: [new TextRun({ text: t, bold: !!opts.bold })] });

const capa = [
  ...["INSTITUTO FEDERAL DE EDUCAÇÃO, CIÊNCIA E TECNOLOGIA DO SUL DE MINAS GERAIS", "CAMPUS MACHADO", "BACHARELADO EM SISTEMAS DE INFORMAÇÃO"].map((t) => centro(t, { bold: true })),
  blank(1800),
  ...autores.map((a) => centro(a.toUpperCase())),
  centro(tituloCaps + ":", { bold: true, spacing: { before: 2600 } }),
  centro(subtitulo),
  centro("MACHADO", { bold: true, spacing: { before: 4300 } }),
  centro("2026", { bold: true }),
];

const folhaRosto = [
  ...autores.map((a) => centro(a.toUpperCase())),
  centro(tituloCaps + ":", { bold: true, spacing: { before: 3400 } }),
  centro(subtitulo),
  new Paragraph({
    alignment: AlignmentType.JUSTIFIED, indent: { left: 4536 }, spacing: { before: 1200, line: 240 },
    children: [new TextRun("Trabalho final apresentado à disciplina de Ciência de Dados do curso de Bacharelado em Sistemas de Informação do Instituto Federal de Educação, Ciência e Tecnologia do Sul de Minas Gerais – Campus Machado, como requisito parcial para avaliação.")],
  }),
  new Paragraph({ alignment: AlignmentType.JUSTIFIED, indent: { left: 4536 }, spacing: { before: 240, line: 240 }, children: [new TextRun("Professor: Dr. Emerson A. Carvalho.")] }),
  centro("MACHADO", { bold: true, spacing: { before: 3300 } }),
  centro("2026", { bold: true }),
];

const SECOES = [
  ["1 INTRODUÇÃO", true],
  ["2 HEURÍSTICA REFORMULADA", true], ["2.1 Mudança do objeto de análise", false], ["2.2 Índice de Propensão de Compra", false],
  ["2.3 Regra de alocação gulosa", false], ["2.4 Métricas de avaliação", false],
  ["3 COLETA", true], ["4 LIMPEZA", true], ["5 TRANSFORMAÇÃO", true],
  ["5.1 Emplacamentos a partir da frota", false], ["5.2 Variáveis explicativas", false], ["5.3 Conjunto de dados final", false],
  ["6 MODELAGEM", true], ["6.1 Calibração dos fatores", false], ["6.2 Seleção da variante em anos de validação", false], ["6.3 Coeficientes estimados", false],
  ["7 RESULTADOS", true], ["7.1 Desempenho nos anos de teste", false], ["7.2 Dashboard de dados", false],
  ["8 CONSIDERAÇÕES FINAIS", true], ["REFERÊNCIAS", true],
];
const sumario = [centerTitle("SUMÁRIO"), ...SECOES.map(([t, p]) => sumEntry(t, p))];

// ---------- quadros e tabelas
const Q1 = quadro(
  ["Dado", "Fonte", "Granularidade e período", "Uso na heurística"],
  [
    ["Frota de veículos por UF e tipo", "Senatran/Renavam, planilhas mensais (gov.br)", "Mensal, 27 UF, 21 tipos; jan. 2013 a out. 2026", "Emplacamentos (variável de interesse)"],
    ["IPCA, Selic, concessões e juros do crédito para veículos (PF), confiança do consumidor", "Banco Central – SGS, séries 433, 4189, 20673, 20749 e 4393", "Mensal, Brasil; jan. 2012 a nov. 2026", "Fator econômico (F^{eco})"],
    ["Temperatura máxima e precipitação diárias", "Open-Meteo, reanálise ERA5", "Diária, capital de cada UF; jan. 2013 a out. 2026", "Fator climático (F^{clima})"],
    ["Feriados nacionais", "Biblioteca *holidays* (Python)", "Diária", "Dias úteis (F^{cal})"],
  ],
  [2300, 2500, 2271, 2000],
);

const Q2 = quadro(
  ["Problema encontrado", "Tratamento"],
  [
    ["Formatos diferentes ao longo do tempo: .zip (2013), .rar (2015 e 2016), .xls e .xlsx", "Extração automática do conteúdo compactado antes da leitura"],
    ["Nomes de arquivo sem padrão (\"frotaregtipoufjul-2013\", \"Frota_por_UF_e_Tipo-ABR_15\", \"FrotaporUFTipodeveiculoMaro2024\")", "Identificação do mês pelo nome, conferida contra o título interno da planilha"],
    ["Título com erro: arquivo de julho de 2019 com título \"JUL/2016\"", "Mês definido pela pasta e pelo nome; total da frota confirmou que os dados são de 2019"],
    ["Dois arquivos para fevereiro de 2024; um deles tem exatamente o total de dezembro de 2023", "Mantido o arquivo de maior total, coerente com a série; o outro é uma cópia rotulada errado"],
    ["Meses não publicados: abr. e ago. a dez. de 2013, abr. de 2014", "Marcados como lacuna e imputados pelo nível local; excluídos da calibração"],
    ["Linhas de totais e de grandes regiões misturadas às UF", "Mantidas apenas as linhas das 27 UF, identificadas pelo nome"],
  ],
  [4900, 4171],
);

const T1 = tabela(
  ["Categoria", "Senatran (variação da frota)", "Fenabrave", "Diferença"],
  [
    ["Automóveis e comerciais leves", "2.500.537", "2.484.000", "+0,7%"],
    ["Motocicletas", "1.874.436", "1.876.000", "−0,1%"],
  ],
  [3271, 2200, 1800, 1800],
);

const T2 = tabela(
  ["Cálculo de S", "Meia-vida (anos)", "Eficiência", "WAPE (%)", "Top-3"],
  [
    ["Referência: repetir o ano anterior", "–", "64,5%", "14,7", "48,1%"],
    ["Participação no ano", "todos iguais", "49,5%", "12,4", "47,1%"],
    ["Participação no ano", "3,0", "53,0%", "12,6", "49,9%"],
    ["Participação no ano", "1,0", "60,4%", "13,0", "49,3%"],
    ["**Participação no ano (escolhida)**", "**0,5**", "**63,6%**", "**13,6**", "**52,3%**"],
    ["Razão à média móvel 2×12", "todos iguais", "49,7%", "12,3", "47,4%"],
    ["Razão à média móvel 2×12", "0,5", "59,3%", "12,7", "45,8%"],
  ],
  [3071, 1500, 1500, 1500, 1500],
);

const T3 = tabela(
  ["Categoria", "δ dias úteis", "β temperatura (por °C)", "ρ chuva", "γ economia", "R²"],
  [
    ["Automóveis", "1,03", "0,000", "−0,003", "0,015", "0,05"],
    ["Comerciais leves", "1,01", "0,004", "−0,014", "0,010", "0,08"],
    ["Motocicletas", "0,82", "0,001", "−0,001", "0,006", "0,04"],
    ["Caminhões", "0,73", "−0,005", "−0,038", "0,004", "0,02"],
    ["Ônibus", "1,04", "−0,027", "−0,052", "0,007", "0,02"],
  ],
  [2171, 1300, 1700, 1300, 1300, 1300],
);

const T4 = tabela(
  ["Categoria", "WAPE heur. (%)", "WAPE ref. (%)", "Top-3 heur.", "Top-3 ref.", "Efic. heur.", "Efic. ref."],
  [
    ["Automóveis", "16,6", "17,5", "54,6%", "48,7%", "58,5%", "65,0%"],
    ["Comerciais leves", "11,8", "13,7", "64,5%", "61,6%", "66,3%", "71,0%"],
    ["Motocicletas", "10,3", "12,8", "46,2%", "38,4%", "73,2%", "69,2%"],
    ["Caminhões", "21,1", "24,5", "32,8%", "29,4%", "22,1%", "20,4%"],
    ["Ônibus", "33,7", "40,2", "29,5%", "26,8%", "6,0%", "8,4%"],
  ],
  [1871, 1200, 1200, 1200, 1200, 1200, 1200],
);

const Q3 = quadro(
  ["Área", "Elemento", "Função"],
  [
    ["Barra lateral", "Caixas de seleção (*selectbox*)", "Categoria de veículo, UF (ou Brasil) e peso dos anos recentes"],
    ["Barra lateral", "Botões de opção (*radio*)", "Ano planejado (2023 a 2026) e informação disponível: ex ante, ex post ou cenário"],
    ["Barra lateral", "Caixas de marcação (*checkbox*)", "Liga e desliga os fatores calendário, clima e economia"],
    ["Barra lateral", "Controles deslizantes (*slider*)", "Piso e teto do orçamento por mês; anomalias de temperatura, chuva e economia no modo cenário"],
    ["Área principal", "Indicadores (KPIs)", "Emplacamentos no ano, mês de maior propensão, eficiência da alocação e WAPE, com a diferença para a referência"],
    ["Aba Plano do ano", "Gráficos", "Participação mensal real × IPC × referência; alocação gulosa do orçamento"],
    ["Aba Fatores", "Gráfico e tabela", "Decomposição do IPC por mês e coeficientes estimados"],
    ["Aba Backtest", "Gráfico e tabela", "Comparação com a referência em 2023–2025 para todas as categorias"],
    ["Aba Dados", "Gráfico, tabela e botão", "Série histórica, dados filtrados e *download* em CSV"],
  ],
  [1900, 2600, 4571],
);

// ---------- texto
const texto = [
  h1("1 INTRODUÇÃO"),
  body("A proposta inicial deste trabalho previa uma heurística para indicar em quais meses concentrar estoque e promoção de bens de consumo duráveis, combinando clima, indicadores econômicos e o calendário comercial brasileiro. Na revisão da proposta, o professor observou que os dados de vendas de eletrodomésticos e eletroeletrônicos são de acesso restrito, enquanto o comércio de veículos dispõe de dados abertos. A heurística foi, portanto, reformulada para ter como variável de interesse os emplacamentos de veículos novos, mantendo a mesma estrutura de decisão."),
  body("Este relatório descreve a heurística reformulada e as etapas seguintes do projeto: coleta, limpeza, transformação, modelagem e resultados. Os resultados são apresentados em um *dashboard* desenvolvido em Streamlit. O código está disponível em " + LINKS.github + " e o *dashboard* pode ser acessado em " + LINKS.streamlit + "."),

  h1("2 HEURÍSTICA REFORMULADA"),
  h2("2.1 Mudança do objeto de análise"),
  body("O problema de decisão permanece o mesmo: um varejista ou fabricante precisa definir, com antecedência, como distribuir um orçamento limitado de estoque e de ações comerciais entre os meses do ano. O que muda é o produto. No lugar de categorias de eletrodomésticos, a heurística passa a tratar cinco categorias de veículos, agrupadas a partir dos tipos registrados pela Secretaria Nacional de Trânsito (Senatran): automóveis; comerciais leves (caminhonete, camioneta e utilitário); motocicletas (motocicleta, motoneta e ciclomotor); caminhões (caminhão e caminhão-trator); e ônibus (ônibus e micro-ônibus)."),
  body("A troca também alterou a importância esperada de cada fator. Para eletrodomésticos de climatização, a temperatura seria o fator dominante. Para veículos, espera-se efeito pequeno do clima e efeito forte do calendário, porque o emplacamento só ocorre em dias úteis. A queda de emplacamentos em meses com mais feriados é comentada com frequência pelo próprio setor (FERIADOS..., [*s. d.*]). Por isso, a temperatura foi mantida como hipótese a ser testada e a precipitação foi incluída, sobretudo pensando nas motocicletas."),

  h2("2.2 Índice de Propensão de Compra"),
  body("Para cada categoria *c*, unidade da federação *u* e mês *t*, o Índice de Propensão de Compra (IPC) é o produto de um índice sazonal por três fatores de ajuste (Equação 1):"),
  equation(1),
  semRecuo("em que *m(t)* é o mês do ano. Cada fator vale 1 quando não exerce efeito. O fator de calendário compara os dias úteis do mês (*DU_{t}*) com a média histórica de dias úteis daquele mês do ano (Equação 2):"),
  equation(2),
  semRecuo("O fator climático usa as anomalias de temperatura máxima média (em °C) e de chuva (variação relativa) em relação à normal do mês na capital da UF (Equação 3). O fator econômico usa um indicador padronizado *z*, defasado em ℓ meses (Equação 4):"),
  equation(3),
  equation(4),
  semRecuo("O indicador *z* é a média de três componentes padronizados: a confiança do consumidor (sinal positivo), a taxa de juros do financiamento de veículos para pessoas físicas (sinal negativo) e o crescimento real em 12 meses das concessões desse crédito (sinal positivo). A padronização usa apenas os dados disponíveis até cada mês, para não incorporar informação futura."),
  body("O índice sazonal *S* é a média ponderada das razões *r* entre o emplacamento de cada mês e a média mensal do respectivo ano, com pesos que decaem para os anos mais antigos (Equação 5). O parâmetro *h* é a meia-vida, em anos, e *Y* é o ano planejado. A escolha de *h* foi feita com dados, como descrito na Seção 6.2."),
  equation(5),

  h2("2.3 Regra de alocação gulosa"),
  body("O orçamento é dividido em 100 blocos. Cada mês recebe primeiro um piso de 4% do orçamento. Os blocos restantes são atribuídos, um a um, ao mês de maior ganho marginal (Equação 6), em que *a* é a parcela já alocada ao mês e *T* é o teto mensal, de 15%. O termo entre parênteses faz o ganho diminuir à medida que um mês acumula orçamento, o que representa o retorno decrescente de concentrar todo o esforço em um único período. Algoritmos gulosos são adequados quando a melhor escolha local, repetida a cada passo, conduz a uma boa solução global (CORMEN *et al.*, 2012)."),
  equation(6),

  h2("2.4 Métricas de avaliação"),
  body("A heurística é comparada com a prática de mercado descrita na proposta: repetir a distribuição mensal do ano anterior, conhecida como previsão sazonal ingênua (HYNDMAN; ATHANASOPOULOS, 2021). Como a decisão é a distribuição do orçamento dentro do ano, as métricas comparam participações mensais (*p_{t}*, que somam 1) e não volumes absolutos."),
  body("O erro do formato do ano é medido pelo WAPE, o erro absoluto ponderado (Equação 7). A métrica de erro percentual médio prevista na proposta (MAPE) foi substituída porque se torna instável quando a participação real de um mês é próxima de zero, o que ocorre nas UF e categorias com poucos emplacamentos."),
  equation(7),
  body("A qualidade da decisão é medida pela eficiência da alocação (Equação 8), em que *C(x)* é a demanda capturada por uma alocação *x*. A eficiência vale 0 quando a regra equivale a dividir o orçamento igualmente entre os meses e 1 quando equivale ao oráculo, que conhece as vendas do ano. Também se registra a proporção de acerto dos três meses de maior venda (top-3)."),
  equation(8),
  body("A proposta inicial previa a demanda capturada relativa ao oráculo, com meta de 85%. Nos testes, essa métrica ficou entre 93% e 99% para qualquer regra, inclusive a referência, porque o piso e o teto engessam boa parte da alocação. Ela deixou de discriminar as regras e foi substituída pela eficiência, que mede apenas a parte do orçamento que de fato depende da escolha dos meses."),

  h1("3 COLETA"),
  body("A Figura 1 resume o fluxo do projeto, da coleta ao *dashboard*. Todos os dados são públicos e gratuitos. O Quadro 1 resume as fontes, a granularidade e o uso de cada uma na heurística."),
  caption("Figura 1 – Fluxo do projeto"),
  figura("fig1_fluxo.png", 600),
  fonte(),
  caption("Quadro 1 – Fontes de dados"),
  Q1,
  fonte(),
  body("Os emplacamentos não são publicados diretamente pela Senatran. O que se publica, mês a mês, é a frota registrada em cada UF por tipo de veículo (BRASIL, 2026). As planilhas ficam em uma página por ano, de 2013 a 2026, e foram localizadas automaticamente pelo texto dos *links* (\"Frota por UF e Tipo de Veículo\"), descartando as tabelas por município, por espécie e por ano de fabricação. Foram baixados 161 arquivos."),
  body("As séries econômicas foram obtidas pela interface de programação do Sistema Gerenciador de Séries Temporais do Banco Central (BANCO CENTRAL DO BRASIL, 2026). Para o clima, a proposta previa as estações do Instituto Nacional de Meteorologia (INMET). Optou-se pela interface de dados históricos do Open-Meteo (ZIPPENFENIG, 2023), que fornece a reanálise ERA5 (HERSBACH *et al.*, 2020) sem lacunas, enquanto os arquivos anuais do INMET somam dezenas de megabytes por ano e as estações apresentam falhas de registro. Foram obtidos 5.052 dias de temperatura máxima e precipitação para cada uma das 27 capitais."),
  body("O módulo *src/coleta.py* do repositório reproduz todo o processo. Os arquivos brutos foram guardados sem alteração em *data/raw/*, para que as etapas seguintes possam ser refeitas a partir deles."),

  h1("4 LIMPEZA"),
  body("A leitura das 161 planilhas da Senatran revelou os problemas listados no Quadro 2. O mais relevante foi a necessidade de conferir o mês de cada arquivo por duas vias, o nome e o título interno, porque ambos contêm erros pontuais."),
  caption("Quadro 2 – Problemas encontrados nas planilhas da Senatran e tratamento adotado"),
  Q2,
  fonte(),
  body("Após a leitura, cada planilha foi convertida para o formato longo (mês, UF, tipo de veículo, frota), totalizando 159 meses com as 27 UF. Os nomes de tipo foram padronizados, com remoção de acentos e unificação de grafias como \"MICROONIBUS\" e \"MICRO-ONIBUS\". O registro de cada arquivo lido, com o mês do nome e o mês do título, foi salvo em *data/processed/log_limpeza_senatran.csv*."),
  body("As séries do Banco Central foram convertidas de formato longo para uma coluna por indicador. Os dados climáticos diários foram agregados por mês: média da temperatura máxima e soma da precipitação, com descarte de meses que tivessem menos de 90% dos dias com registro (nenhum mês foi descartado)."),

  h1("5 TRANSFORMAÇÃO"),
  h2("5.1 Emplacamentos a partir da frota"),
  body("O emplacamento mensal de cada categoria e UF foi aproximado pela variação da frota em relação ao mês anterior. Essa variação corresponde aos veículos novos registrados menos as baixas. Como as baixas de registro são pouco frequentes, a aproximação é boa na maior parte dos meses. Há, porém, meses afetados por processos administrativos: baixas em lote, recadastramentos e compensações. Em Minas Gerais, por exemplo, a variação de janeiro a março fica próxima de zero ou negativa em vários anos. Em São Paulo, novembro de 2024 registra 836 automóveis, contra cerca de 40 mil em um mês típico."),
  body("Esses meses foram tratados como anomalias administrativas: variação negativa, inferior a 25% ou superior a três vezes a mediana móvel centrada de 13 meses da própria série. O limite inferior foi escolhido para não afetar meses legitimamente fracos, como fevereiro, que fica tipicamente entre 70% e 90% do nível local. Dos 20.925 valores, 900 (4,3%) foram marcados e substituídos pela mediana móvel. Em volume, as correções representam menos de 1,2% em todas as categorias, exceto ônibus (6,1%), cujas contagens por UF são pequenas. A Figura 2 compara a variação bruta e a série tratada no total do país."),
  caption("Figura 2 – Emplacamentos mensais no Brasil por categoria: variação bruta da frota e série tratada"),
  figura("fig2_series.png", 590),
  fonte(),
  body("Para verificar a aproximação, os totais anuais foram comparados com os emplacamentos divulgados pela Federação Nacional da Distribuição de Veículos Automotores (Fenabrave) para 2024 (Tabela 1). A comparação é feita pela soma de automóveis e comerciais leves porque as duas fontes classificam utilitários esportivos de forma diferente."),
  caption("Tabela 1 – Emplacamentos em 2024: variação da frota da Senatran e dados da Fenabrave"),
  T1,
  fonte("Fonte: Elaborado pelos autores (2026), com dados de Brasil (2026) e Fenabrave citada por AutoData (2025a; 2025b)."),
  body("A diferença inferior a 1% indica que a variação da frota tratada é uma aproximação adequada dos emplacamentos de veículos novos."),

  h2("5.2 Variáveis explicativas"),
  body("Os dias úteis de cada mês foram calculados como os dias de segunda a sexta-feira menos os feriados nacionais, variando de 18 a 23 no período. As anomalias climáticas foram calculadas em relação à normal de cada mês do ano na capital, usando apenas os anos anteriores ao ano planejado. O indicador econômico *z* foi construído conforme a Seção 2.2, com defasagens de um a três meses."),

  h2("5.3 Conjunto de dados final"),
  body("O conjunto final, salvo em *data/processed/base_modelo.csv*, tem 22.275 linhas (27 UF × 5 categorias × 165 meses, de fevereiro de 2013 a outubro de 2026) e 28 colunas. Entre elas estão a frota, a variação bruta, o emplacamento tratado, as marcações de anomalia e de lacuna, os dias úteis, as variáveis climáticas, os indicadores econômicos e o indicador *z* defasado."),

  h1("6 MODELAGEM"),

  h2("6.1 Calibração dos fatores"),
  body("Para planejar um ano *Y*, os fatores são estimados apenas com os anos anteriores a *Y*, excluindo o período da pandemia (março de 2020 a dezembro de 2021). A calibração é feita em dois passos. No primeiro, estima-se o índice sazonal e, por mínimos quadrados, os coeficientes δ, β, ρ e γ sobre o resíduo logarítmico (o que o índice sazonal não explica). No segundo, a série é ajustada pelos dias úteis com o δ estimado e o índice sazonal é recalculado sobre a série ajustada."),
  body("O segundo passo evita que o calendário dos anos passados contamine o índice sazonal, à semelhança do ajuste de dias úteis usado em métodos de dessazonalização (HYNDMAN; ATHANASOPOULOS, 2021). Os coeficientes são comuns a todas as UF de uma categoria, com pesos maiores para as UF de maior volume. O índice sazonal das UF pequenas é aproximado do padrão nacional da categoria."),

  h2("6.2 Seleção da variante em anos de validação"),
  body("A primeira versão do índice sazonal, com todos os anos de igual peso, ficou abaixo da referência ingênua. Para escolher como calcular *S* sem usar os anos de teste, foram comparadas 30 variantes em anos de validação (2017, 2018 e 2019, planejamento ex ante). As variantes combinam duas formas de cálculo da razão mensal, cinco meias-vidas e três intensidades de tendência."),
  body("A regra de escolha foi fixada antes de olhar os anos de teste: a maior eficiência entre as variantes que reduzem o WAPE em pelo menos 5% em relação à referência. A categoria ônibus ficou fora da seleção por ser muito ruidosa. A Tabela 2 mostra parte da comparação."),
  caption("Tabela 2 – Comparação de variantes nos anos de validação (2017–2019), sem tendência"),
  T2,
  fonte(),
  body("O resultado mais claro é que o peso dos anos recentes importa. Com todos os anos de igual peso, o índice sazonal mede bem o formato médio do ano (menor WAPE), mas distribui mal o orçamento, porque o padrão de emplacamentos muda de um ano para outro. A variante escolhida usa meia-vida de meio ano, de modo que o ano anterior pesa quatro vezes mais que o retrasado. A diferença para a referência está no ajuste pelos dias úteis e na suavização com os anos anteriores. A tendência dentro do ano não melhorou o resultado e não foi adotada."),

  h2("6.3 Coeficientes estimados"),
  body("A Tabela 3 apresenta os coeficientes da calibração usada para planejar 2025. Os valores das calibrações para 2023 e 2024 têm a mesma ordem de grandeza e estão em *data/processed/coeficientes.csv*."),
  caption("Tabela 3 – Coeficientes estimados (calibração para 2025, defasagem econômica de 3 meses)"),
  T3,
  fonte(),
  body("O calendário domina. Elasticidades δ próximas de 1 indicam que os emplacamentos variam quase na mesma proporção dos dias úteis, o que é coerente com o fato de o registro ocorrer apenas em dias úteis. A temperatura não tem efeito relevante: β fica entre −0,03 e 0,01, ou seja, menos de 3% por grau de anomalia. A chuva e a economia têm efeitos pequenos dentro do ano, em torno de 1% a 5%. O R² baixo do resíduo indica que, depois da sazonalidade, sobra pouca variação explicável por esses fatores. A Figura 3 mostra o índice sazonal nacional de cada categoria."),
  caption("Figura 3 – Índice sazonal S nacional por categoria (calibração para 2025)"),
  figura("fig3_sazonal.png", 590),
  fonte(),

  h1("7 RESULTADOS"),
  h2("7.1 Desempenho nos anos de teste"),
  body("A heurística com a variante escolhida foi avaliada em 2023, 2024 e 2025, com origem móvel: cada ano foi planejado com fatores calibrados apenas com os anos anteriores. O planejamento ex ante simula a decisão tomada em dezembro do ano anterior, sem conhecer o clima e a economia do ano seguinte. Cada categoria tem 81 casos (27 UF × 3 anos), com médias ponderadas pelo volume de emplacamentos (Tabela 4 e Figura 4)."),
  caption("Tabela 4 – Resultados nos anos de teste (2023–2025), planejamento ex ante"),
  T4,
  fonte(),
  caption("Figura 4 – Erro do formato do ano e eficiência da alocação nos anos de teste"),
  figura("fig4_resultados.png", 590),
  fonte(),
  body("A heurística erra menos o formato do ano em todas as categorias. O WAPE cai de 12,8% para 10,3% em motocicletas e de 13,7% para 11,8% em comerciais leves. Ela também acerta mais os três meses de maior venda em todas as categorias. Na eficiência da alocação, o resultado é misto: a heurística supera a referência em motocicletas (73% contra 69%) e caminhões (22% contra 20%), mas fica abaixo em automóveis (58% contra 65%), comerciais leves e ônibus."),
  body("Quando o clima e a economia observados são usados (avaliação ex post), os resultados praticamente não mudam: a diferença no WAPE é de no máximo 0,1 ponto percentual em todas as categorias. Conhecer de antemão o clima e a economia, portanto, não melhoraria a distribuição dos meses. Esses fatores afetam principalmente o nível anual de vendas, que a alocação dentro do ano, por construção, não considera."),
  body("A heurística atende ao critério de melhorar o formato previsto do ano e a identificação dos meses de pico, com execução de poucos segundos sobre dados públicos. Ela não supera a referência em todos os casos na distribuição do orçamento. Em automóveis, repetir o ano anterior continua competitivo, provavelmente porque esse padrão também carrega regularidades administrativas de cada UF que a limpeza não remove por completo."),
  body("As principais limitações são quatro. A variável de interesse é uma aproximação construída a partir da frota. A série de ônibus é ruidosa demais para orientar decisões por UF. O efeito do clima foi testado apenas na capital de cada UF. E a regra gulosa não considera restrições entre meses, como estoque remanescente."),

  h2("7.2 Dashboard de dados"),
  body("O *dashboard*, desenvolvido em Streamlit (STREAMLIT, 2026), reúne as três fontes de dados e permite explorar a heurística por categoria, UF e ano. Os elementos de interação e de visualização estão no Quadro 3, e as Figuras 5 e 6 mostram duas de suas telas."),
  caption("Quadro 3 – Componentes do dashboard"),
  Q3,
  fonte(),
  caption("Figura 5 – Dashboard: plano do ano para automóveis no Brasil, 2025"),
  figura("fig5_dashboard_plano.png", 600),
  fonte(),
  caption("Figura 6 – Dashboard: aba de backtest com a comparação entre categorias"),
  figura("fig6_dashboard_backtest.png", 600),
  fonte(),
  body("O modo cenário permite simular, por exemplo, um verão 2 °C mais quente ou uma piora do crédito e ver o efeito no plano. A aba Fatores mostra que essas mudanças alteram pouco a distribuição dos meses, o que torna o resultado da Seção 7.1 visível para o usuário."),

  h1("8 CONSIDERAÇÕES FINAIS"),
  body("A reformulação para o setor de veículos permitiu construir a heurística inteiramente com dados abertos. A frota mensal da Senatran, tratada para remover anomalias administrativas, reproduziu os totais anuais da Fenabrave com diferença inferior a 1%. A heurística reduziu o erro do formato do ano e melhorou a identificação dos meses de pico em todas as categorias, em relação à prática de repetir o ano anterior."),
  body("O principal aprendizado veio dos fatores que não funcionaram como esperado. O clima, central na proposta original, não tem efeito relevante sobre emplacamentos. A economia influencia o volume anual, mas pouco a distribuição dos meses. O calendário de dias úteis e o padrão recente de cada UF explicam a maior parte da decisão."),
  body("Como continuidade, sugere-se estender a heurística para prever também o nível anual de vendas, em que os fatores econômicos devem ter mais peso. Sugere-se também substituir a variação da frota pelos dados de emplacamento por ano de fabricação, menos sujeitos a baixas administrativas."),

  pageBreak(),
  centerTitle("REFERÊNCIAS"),
  ...[
    "AUTODATA. Maior oferta de crédito promoveu crescimento de 14% nas vendas de veículos. **AutoData**, São Paulo, 8 jan. 2025a. Disponível em: https://www.autodata.com.br/noticias/2025/01/08/maior-oferta-de-credito-promoveu-crescimento-de-14-nas-vendas-de-veiculos/82428/. Acesso em: 3 dez. 2026.",
    "AUTODATA. Fenabrave estima ano recorde para o setor de duas rodas. **AutoData**, São Paulo, 9 jan. 2025b. Disponível em: https://www.autodata.com.br/noticias/2025/01/09/fenabrave-estima-ano-recorde-para-o-setor-de-duas-rodas/82499/. Acesso em: 3 dez. 2026.",
    "BANCO CENTRAL DO BRASIL. **Sistema Gerenciador de Séries Temporais (SGS)**. Brasília, DF: BCB, 2026. Disponível em: https://www3.bcb.gov.br/sgs/. Acesso em: 3 dez. 2026.",
    "BRASIL. Ministério dos Transportes. Secretaria Nacional de Trânsito. **Frota de veículos**. Brasília, DF: Senatran, 2026. Disponível em: https://www.gov.br/transportes/pt-br/assuntos/transito/conteudo-Senatran/frota-de-veiculos-2026. Acesso em: 3 dez. 2026.",
    "CORMEN, T. H. *et al*. **Algoritmos**: teoria e prática. 3. ed. Rio de Janeiro: Elsevier, 2012.",
    "FERIADOS afetaram emplacamentos em novembro. **Monitor Mercantil**, Rio de Janeiro, [*s. d.*]. Disponível em: https://monitormercantil.com.br/feriados-afetaram-emplacamentos-em-novembro/. Acesso em: 3 dez. 2026.",
    "HERSBACH, H. *et al*. The ERA5 global reanalysis. **Quarterly Journal of the Royal Meteorological Society**, v. 146, n. 730, p. 1999-2049, 2020.",
    "HYNDMAN, R. J.; ATHANASOPOULOS, G. **Forecasting**: principles and practice. 3. ed. Melbourne: OTexts, 2021. Disponível em: https://otexts.com/fpp3/. Acesso em: 3 dez. 2026.",
    "STREAMLIT. **Streamlit documentation**. [*S. l.*]: Snowflake, 2026. Disponível em: https://docs.streamlit.io. Acesso em: 3 dez. 2026.",
    "ZIPPENFENIG, P. **Open-Meteo.com Weather API**. Genebra: Zenodo, 2023. DOI: 10.5281/zenodo.7970649. Disponível em: https://open-meteo.com. Acesso em: 3 dez. 2026.",
  ].map((r) => new Paragraph({ alignment: AlignmentType.LEFT, spacing: { line: 240, before: 0, after: 240 }, children: runs(r) })),
];

// ---------- documento
const page = {
  size: { width: 11906, height: 16838 },
  margin: { top: 1701, left: 1701, bottom: 1134, right: 1134, header: 1134, footer: 709 },
};
const emptyHeader = new Header({ children: [new Paragraph({ children: [] })] });

const doc = new Document({
  creator: "Lucas Viana da Silva",
  title: "Heurística de Propensão de Compra de Veículos",
  styles: {
    default: { document: { run: { font: FONT, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "000000" },
        paragraph: { spacing: { before: 360, after: 360, line: 360 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "000000" },
        paragraph: { spacing: { before: 360, after: 360, line: 360 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  sections: [
    { properties: { page }, headers: { default: emptyHeader }, children: capa },
    { properties: { page: { ...page, pageNumbers: { start: 1 } } }, headers: { default: emptyHeader }, children: [...folhaRosto, pageBreak(), ...sumario] },
    {
      properties: { page },
      headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ children: [PageNumber.CURRENT], size: 20 })] })] }) },
      children: texto,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync("TrabalhoFinal_CienciaDeDados_IPC_Veiculos.docx", buf); console.log("ok"); });

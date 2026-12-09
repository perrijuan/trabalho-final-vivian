# Roteiro de apresentação — Crédito rural no Brasil

## Abertura

“Nosso dashboard apresenta o crédito rural no Brasil como uma narrativa em cinco consultas. Começamos pelo território, passamos pelos empreendimentos e pela base produtiva, depois entramos no perfil financeiro e fechamos com a distribuição espacial. No final, comparamos as queries para mostrar como cada uma responde a uma parte diferente do problema.”

## 1. Visão nacional

**Pergunta da query:** onde as operações aparecem e quando elas vencem?

**Como apresentar:**
“A primeira consulta é uma visão macro. Ela conecta cultivo, UF, programa e datas de emissão e vencimento. O mapa mostra onde as operações do recorte aparecem. Ao lado, os pontos por mês e região evitam ligar uma tendência que a amostra não sustenta. O mapa emissão × vencimento mostra em quais meses as operações emitidas vão vencer, sem tratar isso como uma correlação estatística.”

## 2. Empreendimentos

**Pergunta da query:** quais empreendimentos recebem crédito e quais instituições aparecem?

**Como apresentar:**
“A segunda consulta aproxima a análise dos agentes. Aqui vemos quais instituições aparecem no recorte, quais empreendimentos recebem crédito e como a área financiada se distribui por UF. O ponto principal é entender quem está sendo financiado e qual é a escala territorial desses projetos.”

## 3. Cultivo e solo

**Pergunta da query:** como cultivo, solo e território se combinam?

**Como apresentar:**
“A terceira consulta foi pensada para uma leitura mais agronômica. Como os campos de cultivo e solo têm muitos valores ausentes no recorte, o achado principal também é de qualidade de dados. Por isso, evitamos heatmaps que fingem uma comparação entre cultivos. Os dot plots mostram apenas os pontos retornados: operações por UF e prazo até o vencimento. O eixo ajustado ajuda a separar valores muito próximos.”

## 4. Perfil financeiro

**Pergunta da query:** qual é o perfil financeiro das operações nas UFs com maiores taxas?

**Como apresentar:**
“A quarta consulta conecta instituição, programa, UF, vencimento e taxa de juros. Separamos a leitura em duas partes: primeiro o volume de operações por UF e programa; depois a agenda de vencimentos. Isso evita forçar uma correlação entre juros e tempo quando as taxas variam pouco no recorte.”

## 5. Análise espacial por UF

**Pergunta da query:** como esse perfil financeiro se distribui espacialmente?

**Como apresentar:**
“A quinta consulta fecha a análise voltando ao espaço. O mapa mostra quais UFs concentram as operações retornadas. Em vez de um heatmap com uma única categoria de programa, o violino com boxplot mostra a distribuição dos grupos por UF e preserva os pontos individuais. Assim conseguimos discutir concentração e dispersão ao mesmo tempo.”

## Comparativo das queries

**Como apresentar:**
“As cinco queries são complementares. A primeira abre o território e o tempo; a segunda detalha empreendimentos e instituições; a terceira aproxima a produção; a quarta e a quinta cruzam instituição, juros e espaço. A matriz de cobertura mostra quais dimensões cada query analisa, e a matriz de sobreposição mostra quanto as colunas retornadas têm em comum. É importante reforçar que todas terminam com LIMIT 10, então os gráficos representam o recorte retornado pelas consultas, não o universo completo do SICOR.”

## Indicadores do topo

**Como apresentar:**
“Os cartões no topo resumem o recorte filtrado: valor médio da parcela, maior taxa de juros, UF com maior juro médio e quantidade de UFs com juros registrados. Eles não substituem as queries; funcionam como um resumo rápido antes de entrar em cada capítulo.”

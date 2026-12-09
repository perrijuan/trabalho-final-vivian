"""Dashboard SICOR em quatro telas, com o SQL original da parte 3."""

import json
from pathlib import Path
import re
from urllib.parse import quote_plus

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st


PASTA = Path(__file__).resolve().parent
BANCO = PASTA / "data" / "sicor.duckdb"
ARQUIVO_SQL = PASTA / "queries_originais.sql"
MAPA = PASTA / "data" / "brazil_uf.geojson"
# Paleta dos slides do trabalho: creme, verde-oliva, terracota, sálvia, trigo e solo.
CREME, OLIVA, TERRACOTA = "#F8F2E4", "#354428", "#D1774C"
VERDE = "#4A6136"
CORES = [VERDE, TERRACOTA, "#8C9F6B", "#C2A36B", "#7A5A44"]
CORES_REGIOES = dict(zip(("Nordeste", "Norte", "Sul", "Centro-Oeste", "Sudeste"), CORES))
ESCALA_VERDE = ["#F1EAD8", "#B9C69B", "#6E8A4E", "#2F3D20"]

pio.templates["trabalho"] = go.layout.Template(layout={
    "font": {"family": "Source Sans 3, Source Sans Pro, sans-serif", "color": OLIVA, "size": 12},
    "colorway": CORES,
    "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)",
    "xaxis": {"gridcolor": "#E8DFCB", "linecolor": "#CFC3A8", "zerolinecolor": "#CFC3A8"},
    "yaxis": {"gridcolor": "#E8DFCB", "linecolor": "#CFC3A8", "zerolinecolor": "#CFC3A8"},
    "hoverlabel": {"bgcolor": "#FFFBF2", "bordercolor": TERRACOTA, "font": {"color": OLIVA}},
    "coloraxis": {"colorscale": ESCALA_VERDE},
})
pio.templates.default = "plotly+trabalho"

# Colunas necessárias para os gráficos de cada consulta.
PAINEIS = [
    ("Visão nacional", {"sigla_uf", "data_emissao", "data_vencimento", "nome_programa"}),
    ("Empreendimentos", {"cnpj_basico_instituicao", "id_empreendimento",
                         "nome_empreendimento", "sigla_uf", "area_financiada"}),
    ("Cultivo e solo", {"descricao_tipo_cultivo", "descricao_tipo_solo", "sigla_uf",
                        "primeira_emissao", "ultima_emissao", "vencimento", "total_operacoes"}),
    ("Perfil financeiro", {"data_vencimento", "taxa_juro", "sigla_uf", "quant_operacoes"}),
    ("Análise espacial por UF", {"sigla_uf", "quant_operacoes"}),
]
FILTROS = ("uf", "programa", "ano")

ESTILO = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Lora:wght@400;500;600&family=Source+Sans+3:wght@400;600&display=swap');
.stApp { background: #F8F2E4; color: #313B20; font-family: 'Source Sans 3', sans-serif; }
[data-testid='stHeader'] { display: none; }
.block-container { max-width: 1420px; padding: 1.45rem clamp(1rem, 3.2vw, 2.8rem) 2.5rem; }
h1, h2, h3, h4 { font-family: 'Lora', Georgia, serif !important; color: #354428 !important; font-weight: 500 !important; }
a[aria-label='Link to heading'] { display: none !important; }

/* Capa no estilo do slide de abertura: creme à esquerda, faixa de lavoura à direita */
.sicor-cabecalho {
  position: relative; overflow: hidden; border-radius: 1.1rem; margin-bottom: .9rem;
  padding: 1.9rem clamp(1.4rem, 3.4vw, 3rem) 1.6rem; border: 1px solid #E6DCC5;
  background:
    linear-gradient(90deg, #F8F2E4 0%, #F8F2E4 52%, rgba(248,242,228,.0) 78%),
    repeating-linear-gradient(115deg, #6E8A4E 0 14px, #4A6136 14px 22px, #B9673F 22px 25px);
}
.sicor-cabecalho p.sobre { color: #516045; font-size: .8rem; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; margin: 0; }
.sicor-cabecalho h1 {
  font-size: clamp(2.2rem, 5vw, 3.9rem) !important; line-height: 1.05; letter-spacing: -.01em;
  margin: .35rem 0 .7rem; padding: 0; color: #313B20 !important;
}
.sicor-cabecalho .traco { width: 4.2rem; height: 3px; background: #D1774C; border-radius: 2px; margin-bottom: .7rem; }
.sicor-cabecalho p.sub { font-family: 'Lora', serif; color: #D1774C; font-size: 1.15rem; margin: 0 0 .9rem; }
.sicor-cabecalho p.autores { color: #516045; font-size: .82rem; margin: 0; }

/* Filtros, indicadores e abas */
.st-key-filtros_sicor { background: #FFFBF2; padding: .85rem 1rem; border: 1px solid #E6DCC5; border-radius: .9rem; }
[data-testid='stMetric'] { background: #FFFBF2; border: 1px solid #E6DCC5; border-left: 4px solid #D1774C; border-radius: .8rem; padding: .7rem 1rem; }
[data-testid='stMetricLabel'] p { color: #516045; font-weight: 600; }
[data-testid='stMetricValue'] { font-family: 'Lora', serif; color: #313B20; font-size: 1.65rem; }
.st-key-telas_sicor [role='tablist'] { gap: .4rem; overflow-x: auto; }
.st-key-telas_sicor [role='tab'] {
  border-radius: .7rem .7rem 0 0; padding: .12rem 1rem; min-height: 2.65rem;
  background: #EFE6D2; border: 1px solid #E6DCC5; white-space: nowrap;
}
.st-key-telas_sicor [role='tab'] p { font-weight: 600; color: #516045; }
.st-key-telas_sicor [role='tab'][aria-selected='true'] { background: #FFFBF2; }
.st-key-telas_sicor [role='tab'][aria-selected='true'] p { color: #313B20; }
.st-key-telas_sicor [data-baseweb='tab-highlight'] { background-color: #D1774C; }

/* Painéis das consultas e blocos de SQL no estilo dos slides */
[class*='st-key-painel_q'] { background: #FFFBF2; padding: 1.1rem 1.25rem; border: 1px solid #E6DCC5; border-radius: .95rem; }
[class*='st-key-painel_q'] h3 { font-size: 1.45rem !important; padding: 0 0 .15rem; }
[class*='st-key-painel_q'] h3::after { content: ''; display: block; width: 3.2rem; height: 3px; background: #D1774C; border-radius: 2px; margin-top: .45rem; }
[class*='st-key-painel_q'] h4 { font-size: 1.05rem !important; }
[data-testid='stExpander'] details { border-color: #E6DCC5; border-radius: .8rem; background: #FBF6EA; }
[data-testid='stCode'] pre, .stTextArea textarea { background: #2F3D20 !important; color: #FFF4DC !important; border-radius: .6rem; }
[data-testid='stCaptionContainer'] { color: #6B7259; }
div[role='dialog'] { background: #FFFBF2; }
.stButton button[kind='primary'], .stFormSubmitButton button { background: #4A6136; border-color: #4A6136; }
</style>
"""


def literal(valor):
    if valor is None:
        return "NULL"
    return "'" + str(valor).replace("'", "''") + "'"


def opcoes(con, tabela, coluna):
    linhas = con.table(tabela).project(coluna).distinct().fetchall()
    return sorted(linha[0] for linha in linhas if linha[0] is not None)


def criar_visoes(con, uf, programa, ano):
    """Os filtros atuam nas visões temporárias lidas pelas consultas originais."""
    for tabela in ("Cultivo", "Programa", "Instituicao"):
        con.execute(f"CREATE TEMP VIEW {tabela} AS SELECT * FROM base.{tabela}")

    con.execute(f"""
        CREATE TEMP VIEW Empreendimento AS
        SELECT e.* FROM base.Empreendimento e
        JOIN Programa p USING (id_programa)
        WHERE ({literal(uf)} IS NULL OR e.sigla_uf = {literal(uf)})
          AND ({literal(programa)} IS NULL OR p.nome_programa = {literal(programa)})
    """)

    # A Q4 usa a referência Bacen como condição. Os IDs numéricos continuam
    # com o mesmo valor na visão, e a consulta original fica intacta.
    con.execute(f"""
        CREATE TEMP VIEW Financia_Operacao AS
        SELECT f.* REPLACE (CAST(f.id_referencia_bacen AS BIGINT) AS id_referencia_bacen)
        FROM base.Financia_Operacao f
        JOIN Empreendimento e USING (id_empreendimento)
        WHERE ({literal(ano)} IS NULL OR year(f.data_emissao) = {literal(ano)})
    """)


def limpar_filtros():
    for chave in FILTROS:
        st.session_state.pop(chave, None)


def restaurar_sql(numero):
    st.session_state.pop(f"sql_aplicado_{numero}", None)
    st.session_state.pop(f"sql_editor_{numero}", None)


def executar(con, sql):
    instrucoes = con.extract_statements(sql)
    if len(instrucoes) != 1 or instrucoes[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Use uma única consulta SELECT, que pode começar com WITH.")
    return con.sql(sql).df()


@st.cache_data(ttl=3600, show_spinner=False)
def executar_sql_cacheado(sql, uf, programa, ano):
    with duckdb.connect() as con_cache:
        con_cache.execute(f"ATTACH {literal(BANCO)} AS base (READ_ONLY)")
        criar_visoes(con_cache, uf, programa, ano)
        return executar(con_cache, sql)


def executar_filtrado(sql):
    uf, programa, ano = st.session_state.get("filtros_ativos", (None, None, None))
    return executar_sql_cacheado(sql, uf, programa, ano)


def formato_reais(valor):
    texto = f"R$ {valor:,.2f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def formato_taxa(valor):
    return f"{valor:.2f}".replace(".", ",") + "% a.a."


def mostrar_indicadores():
    dados = executar_filtrado("""
        WITH dados AS (
            SELECT CAST(f.valor_parcela_credito AS DOUBLE) AS valor,
                   CAST(f.taxa_juro AS DOUBLE) AS juros,
                   e.sigla_uf
            FROM Financia_Operacao f
            JOIN Empreendimento e USING (id_empreendimento)
        ), validos AS (
            SELECT * FROM dados WHERE juros IS NOT NULL
        ), por_uf AS (
            SELECT sigla_uf, avg(juros) AS juro_medio
            FROM validos
            GROUP BY sigla_uf
        )
        SELECT
            (SELECT avg(valor) FROM dados) AS media_valor,
            (SELECT max(juros) FROM validos) AS maior_taxa,
            (SELECT sigla_uf FROM por_uf ORDER BY juro_medio DESC LIMIT 1) AS uf_maior,
            (SELECT juro_medio FROM por_uf ORDER BY juro_medio DESC LIMIT 1) AS juro_maior_uf,
            (SELECT count(DISTINCT sigla_uf) FROM validos) AS ufs_com_juros
    """)
    if dados.empty:
        return
    linha = dados.iloc[0]
    if pd.isna(linha["maior_taxa"]):
        return

    cartao_valor, cartao_taxa, cartao_uf, cartao_ufs = st.columns(4)
    if pd.notna(linha["media_valor"]):
        cartao_valor.metric("Valor médio da parcela", formato_reais(float(linha["media_valor"])))
    cartao_taxa.metric("Maior taxa de juros", formato_taxa(float(linha["maior_taxa"])))
    cartao_uf.metric("UF com maior juro médio", f"{linha['uf_maior']} · {formato_taxa(float(linha['juro_maior_uf']))}")
    cartao_ufs.metric("UFs com juros no recorte", int(linha["ufs_com_juros"]))
    st.caption("Indicadores calculados sobre o recorte filtrado do dashboard.")


NOMES_UF = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia",
    "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás",
    "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais",
    "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
    "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}


def url_google(consulta, noticias=False):
    url = "https://www.google.com/search?q=" + quote_plus(consulta)
    return url + ("&tbm=nws" if noticias else "")


def uf_do_evento(evento):
    try:
        pontos = evento.selection.points
    except (AttributeError, TypeError):
        return None
    if not pontos:
        return None
    ponto = pontos[0]
    if ponto.get("location") in NOMES_UF:
        return ponto["location"]
    indice = ponto.get("point_index")
    estados = carregar_mapa()["features"]
    if isinstance(indice, int) and 0 <= indice < len(estados):
        return estados[indice]["properties"]["sigla"]
    return None


def links_contexto_uf(uf):
    estado = NOMES_UF[uf]
    consultas = {
        "Notícias recentes": (f'crédito rural "{estado}" agricultura financiamento', True),
        "Fontes oficiais": (f'crédito rural "{estado}" site:gov.br OR site:bcb.gov.br', False),
        "Programas e linhas": (f'Pronaf Pronamp crédito rural "{estado}" secretaria agricultura', False),
    }
    colunas = st.columns(3)
    for coluna, (rotulo, (consulta, noticias)) in zip(colunas, consultas.items()):
        coluna.link_button(rotulo, url_google(consulta, noticias), width="stretch")
    with st.expander("Ver consulta otimizada e validação"):
        st.code(consultas["Fontes oficiais"][0], language="text")
        st.markdown("""
        **Validação recomendada:** priorize Banco Central, gov.br e secretarias estaduais; compare ao menos duas fontes;
        confira data de publicação e se a notícia cita explicitamente a UF selecionada.
        """)


@st.dialog("Contexto externo do estado", width="large")
def dialogo_contexto_uf(uf):
    st.markdown(f"### {NOMES_UF[uf]} ({uf})")
    st.caption("Pesquisas otimizadas geradas a partir do estado clicado no mapa.")
    links_contexto_uf(uf)


def grafico_pesquisavel(coluna, figura, chave, extrair, abrir):
    """Gráfico clicável que abre a pesquisa a cada clique, inclusive no mesmo item.

    Depois do clique, o gráfico ganha uma chave nova (sem seleção) e a janela abre
    na execução seguinte; assim fechar a janela e clicar de novo sempre funciona.
    """
    versao = st.session_state.get(f"{chave}_versao", 0)
    evento = coluna.plotly_chart(figura, key=f"{chave}_{versao}", config={"displayModeBar": False},
                                 on_select="rerun", selection_mode="points")
    valor = extrair(evento)
    if valor:
        st.session_state[f"{chave}_versao"] = versao + 1
        st.session_state[f"{chave}_pendente"] = valor
        st.rerun()
    pendente = st.session_state.pop(f"{chave}_pendente", None)
    if pendente:
        abrir(pendente)


def explicar_credito(nome):
    texto = nome.lower()
    if "custeio" in texto:
        return "Custeio financia despesas do ciclo produtivo, como insumos, plantio, manejo e colheita."
    if "investimento" in texto:
        return "Investimento financia bens e serviços usados por vários ciclos, como máquinas, cercas, irrigação ou reformas."
    if "comercial" in texto:
        return "Comercialização financia a venda da produção, incluindo armazenagem, transporte e despesas ligadas à comercialização."
    if "industrial" in texto or "beneficiamento" in texto:
        return "Industrialização ou beneficiamento financia o processamento de produtos agropecuários antes da venda."
    return "Este nome identifica o empreendimento financiado; a pesquisa ajuda a validar a atividade, o produto e a finalidade do crédito."


@st.dialog("Detalhe do empreendimento", width="large")
def dialogo_empreendimento(nome):
    st.markdown(f"### {nome}")
    st.write(explicar_credito(nome))
    consulta = f'"{nome}" crédito rural SICOR finalidade'
    st.link_button("Pesquisar no Google", url_google(consulta), width="stretch")
    oficial = f'"{nome}" crédito rural site:bcb.gov.br OR site:gov.br'
    st.link_button("Validar em fontes oficiais", url_google(oficial), width="stretch")


def empreendimento_do_evento(evento, nomes):
    try:
        pontos = evento.selection.points
    except (AttributeError, TypeError):
        return None
    if not pontos:
        return None
    ponto = pontos[0]
    for campo in ("y", "label", "x"):
        valor = ponto.get(campo)
        if valor in nomes:
            return valor
    indice = ponto.get("point_index")
    if isinstance(indice, int) and 0 <= indice < len(nomes):
        return nomes[indice]
    return None


@st.cache_data
def carregar_mapa():
    return json.loads(MAPA.read_text(encoding="utf-8"))


def mapa_brasil(por_uf):
    geojson = carregar_mapa()
    ufs = [estado["properties"]["sigla"] for estado in geojson["features"]]
    rotulos = [f"{por_uf[uf]:g} operações" if uf in por_uf else "UF fora do resultado" for uf in ufs]
    maximo = int(por_uf.max()) if not por_uf.empty else 0
    figura = go.Figure(go.Choropleth(
        geojson=geojson, featureidkey="properties.sigla", locations=ufs,
        z=[por_uf.get(uf, 0) for uf in ufs], zmin=0,
        colorscale=ESCALA_VERDE,
        marker_line_color="#F8F2E4", colorbar={"title": "Operações", "orientation": "h", "x": 0.5, "xanchor": "center",
                                             "y": -0.04, "len": 0.55, "thickness": 8, "outlinewidth": 0,
                                             "dtick": max(1, maximo // 5), "tickformat": "d"},
        text=rotulos, hovertemplate="%{location} · %{text}<extra></extra>",
    ))
    figura.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    figura.update_layout(height=405, margin={"l": 0, "r": 0, "t": 0, "b": 0}, paper_bgcolor="rgba(0,0,0,0)")
    return figura


def desenhar_mapa(dados):
    por_uf = dados.groupby("sigla_uf")["quant_operacoes"].sum()
    mapa, ranking = st.columns([1.5, 1])
    mapa.caption("Clique em um estado para pesquisar contexto externo")
    ranking.caption("UFs presentes no resultado")
    ranking.bar_chart(por_uf.nlargest(12).rename("Operações"), horizontal=True, height=300, color=VERDE)
    grafico_pesquisavel(mapa, mapa_brasil(por_uf), "mapa_q5", uf_do_evento, dialogo_contexto_uf)


def grafico_vencimentos_q5(dados):
    campos = {"sigla_uf", "nome_programa", "data_vencimento", "taxa_juro", "quant_operacoes"}
    if not campos.issubset(dados.columns):
        return
    grupos = dados.assign(
        vencimento=pd.to_datetime(dados["data_vencimento"], errors="coerce"),
        operacoes=pd.to_numeric(dados["quant_operacoes"], errors="coerce"),
        juros=pd.to_numeric(dados["taxa_juro"], errors="coerce"),
    ).dropna(subset=["vencimento", "sigla_uf", "nome_programa", "operacoes"])
    st.markdown("#### Distribuição das operações por UF")
    if grupos.empty:
        st.caption("A Q5 não retornou vencimentos válidos neste recorte.")
        return
    grupos["programa"] = grupos["nome_programa"].astype(str).str.split(" - ", n=1).str[0].str.title()
    violino = px.violin(grupos, x="sigla_uf", y="operacoes", box=True, points="all",
                        hover_data={"programa": True, "vencimento": "|%d/%m/%Y", "juros": ":.2f"},
                        labels={"sigla_uf": "UF", "operacoes": "Operações por grupo", "programa": "Programa",
                                "vencimento": "Vencimento", "juros": "Juros (% a.a.)"},
                        color_discrete_sequence=[CORES[1]])
    violino.update_traces(meanline_visible=True, opacity=.82)
    violino.update_yaxes(rangemode="tozero")
    plotar(st, violino, "distribuicao_q5", altura=315)
    vencimento_min = grupos["vencimento"].min().strftime("%d/%m/%Y")
    vencimento_max = grupos["vencimento"].max().strftime("%d/%m/%Y")
    st.caption(f"Vencimentos do recorte entre {vencimento_min} e {vencimento_max}; os pontos mostram os grupos retornados pela Q5.")
    if grupos["juros"].notna().all() and grupos["juros"].nunique() == 1:
        taxa = f'{grupos["juros"].iloc[0]:.2f}'.replace(".", ",")
        st.caption(f"Todos os grupos exibidos têm juros de {taxa}% a.a.")


def plotar(coluna, figura, chave, altura=270):
    figura.update_layout(height=altura, margin={"l": 5, "r": 10, "t": 10, "b": 5},
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    coluna.plotly_chart(figura, key=chave, config={"displayModeBar": False})


def legenda_pearson(x, y):
    pares = pd.concat([x.rename("x"), y.rename("y")], axis=1).dropna()
    if len(pares) >= 3 and (pares.nunique() > 1).all():
        r = f'{pares["x"].corr(pares["y"]):.2f}'.replace(".", ",")
        st.caption(f"Correlação de Pearson r = {r} · {len(pares)} pares no resultado da consulta.")
    else:
        st.caption(f"{len(pares)} pares no resultado · Pearson requer ao menos três pares e variação nas duas medidas.")


def grafico_correlacao_q1(dados):
    pares = dados.assign(emissao=pd.to_datetime(dados["data_emissao"], errors="coerce"),
                         vencimento=pd.to_datetime(dados["data_vencimento"], errors="coerce"))
    pares = pares.dropna(subset=["emissao", "vencimento"]).copy()
    st.markdown("#### Mapa emissão × vencimento")
    if pares.empty:
        st.caption("O resultado da Q1 não contém pares de datas válidos.")
        return
    pares["ordem_emissao"] = pares["emissao"].dt.to_period("M")
    pares["ordem_vencimento"] = pares["vencimento"].dt.to_period("M")
    ordem_emissoes = sorted(pares["ordem_emissao"].unique())
    ordem_vencimentos = sorted(pares["ordem_vencimento"].unique())
    rotulos_emissoes = [periodo.strftime("%m/%Y") for periodo in ordem_emissoes]
    rotulos_vencimentos = [periodo.strftime("%m/%Y") for periodo in ordem_vencimentos]
    pares["mes_emissao"] = pares["ordem_emissao"].map(dict(zip(ordem_emissoes, rotulos_emissoes)))
    pares["mes_vencimento"] = pares["ordem_vencimento"].map(dict(zip(ordem_vencimentos, rotulos_vencimentos)))
    matriz = pd.crosstab(pares["mes_emissao"], pares["mes_vencimento"])
    matriz = matriz.reindex(index=rotulos_emissoes, columns=rotulos_vencimentos, fill_value=0)
    figura = px.imshow(matriz, text_auto=True, aspect="auto",
                       color_continuous_scale=ESCALA_VERDE,
                       labels={"x": "Mês de vencimento", "y": "Mês de emissão", "color": "Operações"})
    figura.update_xaxes(tickangle=-35)
    plotar(st, figura, "mapa_emissao_vencimento_q1", altura=315)
    st.caption("Cada célula conta quantas operações emitidas em um mês vencem em outro mês.")


def grafico_nacional(con, dados):
    regioes = dict(con.table("base.Regiao").project("sigla_uf, regiao").fetchall())
    mapa, serie = st.columns([1, 1.3])
    mapa.caption("Emissões por UF · clique em um estado para pesquisar contexto externo")

    mensal = dados.assign(mes=pd.to_datetime(dados["data_emissao"], errors="coerce").dt.to_period("M").dt.to_timestamp(),
                          regiao=dados["sigla_uf"].map(regioes))
    mensal = mensal.dropna(subset=["mes"]).groupby(["mes", "regiao"]).size().rename("Operações").reset_index()
    maximo = int(mensal["Operações"].max()) if not mensal.empty else 0
    serie.caption("Emissões por mês e região")
    pontos = px.scatter(mensal.sort_values("mes"), x="mes", y="Operações", color="regiao",
                        size="Operações", size_max=18, opacity=.86,
                        labels={"mes": "Mês", "regiao": "Região"}, color_discrete_map=CORES_REGIOES)
    pontos.update_xaxes(tickformat="%m/%Y", hoverformat="%m/%Y",
                        tickvals=mensal["mes"].drop_duplicates().sort_values())
    pontos.update_yaxes(dtick=max(1, maximo // 5), rangemode="tozero")
    pontos.update_layout(legend={"orientation": "h", "y": -0.23})
    plotar(serie, pontos, "emissoes_q1", altura=310)
    serie.caption(f"{mensal['Operações'].sum()} linhas da Q1 com UF e emissão válidas.")
    grafico_pesquisavel(mapa, mapa_brasil(dados["sigla_uf"].value_counts()), "mapa_q1",
                        uf_do_evento, dialogo_contexto_uf)

    relacao, resumo = st.columns([1.25, 1])
    with relacao:
        grafico_correlacao_q1(dados)
    with resumo:
        st.caption("Vencimentos por ano")
        anos = pd.to_datetime(dados["data_vencimento"], errors="coerce").dt.year.dropna().astype(int).astype(str)
        st.bar_chart(anos.value_counts().sort_index().rename("Operações"), height=140, color=VERDE)
        st.caption("Operações por programa")
        por_programa = dados["nome_programa"].value_counts().head(8)
        st.bar_chart(por_programa.rename("Operações"), horizontal=True, height=140, color=VERDE)


def grafico_instituicoes(con, dados):
    nomes = dict(con.table("base.Instituicao").project("cnpj_basico_instituicao, nome_instituicao").fetchall())
    instituicao, area = st.columns(2)
    instituicao.caption("Operações por instituição")
    nomes_resultado = dados["cnpj_basico_instituicao"].map(nomes).fillna(dados["cnpj_basico_instituicao"])
    instituicao.bar_chart(nomes_resultado.value_counts().head(12).rename("Operações"),
                          horizontal=True, height=270, color=VERDE)
    area.caption("Empreendimentos com maior área financiada · clique em uma barra para pesquisar")
    projetos = dados.drop_duplicates("id_empreendimento").assign(
        hectares=lambda df: pd.to_numeric(df["area_financiada"], errors="coerce"))
    por_projeto = projetos.groupby("nome_empreendimento")["hectares"].sum().nlargest(12).sort_values().reset_index()
    figura_area = px.bar(por_projeto, x="hectares", y="nome_empreendimento", orientation="h",
                         labels={"hectares": "Área (ha)", "nome_empreendimento": "Empreendimento"},
                         color_discrete_sequence=[VERDE])
    figura_area.update_yaxes(title=None)
    nomes_area = por_projeto["nome_empreendimento"].tolist()
    figura_area.update_layout(height=270, margin={"l": 5, "r": 10, "t": 10, "b": 5})
    grafico_pesquisavel(area, figura_area, "area_empreendimentos_q2",
                        lambda evento: empreendimento_do_evento(evento, nomes_area), dialogo_empreendimento)
    st.caption("Área financiada por UF")
    por_uf = projetos.groupby("sigla_uf")["hectares"].sum().nlargest(27)
    st.bar_chart(por_uf.rename("Área (ha)"), height=220, color=CORES[2])


def grafico_cultivos(dados):
    grupos = dados.copy()
    for campo in ("primeira_emissao", "ultima_emissao", "vencimento"):
        grupos[campo] = pd.to_datetime(grupos[campo], errors="coerce")
    grupos["total_operacoes"] = pd.to_numeric(grupos["total_operacoes"], errors="coerce")

    concentracao, prazo = st.columns([1.15, 1])
    concentracao.markdown("#### Operações por UF")
    por_uf = grupos.groupby(["sigla_uf", "descricao_tipo_cultivo"], as_index=False)["total_operacoes"].sum()
    if por_uf.empty:
        concentracao.caption("A Q3 não retornou operações válidas neste recorte.")
    else:
        por_uf = por_uf.sort_values("total_operacoes")
        minimo, maximo = por_uf["total_operacoes"].min(), por_uf["total_operacoes"].max()
        margem = max(1, (maximo - minimo) * .18)
        pontos = px.scatter(por_uf, x="total_operacoes", y="sigla_uf", color="descricao_tipo_cultivo",
                            labels={"total_operacoes": "Operações", "sigla_uf": "UF",
                                    "descricao_tipo_cultivo": "Cultivo"},
                            color_discrete_sequence=CORES)
        pontos.update_traces(marker={"size": 11, "opacity": .86})
        pontos.update_yaxes(title=None, categoryorder="array", categoryarray=por_uf["sigla_uf"].drop_duplicates())
        pontos.update_xaxes(range=[max(0, minimo - margem), maximo + margem])
        plotar(concentracao, pontos, "concentracao_q3", altura=330)
        concentracao.caption("Dot plot com eixo ajustado para separar valores muito próximos.")

    prazo.markdown("#### Prazo até o vencimento")
    prazos = grupos.dropna(subset=["primeira_emissao", "vencimento"]).copy()
    if prazos.empty:
        prazo.caption("A Q3 não retornou prazos válidos neste recorte.")
    else:
        prazos["anos"] = (prazos["vencimento"] - prazos["primeira_emissao"]).dt.days / 365.25
        prazos = prazos.sort_values("anos")
        minimo, maximo = prazos["anos"].min(), prazos["anos"].max()
        margem = max(.15, (maximo - minimo) * .18)
        figura = px.scatter(prazos, x="anos", y="sigla_uf", color="descricao_tipo_cultivo",
                            hover_data={"descricao_tipo_solo": True, "total_operacoes": True,
                                        "primeira_emissao": "|%d/%m/%Y", "vencimento": "|%d/%m/%Y"},
                            labels={"anos": "Prazo até o vencimento (anos)", "sigla_uf": "UF",
                                    "descricao_tipo_cultivo": "Cultivo", "descricao_tipo_solo": "Solo",
                                    "total_operacoes": "Operações"},
                            color_discrete_sequence=CORES)
        figura.update_traces(marker={"size": 11, "opacity": .86})
        figura.update_yaxes(title=None, categoryorder="array", categoryarray=prazos["sigla_uf"].drop_duplicates())
        figura.update_xaxes(range=[max(0, minimo - margem), maximo + margem])
        plotar(prazo, figura, "prazo_q3", altura=330)
        prazo.caption("Cada ponto é um grupo da Q3; o eixo é ajustado porque os prazos ficam em uma faixa estreita.")
    cultivos = set(grupos["descricao_tipo_cultivo"].dropna().astype(str))
    solos = set(grupos["descricao_tipo_solo"].dropna().astype(str))
    if cultivos <= {"Não se aplica"} and solos <= {"Não informado"}:
        st.info("Neste recorte, cultivo aparece como “Não se aplica” e solo como “Não informado”; o achado principal é a limitação de preenchimento dos metadados, também apontada nos slides.")
    st.caption("A leitura passa a ser de causa e consequência: primeiro onde a produção se concentra, depois quanto tempo o crédito leva para vencer.")


def grafico_juros(dados):
    pontos = dados.assign(data_vencimento=pd.to_datetime(dados["data_vencimento"], errors="coerce"),
                          taxa_juro=pd.to_numeric(dados["taxa_juro"], errors="coerce"),
                          operacoes=pd.to_numeric(dados["quant_operacoes"], errors="coerce"))
    pontos = pontos.dropna(subset=["data_vencimento", "taxa_juro", "operacoes"])
    if pontos.empty:
        st.info("O resultado não contém pares válidos de vencimento e juros.")
        return
    pontos["programa"] = pontos["nome_programa"].astype(str).str.split(" - ", n=1).str[0].str.title()

    concentracao, vencimentos = st.columns([1.15, 1])
    concentracao.markdown("#### Operações por UF e programa")
    resumo = pontos.groupby(["sigla_uf", "programa"], as_index=False).agg(
        operacoes=("operacoes", "sum"), juros=("taxa_juro", "mean"),
        primeiro_vencimento=("data_vencimento", "min"), ultimo_vencimento=("data_vencimento", "max"))
    resumo["grupo"] = resumo["sigla_uf"] + " · " + resumo["programa"]
    barras = px.bar(resumo.sort_values("operacoes"), x="operacoes", y="grupo", orientation="h",
                    color="juros", color_continuous_scale=["#E3B597", TERRACOTA, "#8E4526"],
                    hover_data={"primeiro_vencimento": "|%d/%m/%Y", "ultimo_vencimento": "|%d/%m/%Y"},
                    labels={"operacoes": "Operações", "grupo": "UF · programa", "juros": "Juros médios (% a.a.)",
                            "primeiro_vencimento": "Primeiro vencimento", "ultimo_vencimento": "Último vencimento"})
    barras.update_yaxes(title=None, automargin=True)
    barras.update_xaxes(rangemode="tozero")
    plotar(concentracao, barras, "perfil_financeiro_q4", altura=330)

    vencimentos.markdown("#### Agenda de vencimentos")
    agenda = px.scatter(pontos, x="data_vencimento", y="sigla_uf", color="programa", size="operacoes", size_max=20,
                        labels={"data_vencimento": "Vencimento", "sigla_uf": "UF", "programa": "Programa",
                                "operacoes": "Operações"},
                        hover_data={"taxa_juro": ":.2f", "quant_operacoes": True}, color_discrete_sequence=CORES)
    agenda.update_xaxes(tickformat="%m/%Y", hoverformat="%d/%m/%Y")
    agenda.update_layout(legend={"orientation": "h", "y": -0.22})
    plotar(vencimentos, agenda, "agenda_q4", altura=330)
    st.caption("O perfil financeiro fica separado em duas leituras: volume por programa/UF e calendário de vencimentos, sem forçar uma correlação quando os juros variam pouco.")


COBERTURA_QUERIES = pd.DataFrame(
    [
        [1, 1, 1, 1, 0, 1, 0],
        [1, 0, 0, 1, 1, 1, 1],
        [1, 1, 1, 0, 0, 0, 0],
        [1, 1, 0, 1, 1, 1, 1],
        [1, 1, 0, 1, 1, 1, 1],
    ],
    index=[f"Q{i}" for i in range(1, 6)],
    columns=["Território", "Tempo", "Cultivo/solo", "Programa", "Instituição", "Empreendimento", "Financeiro"],
)


def medir_query(con, sql):
    try:
        dados = executar_filtrado(sql)
        erro = None
    except (ValueError, duckdb.Error) as exc:
        dados = pd.DataFrame()
        erro = str(exc).splitlines()[0]
    return dados, erro


def painel_comparacao(con, consultas):
    st.markdown("### Comparativo das queries")
    st.markdown("""
    **Fechamento da narrativa.** As cinco consultas olham para o mesmo sistema sob recortes diferentes:
    a Q1 abre o território, a Q2 apresenta os empreendimentos, a Q3 aprofunda cultivo e solo,
    e as Q4/Q5 cruzam instituições, juros e espaço. Esta tela serve para explicar por que elas se complementam.
    """)

    resultados = []
    for sql in consultas:
        dados, erro = medir_query(con, sql)
        resultados.append((dados, erro))

    cobertura, sobreposicao = st.columns(2)
    with cobertura:
        st.markdown("#### Cobertura analítica")
        calor = px.imshow(COBERTURA_QUERIES, text_auto=True, aspect="auto",
                          color_continuous_scale=["#F1EAD8", VERDE],
                          labels={"x": "Dimensão analisada", "y": "Query", "color": "Cobre"})
        calor.update_coloraxes(showscale=False)
        plotar(cobertura, calor, "cobertura_queries", altura=315)

    with sobreposicao:
        st.markdown("#### Sobreposição de colunas")
        conjuntos = [set(dados.columns) for dados, erro in resultados]
        similaridade = pd.DataFrame(index=[f"Q{i}" for i in range(1, 6)], columns=[f"Q{i}" for i in range(1, 6)], dtype=float)
        for i, esquerda in enumerate(conjuntos):
            for j, direita in enumerate(conjuntos):
                uniao = esquerda | direita
                similaridade.iloc[i, j] = len(esquerda & direita) / len(uniao) if uniao else 0
        calor = px.imshow(similaridade, text_auto=".2f", aspect="auto", zmin=0, zmax=1,
                          color_continuous_scale=["#F6EBDD", TERRACOTA],
                          labels={"x": "Query", "y": "Query", "color": "Jaccard"})
        plotar(sobreposicao, calor, "sobreposicao_queries", altura=315)

    erros = [(f"Q{i + 1}", erro) for i, (_, erro) in enumerate(resultados) if erro]
    for query, erro in erros:
        st.warning(f"{query} não executa no DuckDB exatamente como está escrita: {erro}")
    st.caption("Todas as queries terminam com LIMIT 10; portanto, os gráficos comparam o recorte retornado, não o universo completo do SICOR.")

    escolha = st.selectbox("Ver amostra da query", [f"Q{i + 1} · {PAINEIS[i][0]}" for i in range(5)], key="amostra_comparacao")
    numero = int(escolha[1]) - 1
    dados, erro = resultados[numero]
    if erro:
        st.error(erro)
    else:
        st.dataframe(dados, hide_index=True, width="stretch")


def mostrar_grafico(con, numero, dados):
    _, colunas = PAINEIS[numero]
    if dados.empty:
        st.info("A consulta não retornou linhas para os filtros atuais.")
    elif not colunas.issubset(dados.columns):
        contagem = dados.iloc[:, 0].astype(str).value_counts().head(15)
        st.caption("A consulta retornou outras colunas. O gráfico mostra a frequência da primeira coluna.")
        st.bar_chart(contagem.rename("Linhas"), horizontal=True, height=260, color=VERDE)
    elif numero == 0:
        grafico_nacional(con, dados)
    elif numero == 1:
        grafico_instituicoes(con, dados)
    elif numero == 2:
        grafico_cultivos(dados)
    elif numero == 3:
        grafico_juros(dados)
    else:
        desenhar_mapa(dados)
        grafico_vencimentos_q5(dados)


def painel(con, numero, sql_original):
    titulo = PAINEIS[numero][0]
    chave_sql = f"sql_aplicado_{numero}"
    with st.container(key=f"painel_q{numero}"):
        st.markdown(f"### Q{numero + 1} · {titulo}")
        area_grafico = st.container()
        with st.expander("Ver ou editar SQL"):
            with st.form(f"consulta_{numero}"):
                sql_digitado = st.text_area("Consulta SQL", value=sql_original,
                                            key=f"sql_editor_{numero}", height=235)
                aplicar = st.form_submit_button("Aplicar SQL", type="primary")
            st.button("Restaurar original", key=f"restaurar_{numero}",
                      on_click=restaurar_sql, args=(numero,))

            dados = None
            if aplicar:
                try:
                    dados = executar_filtrado(sql_digitado)
                    st.session_state[chave_sql] = sql_digitado
                except (ValueError, duckdb.Error) as erro:
                    st.error(str(erro))

            sql_atual = st.session_state.get(chave_sql, sql_original)
            if dados is None:
                try:
                    dados = executar_filtrado(sql_atual)
                except (ValueError, duckdb.Error) as erro:
                    st.error(str(erro))
                    return
            origem = "SQL original da parte 3" if sql_atual == sql_original else "SQL editado nesta sessão"
            st.caption(f"{origem} · {len(dados)} linhas retornadas")
            st.dataframe(dados, hide_index=True)

        with area_grafico:
            mostrar_grafico(con, numero, dados)


st.set_page_config(page_title="Crédito rural no Brasil", layout="wide")
st.markdown(ESTILO, unsafe_allow_html=True)
st.markdown("""
<header class="sicor-cabecalho">
  <p class="sobre">SICOR · Banco Central do Brasil</p>
  <h1>Crédito rural<br>no Brasil</h1>
  <div class="traco"></div>
  <p class="sub">Território, produção e financiamento</p>
  <p class="autores">Juan Perri, Kaua • Ciência da Computação • Banco de Dados I · as cinco consultas da parte 3</p>
</header>
""", unsafe_allow_html=True)

if not BANCO.is_file() or not ARQUIVO_SQL.is_file():
    st.error("Abra o app.py na pasta da parte 4, com o banco e o SQL original.")
    st.stop()

# Cada consulta começa com SELECT e termina no ponto e vírgula.
consultas = re.findall(r"^select\b.*?;", ARQUIVO_SQL.read_text(encoding="utf-8-sig"),
                       flags=re.IGNORECASE | re.MULTILINE | re.DOTALL)
if len(consultas) != len(PAINEIS):
    st.error("O arquivo SQL original precisa conter as cinco consultas da parte 3.")
    st.stop()

with duckdb.connect() as con:
    con.execute(f"ATTACH {literal(BANCO)} AS base (READ_ONLY)")
    ufs = opcoes(con, "base.Empreendimento", "sigla_uf")
    programas = opcoes(con, "base.Programa", "nome_programa")
    anos = opcoes(con, "base.Financia_Operacao", "year(data_emissao)")

    with st.container(key="filtros_sicor"):
        campo_uf, campo_programa, campo_ano, acao = st.columns([1, 2, 1, 1], vertical_alignment="bottom")
        uf = campo_uf.selectbox("UF", [None, *ufs], format_func=lambda v: v or "Todas", key="uf")
        programa = campo_programa.selectbox("Programa", [None, *programas],
                                            format_func=lambda v: v or "Todos", key="programa")
        ano = campo_ano.selectbox("Ano de emissão", [None, *anos],
                                  format_func=lambda v: str(v) if v is not None else "Todos", key="ano")
        acao.button("Limpar filtros", on_click=limpar_filtros)

    st.session_state["filtros_ativos"] = (uf, programa, ano)
    criar_visoes(con, uf, programa, ano)
    con.execute("SET enable_external_access = false")
    mostrar_indicadores()

    capitulos = [f"{i} · {PAINEIS[i - 1][0]}" for i in range(1, 6)] + ["Comparar queries"]
    with st.container(key="telas_sicor"):
        abas = st.tabs(capitulos)
        for numero, aba in enumerate(abas[:5]):
            with aba:
                painel(con, numero, consultas[numero])
        with abas[5]:
            painel_comparacao(con, consultas)

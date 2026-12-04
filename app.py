"""Dashboard SICOR em quatro telas, com o SQL original da parte 3."""

import json
from pathlib import Path
import re

import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


PASTA = Path(__file__).resolve().parent
BANCO = PASTA / "data" / "sicor.duckdb"
ARQUIVO_SQL = PASTA / "queries_originais.sql"
MAPA = PASTA / "data" / "brazil_uf.geojson"
VERDE = "#237259"
CORES = [VERDE, "#c17a48", "#4b7d9a", "#957d48", "#915e83"]
CORES_REGIOES = dict(zip(("Nordeste", "Norte", "Sul", "Centro-Oeste", "Sudeste"), CORES))

# Colunas necessárias para os gráficos de cada consulta.
PAINEIS = [
    ("Mapa e emissões", {"sigla_uf", "data_emissao", "data_vencimento", "nome_programa"}),
    ("Instituições e área financiada", {"cnpj_basico_instituicao", "id_empreendimento",
                                       "nome_empreendimento", "sigla_uf", "area_financiada"}),
    ("Emissões e vencimentos por cultivo", {"descricao_tipo_cultivo", "descricao_tipo_solo", "sigla_uf",
                                           "primeira_emissao", "ultima_emissao", "vencimento", "total_operacoes"}),
    ("Juros por data de vencimento", {"data_vencimento", "taxa_juro", "sigla_uf", "quant_operacoes"}),
    ("Operações por UF", {"sigla_uf", "quant_operacoes"}),
]
FILTROS = ("uf", "programa", "ano")

ESTILO = """
<style>
.stApp { background: #f2f5ee; color: #17271e; }
[data-testid='stHeader'] { display: none; }
.block-container { max-width: 1420px; padding: 1.45rem clamp(1rem, 3.2vw, 2.8rem) 2.5rem; }
.sicor-cabecalho {
  padding: 1.35rem clamp(1.25rem, 3.2vw, 2.6rem); border-radius: 1.2rem; margin-bottom: .5rem;
  color: #f8faf1; background: radial-gradient(ellipse at 100% 100%, #377459, #103b2e 68%);
}
.sicor-cabecalho p { color: #d5e6c9; font-size: .78rem; font-weight: 650; margin: 0; }
.sicor-cabecalho h1 {
  color: inherit; font-family: Georgia, serif; font-weight: 500;
  font-size: clamp(1.95rem, 4.8vw, 3.55rem); line-height: 1.12; letter-spacing: -.035em;
  margin: .28rem 0 0; padding: 0;
}
.sicor-cabecalho a[aria-label='Link to heading'] { display: none; }
.st-key-filtros_sicor { background: #fff; padding: .85rem 1rem; border: 1px solid #dbe5d9; border-radius: .9rem; }
.st-key-telas_sicor [role='tablist'] { gap: .4rem; overflow-x: auto; }
.st-key-telas_sicor [role='tab'] {
  border-radius: .7rem .7rem 0 0; padding: .12rem 1rem; min-height: 2.65rem;
  background: #e8efe4; border: 1px solid #dbe5d9; white-space: nowrap;
}
.st-key-telas_sicor [role='tab'] p { font-weight: 650; }
.st-key-telas_sicor [role='tab'][aria-selected='true'] { background: #fff; color: #154635; }
[class*='st-key-painel_q'] { background: #fff; padding: 1rem 1.14rem; border: 1px solid #dbe5d9; border-radius: .95rem; }
[class*='st-key-painel_q'] h3 { color: #183429; font-size: 1.08rem; padding: 0 0 .25rem; }
[class*='st-key-painel_q'] h3 a[aria-label='Link to heading'] { display: none; }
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
        colorscale=["#e5ede4", "#7fb893", "#237259", "#113d31"],
        marker_line_color="white", colorbar={"title": "Operações", "thickness": 10, "outlinewidth": 0,
                                             "dtick": max(1, maximo // 5), "tickformat": "d"},
        text=rotulos, hovertemplate="%{location} · %{text}<extra></extra>",
    ))
    figura.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    figura.update_layout(height=340, margin={"l": 0, "r": 0, "t": 5, "b": 5}, paper_bgcolor="rgba(0,0,0,0)")
    return figura


def desenhar_mapa(dados):
    por_uf = dados.groupby("sigla_uf")["quant_operacoes"].sum()
    mapa, ranking = st.columns([1.5, 1])
    mapa.plotly_chart(mapa_brasil(por_uf), key="mapa_q5", config={"displayModeBar": False})
    ranking.caption("UFs presentes no resultado")
    ranking.bar_chart(por_uf.nlargest(12).rename("Operações"), horizontal=True, height=300, color=VERDE)


def grafico_vencimentos_q5(dados):
    campos = {"sigla_uf", "nome_programa", "data_vencimento", "taxa_juro", "quant_operacoes"}
    if not campos.issubset(dados.columns):
        return
    pontos = dados.assign(
        vencimento=pd.to_datetime(dados["data_vencimento"], errors="coerce"),
        operacoes=pd.to_numeric(dados["quant_operacoes"], errors="coerce"),
        juros=pd.to_numeric(dados["taxa_juro"], errors="coerce"),
    ).dropna(subset=["vencimento", "sigla_uf", "nome_programa", "operacoes"])
    st.markdown("#### Vencimentos por UF e programa")
    if pontos.empty:
        st.caption("A Q5 não retornou vencimentos válidos neste recorte.")
        return
    pontos["programa"] = pontos["nome_programa"].astype(str).str.split(" - ", n=1).str[0]
    pontos["tamanho"] = pontos["operacoes"].clip(lower=1)
    detalhes = {"nome_programa": True, "juros": ":.2f", "operacoes": True, "tamanho": False, "programa": False}
    if "cnpj_basico_instituicao" in pontos:
        detalhes["cnpj_basico_instituicao"] = True
    figura = px.scatter(pontos, x="vencimento", y="sigla_uf", color="programa", size="tamanho", size_max=25,
                        labels={"vencimento": "Data de vencimento", "sigla_uf": "UF", "programa": "Programa",
                                "nome_programa": "Programa", "juros": "Juros (% a.a.)", "operacoes": "Operações",
                                "cnpj_basico_instituicao": "CNPJ da instituição"},
                        hover_data=detalhes, color_discrete_sequence=CORES)
    figura.update_xaxes(tickformat="%d/%m/%Y", hoverformat="%d/%m/%Y", nticks=7)
    figura.update_layout(legend={"orientation": "h", "y": -0.18})
    st.caption("Cada ponto representa um grupo retornado pela Q5. O tamanho indica quantas operações o grupo reúne.")
    if pontos["juros"].notna().all() and pontos["juros"].nunique() == 1:
        taxa = f'{pontos["juros"].iloc[0]:.2f}'.replace(".", ",")
        st.caption(f"Todos os grupos exibidos têm juros de {taxa}% a.a.")
    plotar(st, figura, "vencimentos_q5", altura=315)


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
    pares = pares.dropna(subset=["emissao", "vencimento"])
    st.markdown("#### Correlação entre emissão e vencimento")
    if pares.empty:
        st.caption("O resultado da Q1 não contém pares de datas válidos.")
        return
    figura = px.scatter(pares, x="emissao", y="vencimento", hover_data=["sigla_uf", "nome_programa"],
                        labels={"emissao": "Data de emissão", "vencimento": "Data de vencimento",
                                "sigla_uf": "UF", "nome_programa": "Programa"},
                        color_discrete_sequence=[VERDE])
    figura.update_traces(marker={"size": 9, "opacity": .74})
    figura.update_xaxes(tickformat="%d/%m/%y", hoverformat="%d/%m/%Y", nticks=6)
    figura.update_yaxes(tickformat="%d/%m/%y", hoverformat="%d/%m/%Y", nticks=6)
    plotar(st, figura, "correlacao_emissao_vencimento_q1", altura=275)
    legenda_pearson((pares["emissao"] - pares["emissao"].min()).dt.days,
                    (pares["vencimento"] - pares["vencimento"].min()).dt.days)


def grafico_nacional(con, dados):
    regioes = dict(con.table("base.Regiao").project("sigla_uf, regiao").fetchall())
    mapa, serie = st.columns([1, 1.3])
    mapa.caption("Emissões por UF")
    mapa.plotly_chart(mapa_brasil(dados["sigla_uf"].value_counts()), key="mapa_q1",
                      config={"displayModeBar": False})

    mensal = dados.assign(mes=pd.to_datetime(dados["data_emissao"], errors="coerce").dt.to_period("M").dt.to_timestamp(),
                          regiao=dados["sigla_uf"].map(regioes))
    mensal = mensal.groupby(["mes", "regiao"]).size().rename("Operações").reset_index()
    maximo = int(mensal["Operações"].max()) if not mensal.empty else 0
    serie.caption("Emissões por mês e região")
    mensal["periodo"] = mensal["mes"].dt.strftime("%m/%Y")
    barras = px.bar(mensal, x="periodo", y="Operações", color="regiao", barmode="group",
                    labels={"periodo": "Mês", "regiao": "Região"}, color_discrete_map=CORES_REGIOES,
                    category_orders={"periodo": mensal["periodo"].drop_duplicates().tolist()})
    barras.update_yaxes(dtick=max(1, maximo // 5), rangemode="tozero")
    barras.update_layout(legend={"orientation": "h", "y": -0.23})
    plotar(serie, barras, "emissoes_q1", altura=310)
    serie.caption(f"{mensal['Operações'].sum()} linhas da Q1 com UF e emissão válidas.")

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
    area.caption("Empreendimentos com maior área financiada")
    projetos = dados.drop_duplicates("id_empreendimento").assign(
        hectares=lambda df: pd.to_numeric(df["area_financiada"], errors="coerce"))
    por_projeto = projetos.groupby("nome_empreendimento")["hectares"].sum().nlargest(12)
    area.bar_chart(por_projeto.rename("Área (ha)"), horizontal=True, height=270, color=VERDE)
    st.caption("Área financiada por UF")
    por_uf = projetos.groupby("sigla_uf")["hectares"].sum().nlargest(27)
    st.bar_chart(por_uf.rename("Área (ha)"), height=220, color=CORES[2])


def grafico_cultivos(dados):
    grupos = dados.copy()
    for campo in ("primeira_emissao", "ultima_emissao", "vencimento"):
        grupos[campo] = pd.to_datetime(grupos[campo], errors="coerce")
    dimensoes = ["sigla_uf", "descricao_tipo_cultivo", "descricao_tipo_solo"]
    grupos = grupos.sort_values(dimensoes, kind="stable")
    grupos["grupo"] = grupos["sigla_uf"].astype("string").fillna("UF não informada")
    # Evita repetir no eixo uma descrição de cultivo ou solo comum ao recorte.
    for campo in dimensoes[1:]:
        if grupos[campo].nunique(dropna=False) > 1:
            grupos["grupo"] += " · " + grupos[campo].astype("string").fillna("Não informado")
    ordem = grupos["grupo"].drop_duplicates().tolist()
    altura = min(620, max(310, 105 + 24 * len(ordem)))
    nomes = {"grupo": "Grupo da Q3", "sigla_uf": "UF", "descricao_tipo_cultivo": "Cultivo",
             "descricao_tipo_solo": "Solo", "total_operacoes": "Operações no grupo",
             "primeira_emissao": "Primeira emissão", "ultima_emissao": "Última emissão",
             "vencimento": "Vencimento mais distante"}
    detalhes = dict.fromkeys(dimensoes + ["total_operacoes"], True)

    st.caption("Cada grupo da Q3 reúne UF, cultivo e tipo de solo. As datas são os limites retornados pela consulta.")
    emissao, vencimentos = st.columns(2)
    emissao.markdown("#### Janela de emissão")
    janelas = grupos.dropna(subset=["primeira_emissao", "ultima_emissao"])
    if janelas.empty:
        emissao.caption("A Q3 não retornou janelas de emissão válidas neste recorte.")
    else:
        faixa = px.timeline(janelas, x_start="primeira_emissao", x_end="ultima_emissao", y="grupo",
                            hover_data=detalhes, labels=nomes, category_orders={"grupo": ordem},
                            color_discrete_sequence=["#86b39c"])
        for campo, rotulo, cor in [("primeira_emissao", "Primeira emissão", VERDE),
                                   ("ultima_emissao", "Última emissão", CORES[2])]:
            faixa.add_scatter(x=janelas[campo], y=janelas["grupo"], name=rotulo, mode="markers",
                              marker={"color": cor, "size": 8}, hoverinfo="skip")
        faixa.update_yaxes(title=None, autorange="reversed", automargin=True)
        faixa.update_xaxes(title="Data de emissão", tickformat="%d/%m/%y", hoverformat="%d/%m/%Y", nticks=6)
        faixa.update_layout(legend={"orientation": "h", "y": -0.23})
        plotar(emissao, faixa, "janela_q3", altura=altura)

    vencimentos.markdown("#### Vencimento mais distante")
    prazos = grupos.dropna(subset=["vencimento"])
    if prazos.empty:
        vencimentos.caption("A Q3 não retornou vencimentos válidos neste recorte.")
    else:
        pontos = px.scatter(prazos, x="vencimento", y="grupo", hover_data=detalhes, labels=nomes,
                            category_orders={"grupo": ordem}, color_discrete_sequence=[CORES[1]])
        pontos.update_traces(marker={"size": 9})
        pontos.update_yaxes(title=None, autorange="reversed", automargin=True)
        pontos.update_xaxes(title="Data de vencimento", tickformat="%d/%m/%y", hoverformat="%d/%m/%Y", nticks=6)
        plotar(vencimentos, pontos, "vencimentos_q3", altura=altura)


def grafico_juros(dados):
    pontos = dados.assign(data_vencimento=pd.to_datetime(dados["data_vencimento"], errors="coerce"),
                          taxa_juro=pd.to_numeric(dados["taxa_juro"], errors="coerce"),
                          tamanho=pd.to_numeric(dados["quant_operacoes"], errors="coerce").fillna(1).clip(lower=1))
    pontos = pontos.dropna(subset=["data_vencimento", "taxa_juro"])
    if pontos.empty:
        st.info("O resultado não contém pares válidos de vencimento e juros.")
        return
    figura = px.scatter(pontos, x="data_vencimento", y="taxa_juro", color="sigla_uf", size="tamanho", size_max=22,
                        labels={"data_vencimento": "Vencimento", "taxa_juro": "Juros (% a.a.)", "sigla_uf": "UF"},
                        hover_data={"quant_operacoes": True, "tamanho": False}, color_discrete_sequence=CORES)
    figura.update_xaxes(tickformat="%m/%Y", hoverformat="%d/%m/%Y")
    figura.update_yaxes(ticksuffix="%")
    plotar(st, figura, "vencimentos_q4", altura=315)
    legenda_pearson((pontos["data_vencimento"] - pontos["data_vencimento"].min()).dt.days, pontos["taxa_juro"])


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
                    dados = executar(con, sql_digitado)
                    st.session_state[chave_sql] = sql_digitado
                except (ValueError, duckdb.Error) as erro:
                    st.error(str(erro))

            sql_atual = st.session_state.get(chave_sql, sql_original)
            if dados is None:
                try:
                    dados = executar(con, sql_atual)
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
  <p>SICOR · Banco Central do Brasil</p>
  <h1>Crédito rural no Brasil</h1>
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

    criar_visoes(con, uf, programa, ano)
    con.execute("SET enable_external_access = false")

    with st.container(key="telas_sicor"):
        nacional, instituicoes, temporais, espaciais = st.tabs(
            ["Visão nacional", "Instituições", "Temporais", "Espaciais"]
        )
        with nacional:
            painel(con, 0, consultas[0])
        with instituicoes:
            painel(con, 1, consultas[1])
        with temporais:
            painel(con, 2, consultas[2])
            painel(con, 3, consultas[3])
        with espaciais:
            painel(con, 4, consultas[4])

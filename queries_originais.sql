-- teste entre financia operacao e instituicaio--
-- vamos querer saber os tipos de programas nas regioes norte sul nordeste e suldeste 



-- busca rapida pensando em um dashboard para a tela 1 
-- parte  1 
-- visao macro 
-- naturas x regioes join x emissao  x por uf 
-- temos uma ideia que o grao tem uma esparcialidade temporal 
-- foco no ceos comunicao clara e ampla 
select 
natura.descricao_tipo_cultivo,
uf.sigla_uf,
dataEmissao.data_emissao,
dataEmissao.data_vencimento,
n_programa.nome_programa,
uf.nome_empreendimento
from Cultivo as natura
join Empreendimento as uf on natura.id_tipo_cultivo = uf.id_tipo_cultivo
join Financia_Operacao as dataEmissao on uf.id_empreendimento = dataEmissao.id_empreendimento 
inner join  Programa as n_programa on uf.id_programa = n_programa.id_programa
limit 10;


-- busca profunda - nomes e entidades 
-- visao micro 
-- data de naturas x regioes x vencimento -> de prazos a vencer 
-- cpnj_nome e instituicao e n ordem desses id e do nome e area 
select 
emprendimento.sigla_uf,
emprendimento.nome_empreendimento,
emprendimento.id_empreendimento,
cnpj.cnpj_basico_instituicao,
programa.nome_programa,
emprendimento.area_financiada
from Empreendimento as emprendimento
join Programa as programa on emprendimento.id_programa = programa.id_programa
join Financia_Operacao as operacao on emprendimento.id_empreendimento = operacao.id_empreendimento
join Instituicao as cnpj on operacao.cnpj_basico_instituicao = cnpj.cnpj_basico_instituicao
limit 10;

-- busca profunda tabela focada para eng agronomos 
-- naturas x tipos de cultivos x tipos do solo x tipo do cultivo 
-- agg 1 e grup by 1 
-- 
select
natura.descricao_tipo_cultivo,
natura.descricao_tipo_solo,
emprendimento.sigla_uf,
count(*) as total_operacoes,
min(dataEmissao.data_emissao) as primeira_emissao, 
max(dataEmissao.data_emissao) as ultima_emissao, 
max(dataEmissao.data_vencimento) as vencimento   
from Cultivo as natura
join Empreendimento as emprendimento on natura.id_tipo_cultivo = emprendimento.id_tipo_cultivo
join Financia_Operacao as dataEmissao on emprendimento.id_empreendimento = dataEmissao.id_empreendimento
group by natura.descricao_tipo_cultivo, natura.descricao_tipo_solo, emprendimento.sigla_uf 
order by total_operacoes desc 
limit 10;



-- busca profunda  - tabela 4 
-- ficancia x emprendimento x regiao agg e sub x instituicao 
-- programa x emprendimento x instituicao x regiao e tempo de ini e fim 
-- taxa relacao ao tempo x parcela de credito por regiao e vencimento dos dados por id_emprendimento 
-- usar o bacen  foco no setor financeiro 
-- sub consultas com o bacen x instituicao e regiao 
-- agg 2 e grupyby 2 quais empresas fazem parte do bacen e quais estados e as taxas por vencimento 
-- sub consult 1 a logica de filtrar e restringir 
-- tabela se complementa com a tabela 2 e cinco 
-- olap 

select
cnpj.cnpj_basico_instituicao,
nome.nome_programa,
emprendimento.sigla_uf,
bacen.data_vencimento,
bacen.taxa_juro,
count(distinct emprendimento.id_empreendimento ) as quant_emprendimentos,
count(distinct bacen.id_referencia_bacen) as quant_operacoes
from Empreendimento as emprendimento
join Programa as nome on emprendimento.id_programa = nome.id_programa
join Financia_Operacao as bacen on emprendimento.id_empreendimento = bacen.id_empreendimento
join Instituicao as cnpj on bacen.cnpj_basico_instituicao = cnpj.cnpj_basico_instituicao
where bacen.id_referencia_bacen 
and emprendimento.sigla_uf in (
select top.sigla_uf
from (
select empredimento_lite.sigla_uf, avg(bacen.taxa_juro) as taxa_media
from Empreendimento as empredimento_lite
join Financia_Operacao as bacen on empredimento_lite.id_empreendimento = bacen.id_empreendimento
group by empredimento_lite.sigla_uf
order by taxa_media desc
limit 10
    ) as top
)
group by cnpj.cnpj_basico_instituicao, nome.nome_programa, emprendimento.sigla_uf, bacen.data_vencimento, bacen.taxa_juro
order by quant_operacoes desc 
limit 10;


-- busca profunda 
-- tabela complementar onde mostra o que falta nesses estaadps quais os que menos tem programas 
-- pensando no investidor isso ajuda onde ele nao deve ir 
-- ver onde tem as regioes de maior uso e se relaciona com um a tabela de 1 pela data de emissa e vencimento 
-- sub consult 2 e consulta externa a analise nao e temporal mas espacial com o nome dos programas 
-- otimizar 

select
    ficancial.cnpj_basico_instituicao,
    progra.nome_programa,
    emprendimento.sigla_uf,
    ficancial.data_vencimento,
    ficancial.taxa_juro,
    count(distinct emprendimento.id_empreendimento) as quant_emprendimentos,
    count(distinct ficancial.id_referencia_bacen) as quant_operacoes
from Empreendimento as emprendimento
join Programa as progra
    on emprendimento.id_programa = progra.id_programa
join Financia_Operacao as ficancial
    on emprendimento.id_empreendimento = ficancial.id_empreendimento
join Instituicao as instituicao
    on ficancial.cnpj_basico_instituicao = instituicao.cnpj_basico_instituicao
where ficancial.id_referencia_bacen is not null
    and emprendimento.sigla_uf in (
        select top.sigla_uf
        from (
            select
                el.sigla_uf,
                avg(ficancia2.taxa_juro) as taxa_media
            from Empreendimento as el
            join Financia_Operacao as ficancia2
                on el.id_empreendimento = ficancia2.id_empreendimento
            group by el.sigla_uf
            order by taxa_media desc
            limit 10
        ) as top
    )
group by
    ficancial.cnpj_basico_instituicao,
    progra.nome_programa,
    emprendimento.sigla_uf,
    ficancial.data_vencimento,
    ficancial.taxa_juro
order by quant_operacoes desc
limit 10;
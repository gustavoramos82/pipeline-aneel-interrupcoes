with ultima_desc as (
    select
        cnpj_distribuidora,
        nom_agente,
        sig_agente
    from {{ ref('int_interrupcoes_unificadas') }}
    qualify row_number() over (
        partition by cnpj_distribuidora
        order by ano_competencia desc, dat_geracao_dados desc
    ) = 1
),

uf_2026 as (
    select
        cnpj_distribuidora,
        mode(cast(floor(cod_municipio_ibge / 100000.0) as integer)) as cod_uf_ibge
    from {{ ref('int_interrupcoes_unificadas') }}
    where schema_version = 'layout_b_2026_plus'
      and cod_municipio_ibge is not null
    group by 1
)

select
    d.cnpj_distribuidora,
    d.sig_agente,
    d.nom_agente,
    case u.cod_uf_ibge
        when 11 then 'RO' when 12 then 'AC' when 13 then 'AM' when 14 then 'RR'
        when 15 then 'PA' when 16 then 'AP' when 17 then 'TO'
        when 21 then 'MA' when 22 then 'PI' when 23 then 'CE' when 24 then 'RN'
        when 25 then 'PB' when 26 then 'PE' when 27 then 'AL' when 28 then 'SE' when 29 then 'BA'
        when 31 then 'MG' when 32 then 'ES' when 33 then 'RJ' when 35 then 'SP'
        when 41 then 'PR' when 42 then 'SC' when 43 then 'RS'
        when 50 then 'MS' when 51 then 'MT' when 52 then 'GO' when 53 then 'DF'
        else 'N/I'
    end                                                                     as uf_predominante_2026,
    case
        when u.cod_uf_ibge between 11 and 17 then 'Norte'
        when u.cod_uf_ibge between 21 and 29 then 'Nordeste'
        when u.cod_uf_ibge between 31 and 35 then 'Sudeste'
        when u.cod_uf_ibge between 41 and 43 then 'Sul'
        when u.cod_uf_ibge between 50 and 53 then 'Centro-Oeste'
        else 'Não identificado'
    end                                                                     as regiao_predominante_2026
from ultima_desc d
left join uf_2026 u using (cnpj_distribuidora)
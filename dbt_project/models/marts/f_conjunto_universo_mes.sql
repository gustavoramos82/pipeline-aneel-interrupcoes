with base as (
    select
        data_mes_sk,
        ano_mes_ref,
        cnpj_distribuidora,
        md5(
            coalesce(cnpj_distribuidora, '__NULL__')
            || '|' || coalesce(cast(cod_conjunto_uc as varchar), '__NULL__')
        )                                                                   as sk_conjunto,
        nullif(qtd_ucs_ativas_conjunto, 0)                                  as qtd_ucs_ativas_validas
    from {{ ref('int_interrupcoes_split_mensal') }}
    where mes_ref >= timestamp '2025-01-01'
      and mes_ref <  timestamp '2027-01-01'
),

agg as (
    select
        data_mes_sk,
        ano_mes_ref,
        cnpj_distribuidora,
        sk_conjunto,
        cast(round(median(qtd_ucs_ativas_validas)) as bigint)               as qtd_ucs_ativas_conjunto,
        count(*)                                                            as qtd_registros_base
    from base
    where qtd_ucs_ativas_validas is not null
    group by 1, 2, 3, 4
)

select
    md5(cast(data_mes_sk as varchar) || '|' || sk_conjunto)                 as sk_conjunto_mes,
    *
from agg
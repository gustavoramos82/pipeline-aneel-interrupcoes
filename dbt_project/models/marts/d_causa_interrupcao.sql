with distintas as (
    select distinct
        dsc_fato_gerador_origem,
        dsc_tipo_interrupcao,
        dsc_fato_gerador_causa
    from {{ ref('int_interrupcoes_split_mensal') }}
)

select
    md5(
        coalesce(dsc_fato_gerador_origem, '__NULL__')
        || '|' || coalesce(dsc_tipo_interrupcao, '__NULL__')
        || '|' || coalesce(dsc_fato_gerador_causa, '__NULL__')
    )                                                                       as sk_causa,
    dsc_fato_gerador_origem,
    dsc_tipo_interrupcao,
    dsc_fato_gerador_causa
from distintas
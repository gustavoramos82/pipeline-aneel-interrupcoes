with base as (
    select
        cnpj_distribuidora,
        cod_conjunto_uc,
        dsc_conjunto_uc
    from {{ ref('int_interrupcoes_unificadas') }}
    qualify row_number() over (
        partition by cnpj_distribuidora, cod_conjunto_uc
        order by ano_competencia desc, dat_geracao_dados desc
    ) = 1
)

select
    md5(
        coalesce(cnpj_distribuidora, '__NULL__')
        || '|' || coalesce(cast(cod_conjunto_uc as varchar), '__NULL__')
    )                                                                       as sk_conjunto,
    cnpj_distribuidora,
    cod_conjunto_uc,
    dsc_conjunto_uc
from base
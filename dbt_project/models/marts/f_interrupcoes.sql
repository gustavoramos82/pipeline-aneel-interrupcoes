with chaves as (
    select
        data_mes_sk,
        ano_mes_ref,
        cnpj_distribuidora,
        md5(
            coalesce(cnpj_distribuidora, '__NULL__')
            || '|' || coalesce(cast(cod_conjunto_uc as varchar), '__NULL__')
        )                                                                   as sk_conjunto,
        md5(
            coalesce(dsc_fato_gerador_origem, '__NULL__')
            || '|' || coalesce(dsc_tipo_interrupcao, '__NULL__')
            || '|' || coalesce(dsc_fato_gerador_causa, '__NULL__')
        )                                                                   as sk_causa,
        dsc_localizacao,
        dsc_motivo_expurgo,
        ide_motivo_interrupcao_legado,
        fl_expurgada,
        fl_curta_duracao,
        fl_outlier_duracao,
        fl_competencia_completa,
        schema_version,
        qtd_interrupcoes_mes,
        qtd_ucs_afetadas_mes,
        duracao_horas_slice,
        chi_horas_slice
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
        sk_causa,
        dsc_localizacao,
        dsc_motivo_expurgo,
        ide_motivo_interrupcao_legado,
        fl_expurgada,
        fl_curta_duracao,
        fl_outlier_duracao,
        fl_competencia_completa,
        schema_version,
        cast(sum(qtd_interrupcoes_mes) as bigint)                           as qtd_interrupcoes,
        cast(sum(qtd_ucs_afetadas_mes) as bigint)                           as qtd_ucs_afetadas,
        sum(duracao_horas_slice)                                            as duracao_horas_soma,
        sum(chi_horas_slice)                                                as chi_horas,
        cast(count(*) as bigint)                                            as qtd_slices_mes
    from chaves
    group by 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13
)

select
    md5(
        cast(data_mes_sk as varchar)
        || '|' || coalesce(cnpj_distribuidora, '__NULL__')
        || '|' || sk_conjunto
        || '|' || sk_causa
        || '|' || coalesce(dsc_localizacao, '__NULL__')
        || '|' || coalesce(dsc_motivo_expurgo, '__NULL__')
        || '|' || coalesce(cast(ide_motivo_interrupcao_legado as varchar), '__NULL__')
        || '|' || coalesce(cast(fl_expurgada as varchar), '__NULL__')
        || '|' || coalesce(cast(fl_curta_duracao as varchar), '__NULL__')
        || '|' || coalesce(cast(fl_outlier_duracao as varchar), '__NULL__')
        || '|' || coalesce(cast(fl_competencia_completa as varchar), '__NULL__')
        || '|' || schema_version
    )                                                                       as sk_fato_mensal,
    *
from agg
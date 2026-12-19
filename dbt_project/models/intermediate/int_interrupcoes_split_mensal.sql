with base as (
    select *
    from {{ ref('int_interrupcoes_unificadas') }}
    where fl_valida_para_metricas
),

mesmo_mes as (
    select
        cnpj_distribuidora,
        cod_conjunto_uc,
        dsc_fato_gerador_origem,
        dsc_tipo_interrupcao,
        dsc_fato_gerador_causa,
        dsc_localizacao,
        dsc_motivo_expurgo,
        ide_motivo_interrupcao_legado,
        fl_expurgada,
        fl_curta_duracao,
        fl_outlier_duracao,
        fl_afet_maior_ativos,
        schema_version,
        qtd_ucs_ativas_conjunto,
        date_trunc('month', dt_inicio)                                      as mes_ref,
        dt_inicio                                                           as dt_inicio_slice,
        dt_fim                                                              as dt_fim_slice,
        false                                                               as fl_split_mes,
        true                                                                as fl_mes_inicio,
        duracao_horas_total                                                 as duracao_horas_slice,
        chi_horas_total                                                     as chi_horas_slice,
        qtd_ucs_afetadas                                                    as qtd_ucs_afetadas_mes,
        1                                                                   as qtd_interrupcoes_mes
    from base
    where date_trunc('month', dt_inicio) = date_trunc('month', dt_fim)
),

cruzou_mes_expandido as (
    select
        b.cnpj_distribuidora,
        b.cod_conjunto_uc,
        b.dsc_fato_gerador_origem,
        b.dsc_tipo_interrupcao,
        b.dsc_fato_gerador_causa,
        b.dsc_localizacao,
        b.dsc_motivo_expurgo,
        b.ide_motivo_interrupcao_legado,
        b.fl_expurgada,
        b.fl_curta_duracao,
        b.fl_outlier_duracao,
        b.fl_afet_maior_ativos,
        b.schema_version,
        b.qtd_ucs_ativas_conjunto,
        t.mes_ref,
        greatest(b.dt_inicio, t.mes_ref)                                    as dt_inicio_slice,
        least(b.dt_fim, t.mes_ref + interval 1 month)                       as dt_fim_slice,
        true                                                                as fl_split_mes,
        (t.mes_ref = date_trunc('month', b.dt_inicio))                      as fl_mes_inicio,
        b.qtd_ucs_afetadas
    from base b
    cross join unnest(
        generate_series(
            date_trunc('month', b.dt_inicio),
            date_trunc('month', b.dt_fim),
            interval 1 month
        )
    ) as t(mes_ref)
    where date_trunc('month', b.dt_inicio) < date_trunc('month', b.dt_fim)
),

cruzou_mes as (
    select
        cnpj_distribuidora,
        cod_conjunto_uc,
        dsc_fato_gerador_origem,
        dsc_tipo_interrupcao,
        dsc_fato_gerador_causa,
        dsc_localizacao,
        dsc_motivo_expurgo,
        ide_motivo_interrupcao_legado,
        fl_expurgada,
        fl_curta_duracao,
        fl_outlier_duracao,
        fl_afet_maior_ativos,
        schema_version,
        qtd_ucs_ativas_conjunto,
        mes_ref,
        dt_inicio_slice,
        dt_fim_slice,
        fl_split_mes,
        fl_mes_inicio,
        epoch(dt_fim_slice - dt_inicio_slice) / 3600.0                      as duracao_horas_slice,
        cast(qtd_ucs_afetadas as double) * (epoch(dt_fim_slice - dt_inicio_slice) / 3600.0) as chi_horas_slice,
        case when fl_mes_inicio then qtd_ucs_afetadas else 0 end            as qtd_ucs_afetadas_mes,
        case when fl_mes_inicio then 1 else 0 end                           as qtd_interrupcoes_mes
    from cruzou_mes_expandido
    where dt_fim_slice > dt_inicio_slice
)

select
    *,
    strftime(mes_ref, '%Y-%m')                                              as ano_mes_ref,
    cast(strftime(mes_ref, '%Y%m%d') as integer)                            as data_mes_sk,
    (mes_ref >= timestamp '2025-01-01' and mes_ref <= timestamp '2026-10-01') as fl_competencia_completa
from mesmo_mes

union all

select
    *,
    strftime(mes_ref, '%Y-%m')                                              as ano_mes_ref,
    cast(strftime(mes_ref, '%Y%m%d') as integer)                            as data_mes_sk,
    (mes_ref >= timestamp '2025-01-01' and mes_ref <= timestamp '2026-10-01') as fl_competencia_completa
from cruzou_mes
with bronze as (
    select 'layout_a_ate_2025' as schema_version, count(*) as qtd_linhas_bronze
    from {{ source('aneel_bronze', 'interrupcoes_2025') }}
    union all
    select 'layout_b_2026_plus' as schema_version, count(*) as qtd_linhas_bronze
    from {{ source('aneel_bronze', 'interrupcoes_2026') }}
),

silver as (
    select
        schema_version,
        count(*)                                                            as qtd_linhas_pos_dedup,
        count(*) filter (where dt_inicio is null or dt_fim is null)         as qtd_datas_nulas,
        count(*) filter (where dt_fim < dt_inicio)                          as qtd_duracao_negativa,
        count(*) filter (where fl_data_futura)                              as qtd_datas_futuras,
        count(*) filter (where fl_ucs_invalida)                             as qtd_ucs_menor_igual_zero,
        count(*) filter (where fl_afet_maior_ativos)                        as qtd_afetadas_maior_ativos,
        count(*) filter (where fl_curta_duracao)                            as qtd_curta_duracao_3min,
        count(*) filter (where fl_outlier_duracao)                          as qtd_outlier_maior_720h,
        count(*) filter (where fl_valida_para_metricas)                     as qtd_linhas_validas_metricas
    from {{ ref('int_interrupcoes_unificadas') }}
    group by 1
)

select
    b.schema_version,
    b.qtd_linhas_bronze,
    s.qtd_linhas_pos_dedup,
    (b.qtd_linhas_bronze - s.qtd_linhas_pos_dedup)                          as qtd_duplicatas_removidas,
    round(100.0 * (b.qtd_linhas_bronze - s.qtd_linhas_pos_dedup) / nullif(b.qtd_linhas_bronze, 0), 2) as pct_duplicatas,
    s.qtd_datas_nulas,
    s.qtd_duracao_negativa,
    s.qtd_datas_futuras,
    s.qtd_ucs_menor_igual_zero,
    s.qtd_afetadas_maior_ativos,
    s.qtd_curta_duracao_3min,
    s.qtd_outlier_maior_720h,
    s.qtd_linhas_validas_metricas,
    round(100.0 * s.qtd_curta_duracao_3min / nullif(s.qtd_linhas_validas_metricas, 0), 2) as pct_curta_duracao
from bronze b
left join silver s using (schema_version)
order by b.schema_version
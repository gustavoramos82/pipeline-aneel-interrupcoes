with uniao as (
    select * from {{ ref('stg_interrupcoes_layout_a') }}
    union all by name
    select * from {{ ref('stg_interrupcoes_layout_b') }}
),

flags as (
    select
        *,
        (dt_inicio is null or dt_fim is null or dt_fim < dt_inicio)          as fl_data_invalida,
        coalesce(
            dt_fim > cast(dat_geracao_dados as timestamp) + interval 1 day,
            false
        )                                                                   as fl_data_futura,
        (qtd_ucs_afetadas is null or qtd_ucs_afetadas <= 0)                 as fl_ucs_invalida,
        (
            qtd_ucs_ativas_conjunto is not null
            and qtd_ucs_ativas_conjunto > 0
            and qtd_ucs_afetadas > qtd_ucs_ativas_conjunto
        )                                                                   as fl_afet_maior_ativos,
        case
            when dt_inicio is not null and dt_fim is not null and dt_fim >= dt_inicio
                then epoch(dt_fim - dt_inicio) / 3600.0
            else null
        end                                                                 as duracao_horas_total,
        case
            when dt_inicio is not null and dt_fim is not null and dt_fim >= dt_inicio
                then epoch(dt_fim - dt_inicio) < 180
            else null
        end                                                                 as fl_curta_duracao,
        case
            when dt_inicio is not null and dt_fim is not null and dt_fim >= dt_inicio
                then epoch(dt_fim - dt_inicio) > (720 * 3600)
            else null
        end                                                                 as fl_outlier_duracao
    from uniao
)

select
    *,
    (not fl_data_invalida and not fl_data_futura and not fl_ucs_invalida)   as fl_valida_para_metricas,
    case
        when not fl_data_invalida and not fl_data_futura and not fl_ucs_invalida
            then cast(qtd_ucs_afetadas as double) * duracao_horas_total
        else 0.0
    end                                                                     as chi_horas_total
from flags
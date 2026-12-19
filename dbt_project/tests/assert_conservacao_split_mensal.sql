with antes as (
    select
        sum(duracao_horas_total) as dur_antes,
        sum(chi_horas_total)     as chi_antes,
        sum(qtd_ucs_afetadas)    as ucs_antes
    from {{ ref('int_interrupcoes_unificadas') }}
    where fl_valida_para_metricas
),

depois as (
    select
        sum(duracao_horas_slice)  as dur_depois,
        sum(chi_horas_slice)      as chi_depois,
        sum(qtd_ucs_afetadas_mes) as ucs_depois
    from {{ ref('int_interrupcoes_split_mensal') }}
)

select
    antes.*,
    depois.*,
    abs(antes.dur_antes - depois.dur_depois) as diff_dur,
    abs(antes.chi_antes - depois.chi_depois) as diff_chi,
    abs(antes.ucs_antes - depois.ucs_depois) as diff_ucs
from antes
cross join depois
where abs(antes.dur_antes - depois.dur_depois) > 0.01
   or abs(antes.chi_antes - depois.chi_depois) > 1.0
   or antes.ucs_antes <> depois.ucs_depois
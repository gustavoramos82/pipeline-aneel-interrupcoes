with dias as (
    select unnest(
        generate_series(date '2025-01-01', date '2026-12-31', interval 1 day)
    )::date as data
)

select
    cast(strftime(data, '%Y%m%d') as integer)                               as data_sk,
    data,
    cast(extract(year from data) as integer)                                as ano,
    cast(extract(month from data) as integer)                               as mes,
    strftime(data, '%Y-%m')                                                 as ano_mes_ref,
    cast(strftime(date_trunc('month', data), '%Y%m%d') as integer)          as data_mes_sk,
    cast(extract(quarter from data) as integer)                             as trimestre,
    case extract(month from data)
        when 1 then 'Jan' when 2 then 'Fev' when 3 then 'Mar' when 4 then 'Abr'
        when 5 then 'Mai' when 6 then 'Jun' when 7 then 'Jul' when 8 then 'Ago'
        when 9 then 'Set' when 10 then 'Out' when 11 then 'Nov' when 12 then 'Dez'
    end                                                                     as nome_mes_abrev,
    cast(extract(isodow from data) as integer)                              as dia_semana_iso,
    (extract(isodow from data) in (6, 7))                                   as fl_fim_de_semana,
    (data >= date '2025-01-01' and data < date '2026-11-01')                as fl_competencia_completa
from dias
order by data
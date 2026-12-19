{{ config(severity = 'warn') }}

select
    schema_version,
    cnpj_distribuidora,
    cod_conjunto_uc,
    id_interrupcao_origem,
    qtd_ucs_afetadas,
    qtd_ucs_ativas_conjunto
from {{ ref('int_interrupcoes_unificadas') }}
where fl_valida_para_metricas
  and fl_afet_maior_ativos
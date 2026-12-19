-- Sem SELECT DISTINCT: auditoria confirmou 0 duplicatas exatas em 8.802.960 linhas.
-- As 864 linhas com (NumCNPJDistribuidora, CodInterrupcao) repetido sao registros
-- distintos (etapas/datas parciais) e devem ser preservados.
select
    cast(DatGeracaoConjuntoDados as date)                                       as dat_geracao_dados,
    lpad(cast(NumCNPJDistribuidora as varchar), 14, '0')                        as cnpj_distribuidora,
    trim(NomAgente)                                                             as nom_agente,
    trim(SigAgente)                                                             as sig_agente,
    cast(CodMunicipioIBGE as bigint)                                            as cod_municipio_ibge,
    trim(CodInterrupcao)                                                        as id_interrupcao_origem,
    trim(CodEvento)                                                             as cod_evento,
    trim(CodOcorrencia)                                                         as cod_ocorrencia,
    cast(CodConjUnidadeConsumidora as bigint)                                   as cod_conjunto_uc,
    coalesce(nullif(trim(DscConjuntoUnidadeConsumidora), ''), 'Não informado')  as dsc_conjunto_uc,
    trim(CodAlimentador)                                                        as cod_alimentador,
    cast(CodSubestacao as varchar)                                              as cod_subestacao,
    cast(AnoCompetencia as bigint)                                              as ano_competencia,
    cast(MesCompetencia as bigint)                                              as mes_competencia,
    coalesce(nullif(trim(DscLocalizacaoInterrupcao), ''), 'Não informado')      as dsc_localizacao,
    coalesce(nullif(trim(DscMotivoExpurgo), ''), 'Não informado')               as dsc_motivo_expurgo,
    cast(null as bigint)                                                        as ide_motivo_interrupcao_legado,
    case
        when trim(DscMotivoExpurgo) = 'Não houve Expurgo' then false
        when DscMotivoExpurgo is null or trim(DscMotivoExpurgo) = '' then null
        else true
    end                                                                         as fl_expurgada,
    coalesce(nullif(trim(DscFatoGeradorTipo), ''), 'Não informado')             as dsc_tipo_interrupcao,
    cast(null as varchar)                                                       as dsc_fato_gerador_legado,
    coalesce(nullif(trim(DscFatoGeradorOrigem), ''), 'Não informado')           as dsc_fato_gerador_origem,
    coalesce(nullif(trim(DscFatoGeradorCausa), ''), 'Não informado')            as dsc_fato_gerador_causa,
    nullif(trim(DscFatoGeradorDetalhe), '')                                     as dsc_fato_gerador_detalhe,
    cast(DatInicioInterrupcao as timestamp)                                     as dt_inicio,
    cast(DatFimInterrupcao as timestamp)                                        as dt_fim,
    cast(NumNivelTensao as bigint)                                              as num_nivel_tensao,
    cast(QtdConsumidoresAfetados as bigint)                                     as qtd_ucs_afetadas,
    cast(QtdConsumidoresAtivos as bigint)                                       as qtd_ucs_ativas_conjunto,
    coalesce(nullif(trim(DscTipoElementoInterrompido), ''), 'Não informado')    as dsc_tipo_elemento,
    'layout_b_2026_plus'                                                        as schema_version
from {{ source('aneel_bronze', 'interrupcoes_2026') }}
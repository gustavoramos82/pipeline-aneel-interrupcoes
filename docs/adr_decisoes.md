# ADR — Decisões Arquiteturais e Achados da Auditoria

## ADR-001: Engine único DuckDB + dbt-duckdb
- **Decisão:** usar DuckDB com `dbt-duckdb` de ponta a ponta (sem misturar Polars).
- **Motivo:** regras relacionais/temporais (deduplicação, split mensal, testes de contrato e Star Schema) ficam mais claras em SQL declarativo, com execução out-of-core via `memory_limit` e `temp_directory`.

## ADR-002: Escopo Brasil completo na Bronze/Silver + agregação mensal na Gold
- **Decisão:** ingerir todas as distribuidoras de 2025 e 2026 (52 em 2025; 51 em 2026) e agregar `f_interrupcoes` no grão mensal sem IBGE/detalhe na camada Gold.
- **Motivo:** permite filtrar qualquer distribuidora no Power BI mantendo o VertiPaq leve (~398 mil linhas em 2026; ~550–700 mil somando 2025–2026).

## ADR-003: Deduplicação assimétrica entre 2025 e 2026
- **Achado 2025:** `19.424.656` linhas brutas reduziram para `9.694.184` linhas únicas (`9.730.472` duplicatas exatas, ~50,09%). Mantido `SELECT DISTINCT` em `stg_interrupcoes_layout_a.sql`.
- **Achado 2026:** `0` duplicatas exatas nas 26 colunas em `8.802.960` linhas. As `864` linhas com `(NumCNPJDistribuidora, CodInterrupcao)` repetido representam registros distintos (complementos/etapas com datas nulas ou horários diferentes). `SELECT DISTINCT` removido de `stg_interrupcoes_layout_b.sql` para preservar os registros e evitar `OutOfMemoryException`.

## ADR-004: Harmonização dos dois dicionários ANEEL
- **Layout A (até dez/2025, 18 col.) vs. Layout B (jan/2026+, 26 col.):** mapeados para esquema canônico único na camada staging.
- `NumCPFCNPJ` / `NumCNPJDistribuidora` convertidos para `VARCHAR` com `LPAD(..., 14, '0')` e `SigAgente` padronizado com `TRIM()`.
- `IdeMotivoInterrupcao` (2025) mantido como código bruto (`fl_expurgada = NULL`) até validação formal no PDF `docs\dicionario_101e4650.pdf`.

## ADR-005: Tratamento de anomalias temporais e competências incompletas
- **Datas futuras (2026):** `61` registros com `DatFimInterrupcao > DatGeracaoConjuntoDados + 1 dia` (chegando a `2031-07-15 13:54:25`) isolados pela flag `fl_data_futura`.
- **Datas nulas (2026):** `20.299` registros marcados com `fl_data_invalida` (fora das métricas de CHI/DEC, mas contabilizados em `mart_qualidade_ingestao`).
- **Sobreposição entre arquivos:** `0` ocorrências coincidentes entre dez/2025 (arquivo 2025) e o único registro de `2025-12-23` presente no arquivo de 2026.
- **Competência incompleta:** `2026-11` possui apenas `622` linhas no Parquet gerado em `2026-12-14`, marcada com `fl_competencia_completa = false`.

## ADR-006: Split mensal conservativo e separação de denominador
- Eventos que atravessam virada de mês (ex.: `2025` indo até `2026-01-28`) têm `duracao_horas_slice` e `chi_horas_slice` rateados proporcionalmente por mês, enquanto `qtd_ucs_afetadas_mes` e `qtd_interrupcoes_mes` ficam apenas no mês de início (evita dobrar FEC).
- `f_conjunto_universo_mes` guarda a mediana mensal de UCs ativas do conjunto em tabela separada para impedir fan-out.

## ADR-007: DEC/FEC Bruto vs. Oficial (PRODIST Módulo 8)
- O painel rotula explicitamente os cálculos como **Bruto** (sem expurgos regulatórios) e oferece visão **Sem Expurgo 2026** baseada em `DscMotivoExpurgo`.
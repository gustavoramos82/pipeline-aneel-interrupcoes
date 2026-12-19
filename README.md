# Pipeline ELT — Interrupções nas Redes de Distribuição (ANEEL)

Pipeline local-first (Medallion) em **Python (`uv`) + DuckDB + `dbt-duckdb`**, alimentando um modelo **Star Schema** em Apache Parquet (Snappy) para o **Power BI Desktop**.

## Fonte de dados
- Portal Dados Abertos ANEEL (`ccb25653-f07b-4f28-84c2-62a89d1f5a56`)
- Recursos processados: `2025` (`layout_a_ate_2025`, 18 colunas) e `2026` (`layout_b_2026_plus`, 26 colunas)
- Escopo: **Brasil completo** (52 distribuidoras em 2025; 51 em 2026), com filtro por empresa no BI

## Fluxo de execução

```bash
# Completo (descoberta CKAN -> download Bronze -> dbt build -> export Gold)
uv run python -m aneel_etl.pipeline

# Reexecutar apenas transformação e exportação Gold (Bronze já baixada)
uv run python -m aneel_etl.pipeline --skip-discover --skip-extract
```

## Camadas
- **Bronze (`data/bronze/aneel_interrupcoes/`):** Parquets originais com controle de SHA-256 em `data/_manifest.json`.
- **Silver (`staging` / `intermediate` no `data/warehouse.duckdb`):** deduplicação de 2025 (`19.424.656 -> 9.694.184`), preservação de 2026 (`8.802.960`), harmonização dos dois layouts, flag de datas futuras (`61` em 2026) e split mensal conservativo.
- **Gold (`data/gold/*.parquet`):** `f_interrupcoes`, `f_conjunto_universo_mes`, `d_calendario`, `d_distribuidora`, `d_conjunto_eletrico`, `d_causa_interrupcao` e `mart_qualidade_ingestao`.
- **BI (`bi/dax_measures.md`):** relacionamentos `1:*` em direção única e medidas DAX de CHI, DEC/FEC bruto e DEC/FEC sem expurgo 2026.

Decisões e achados completos da auditoria em [`docs/adr_decisoes.md`](docs/adr_decisoes.md).
from __future__ import annotations

from pathlib import Path
import duckdb

META_COLS = {"_source_resource_id", "_schema_version", "_ingested_at"}


def fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def non_meta_cols_sql(con: duckdb.DuckDBPyConnection, path_sql: str) -> str:
    desc = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{path_sql}')").fetchall()
    return ", ".join(f'"{r[0]}"' for r in desc if r[0] not in META_COLS)


def main() -> None:
    root = Path.cwd()
    p25 = (root / "data/bronze/aneel_interrupcoes/interrupcoes_2025.parquet").as_posix().replace("'", "''")
    p26 = (root / "data/bronze/aneel_interrupcoes/interrupcoes_2026.parquet").as_posix().replace("'", "''")

    tmp_dir = root / "data" / ".duckdb_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(":memory:")
    con.execute("PRAGMA preserve_insertion_order=false;")
    con.execute(f"SET temp_directory='{tmp_dir.as_posix().replace(chr(39), chr(39)*2)}';")

    # === 2025 ===
    print("=== AUDITORIA 2025 (BRASIL) ===")
    cols25 = non_meta_cols_sql(con, p25)
    dup_hist_25 = con.execute(f"""
        WITH grp AS (
            SELECT COUNT(*) AS qtd_copias
            FROM (SELECT {cols25} FROM read_parquet('{p25}'))
            GROUP BY ALL
        )
        SELECT qtd_copias, COUNT(*) AS linhas_unicas, SUM(qtd_copias) AS linhas_totais
        FROM grp
        GROUP BY 1
        ORDER BY 1
    """).fetchall()
    print("  -- Histograma de duplicatas exatas (2025) --")
    for copias, unicas, totais in dup_hist_25:
        print(f"    {copias}x: {fmt(unicas)} linhas unicas ({fmt(totais)} no arquivo)")

    k25 = con.execute(f"""
        SELECT
            COUNT(*),
            COUNT(DISTINCT NumCPFCNPJ),
            COUNT(DISTINCT NumOrdemInterrupcao),
            COUNT(DISTINCT (NumCPFCNPJ, NumOrdemInterrupcao)),
            COUNT(DISTINCT (NumCPFCNPJ, IdeConjuntoUnidadeConsumidora, NumOrdemInterrupcao)),
            COUNT(*) FILTER (WHERE NumOrdemInterrupcao IS NULL)
        FROM read_parquet('{p25}')
    """).fetchone()
    print(f"  chaves 2025: total={fmt(k25[0])} | cnpjs={fmt(k25[1])} | ordem={fmt(k25[2])} | cnpj+ordem={fmt(k25[3])} | cnpj+conj+ordem={fmt(k25[4])} | ordem_nula={fmt(k25[5])}")

    print("\n  -- Meses 2025 (por DatInicioInterrupcao) --")
    for yr, mo, q in con.execute(f"""
        SELECT EXTRACT(YEAR FROM DatInicioInterrupcao), EXTRACT(MONTH FROM DatInicioInterrupcao), COUNT(*)
        FROM read_parquet('{p25}')
        GROUP BY 1, 2 ORDER BY 1, 2
    """).fetchall():
        print(f"    {yr}-{str(mo).zfill(2)}: {fmt(q)}")

    print("\n  -- DscTipoInterrupcao (2025) --")
    for v, q in con.execute(f"""
        SELECT DscTipoInterrupcao, COUNT(*) FROM read_parquet('{p25}')
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall():
        print(f"    {fmt(q):>10} | {v!r}")

    print("\n  -- IdeMotivoInterrupcao (2025) --")
    for v, q in con.execute(f"""
        SELECT IdeMotivoInterrupcao, COUNT(*) FROM read_parquet('{p25}')
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchall():
        print(f"    {fmt(q):>10} | {v!r}")

    a25 = con.execute(f"""
        SELECT
            COUNT(*) FILTER (WHERE DatInicioInterrupcao IS NULL OR DatFimInterrupcao IS NULL),
            COUNT(*) FILTER (WHERE DatFimInterrupcao < DatInicioInterrupcao),
            COUNT(*) FILTER (WHERE epoch(DatFimInterrupcao - DatInicioInterrupcao) < 180),
            COUNT(*) FILTER (WHERE epoch(DatFimInterrupcao - DatInicioInterrupcao) > 720 * 3600),
            COUNT(*) FILTER (WHERE NumUnidadeConsumidora IS NULL OR NumUnidadeConsumidora <= 0),
            COUNT(*) FILTER (WHERE NumUnidadeConsumidora > NumConsumidorConjunto)
        FROM read_parquet('{p25}')
    """).fetchone()
    print(f"  anomalias 2025: datas_nulas={fmt(a25[0])} | dur_neg={fmt(a25[1])} | <3min={fmt(a25[2])} | >720h={fmt(a25[3])} | ucs<=0={fmt(a25[4])} | afet>conj={fmt(a25[5])}")

    # === 2026 ===
    print("\n=== AUDITORIA 2026 (BRASIL) ===")
    cols26 = non_meta_cols_sql(con, p26)
    dup_hist_26 = con.execute(f"""
        WITH grp AS (
            SELECT COUNT(*) AS qtd_copias
            FROM (SELECT {cols26} FROM read_parquet('{p26}'))
            GROUP BY ALL
        )
        SELECT qtd_copias, COUNT(*) AS linhas_unicas, SUM(qtd_copias) AS linhas_totais
        FROM grp
        GROUP BY 1
        ORDER BY 1
    """).fetchall()
    print("  -- Histograma de duplicatas exatas (2026) --")
    for copias, unicas, totais in dup_hist_26:
        print(f"    {copias}x: {fmt(unicas)} linhas unicas ({fmt(totais)} no arquivo)")

    k26 = con.execute(f"""
        SELECT
            COUNT(*),
            COUNT(DISTINCT NumCNPJDistribuidora),
            COUNT(DISTINCT CodInterrupcao),
            COUNT(DISTINCT (NumCNPJDistribuidora, CodInterrupcao)),
            COUNT(DISTINCT CodOcorrencia),
            COUNT(*) FILTER (WHERE CodInterrupcao IS NULL),
            COUNT(*) FILTER (WHERE CodMunicipioIBGE IS NULL),
            COUNT(*) FILTER (WHERE CodSubestacao IS NULL)
        FROM read_parquet('{p26}')
    """).fetchone()
    print(f"  chaves 2026: total={fmt(k26[0])} | cnpjs={fmt(k26[1])} | cod_int={fmt(k26[2])} | cnpj+cod_int={fmt(k26[3])} | cod_oc={fmt(k26[4])}")
    print(f"  nulos 2026 : cod_int={fmt(k26[5])} | ibge={fmt(k26[6])} | subestacao={fmt(k26[7])}")

    for col in ("DscFatoGeradorOrigem", "DscFatoGeradorTipo", "DscLocalizacaoInterrupcao", "DscTipoElementoInterrompido"):
        print(f"\n  -- {col} (2026) --")
        for v, q in con.execute(f"""
            SELECT {col}, COUNT(*) FROM read_parquet('{p26}')
            GROUP BY 1 ORDER BY 2 DESC LIMIT 10
        """).fetchall():
            print(f"    {fmt(q):>10} | {v!r}")

    a26 = con.execute(f"""
        SELECT
            COUNT(*) FILTER (WHERE DatInicioInterrupcao IS NULL OR DatFimInterrupcao IS NULL),
            COUNT(*) FILTER (WHERE DatFimInterrupcao < DatInicioInterrupcao),
            COUNT(*) FILTER (WHERE epoch(DatFimInterrupcao - DatInicioInterrupcao) < 180),
            COUNT(*) FILTER (WHERE epoch(DatFimInterrupcao - DatInicioInterrupcao) > 720 * 3600),
            COUNT(*) FILTER (WHERE QtdConsumidoresAfetados IS NULL OR QtdConsumidoresAfetados <= 0),
            COUNT(*) FILTER (WHERE QtdConsumidoresAfetados > QtdConsumidoresAtivos)
        FROM read_parquet('{p26}')
    """).fetchone()
    print(f"\n  anomalias 2026: datas_nulas={fmt(a26[0])} | dur_neg={fmt(a26[1])} | <3min={fmt(a26[2])} | >720h={fmt(a26[3])} | ucs<=0={fmt(a26[4])} | afet>ativos={fmt(a26[5])}")

    # === DIMENSAO DISTRIBUIDORA ENTRE ANOS ===
    print("\n=== CONSISTENCIA DE DISTRIBUIDORAS (2025 vs 2026) ===")
    d_stats = con.execute(f"""
        WITH d25 AS (
            SELECT lpad(CAST(NumCPFCNPJ AS VARCHAR), 14, '0') AS cnpj,
                   COUNT(DISTINCT TRIM(SigAgente)) AS sigs_25
            FROM read_parquet('{p25}') GROUP BY 1
        ),
        d26 AS (
            SELECT lpad(CAST(NumCNPJDistribuidora AS VARCHAR), 14, '0') AS cnpj,
                   COUNT(DISTINCT TRIM(SigAgente)) AS sigs_26
            FROM read_parquet('{p26}') GROUP BY 1
        )
        SELECT
            COUNT(*) FILTER (WHERE d25.cnpj IS NOT NULL AND d26.cnpj IS NOT NULL) AS em_ambos,
            COUNT(*) FILTER (WHERE d25.cnpj IS NOT NULL AND d26.cnpj IS NULL) AS so_2025,
            COUNT(*) FILTER (WHERE d25.cnpj IS NULL AND d26.cnpj IS NOT NULL) AS so_2026,
            COUNT(*) FILTER (WHERE COALESCE(d25.sigs_25, 0) > 1 OR COALESCE(d26.sigs_26, 0) > 1) AS cnpj_com_multi_sigla
        FROM d25 FULL OUTER JOIN d26 USING (cnpj)
    """).fetchone()
    print(f"  ambos_anos={d_stats[0]} | so_2025={d_stats[1]} | so_2026={d_stats[2]} | multi_sigla={d_stats[3]}")

    # === ESTIMATIVA DE TAMANHO DA GOLD PARA O POWER BI ===
    print("\n=== CARDINALIDADE ESTIMADA DA GOLD (2026) ===")
    g26 = con.execute(f"""
        SELECT
            (SELECT COUNT(*) FROM (
                SELECT DISTINCT AnoCompetencia, MesCompetencia, NumCNPJDistribuidora, CodConjUnidadeConsumidora
                FROM read_parquet('{p26}')
            )) AS universo_conj_mes,
            (SELECT COUNT(*) FROM (
                SELECT DISTINCT AnoCompetencia, MesCompetencia, NumCNPJDistribuidora, CodConjUnidadeConsumidora,
                       DscFatoGeradorOrigem, DscFatoGeradorTipo, DscFatoGeradorCausa, DscMotivoExpurgo,
                       DscLocalizacaoInterrupcao, (epoch(DatFimInterrupcao - DatInicioInterrupcao) < 180)
                FROM read_parquet('{p26}')
            )) AS mensal_sem_ibge_detalhe,
            (SELECT COUNT(*) FROM (
                SELECT DISTINCT AnoCompetencia, MesCompetencia, NumCNPJDistribuidora, CodConjUnidadeConsumidora,
                       CodMunicipioIBGE, DscFatoGeradorOrigem, DscFatoGeradorTipo, DscFatoGeradorCausa,
                       DscFatoGeradorDetalhe, DscMotivoExpurgo, DscLocalizacaoInterrupcao,
                       (epoch(DatFimInterrupcao - DatInicioInterrupcao) < 180)
                FROM read_parquet('{p26}')
            )) AS mensal_com_ibge_detalhe,
            (SELECT COUNT(*) FROM (
                SELECT DISTINCT CAST(DatInicioInterrupcao AS DATE), NumCNPJDistribuidora, CodConjUnidadeConsumidora,
                       DscFatoGeradorTipo, DscFatoGeradorCausa, DscMotivoExpurgo
                FROM read_parquet('{p26}')
            )) AS diario_sem_ibge,
            (SELECT COUNT(*) FROM (
                SELECT DISTINCT AnoCompetencia, MesCompetencia, NumCNPJDistribuidora, DscFatoGeradorTipo,
                       EXTRACT(ISODOW FROM DatInicioInterrupcao), EXTRACT(HOUR FROM DatInicioInterrupcao)
                FROM read_parquet('{p26}')
            )) AS heatmap_hora
    """).fetchone()
    print(f"  f_conjunto_universo_mes   : {fmt(g26[0])} linhas")
    print(f"  mensal (sem IBGE/detalhe) : {fmt(g26[1])} linhas")
    print(f"  mensal (com IBGE/detalhe) : {fmt(g26[2])} linhas")
    print(f"  diario (sem IBGE)         : {fmt(g26[3])} linhas")
    print(f"  f_heatmap_hora            : {fmt(g26[4])} linhas")


if __name__ == "__main__":
    main()
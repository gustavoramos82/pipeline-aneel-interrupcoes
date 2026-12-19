from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import duckdb
import yaml

ID_2025 = "691de320-cb3d-471b-b9ec-8c1b86af8c83"
ID_2026 = "cf722d0b-aa04-4681-bcd9-8a737e857182"


def get_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "config" / "settings.yml").exists():
        return cwd
    return Path(__file__).resolve().parents[2]


def find_col(cols: set[str], candidates: list[str]) -> str:
    for c in candidates:
        if c in cols:
            return c
    raise KeyError(f"Nenhuma das colunas {candidates} encontrada em {sorted(cols)}")


def main() -> None:
    root = get_project_root()
    settings = yaml.safe_load(
        (root / "config" / "settings.yml").read_text(encoding="utf-8")
    )
    manifest = json.loads(
        (root / settings["paths"]["manifest"]).read_text(encoding="utf-8")
    )
    by_id = {r["id"]: r for r in manifest["resources"]}

    url_2025 = by_id[ID_2025]["url"].replace("'", "''")
    url_2026 = by_id[ID_2026]["url"].replace("'", "''")

    con = duckdb.connect(":memory:")
    con.execute("INSTALL httpfs; LOAD httpfs;")

    # 1. Esquema completo de 2025 e 2026
    desc_2025 = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{url_2025}')").fetchall()
    desc_2026 = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{url_2026}')").fetchall()
    cols_2025 = {r[0] for r in desc_2025}
    cols_2026 = {r[0] for r in desc_2026}

    print(f"\n=== COLUNAS 2025 ({len(desc_2025)}) ===")
    for name, dtype, *_ in desc_2025:
        print(f"  {name}: {dtype}")

    print(f"\n=== COLUNAS 2026 ({len(desc_2026)}) ===")
    for name, dtype, *_ in desc_2026:
        print(f"  {name}: {dtype}")

    # 2. Cobertura mensal em 2026
    print("\n=== COBERTURA MENSAL 2026 ===")
    months = con.execute(
        f"""
        SELECT AnoCompetencia, MesCompetencia, COUNT(*) AS linhas
        FROM read_parquet('{url_2026}')
        GROUP BY ALL
        ORDER BY AnoCompetencia, MesCompetencia
        """
    ).fetchall()
    for ano, mes, qtd in months:
        print(f"  {ano}-{str(mes).zfill(2)}: {qtd:,}".replace(",", "."))

    # 3. Contagem por distribuidora (2025 + 2026) usando CNPJ só dígitos
    agent_25 = find_col(cols_2025, ["NomAgenteRegulado", "NomAgente"])
    cnpj_25 = find_col(cols_2025, ["NumCPFCNPJ", "NumCNPJDistribuidora"])
    agent_26 = find_col(cols_2026, ["NomAgente", "NomAgenteRegulado"])
    cnpj_26 = find_col(cols_2026, ["NumCNPJDistribuidora", "NumCPFCNPJ"])

    sql_dist = f"""
    WITH d25 AS (
        SELECT
            regexp_replace(CAST("{cnpj_25}" AS VARCHAR), '[^0-9]', '', 'g') AS cnpj,
            ANY_VALUE(CAST("{agent_25}" AS VARCHAR)) AS nome_2025,
            COUNT(*) AS linhas_2025
        FROM read_parquet('{url_2025}')
        GROUP BY 1
    ),
    d26 AS (
        SELECT
            regexp_replace(CAST("{cnpj_26}" AS VARCHAR), '[^0-9]', '', 'g') AS cnpj,
            ANY_VALUE(CAST("{agent_26}" AS VARCHAR)) AS nome_2026,
            COUNT(*) AS linhas_2026
        FROM read_parquet('{url_2026}')
        GROUP BY 1
    )
    SELECT
        COALESCE(d26.cnpj, d25.cnpj) AS cnpj,
        COALESCE(d26.nome_2026, d25.nome_2025) AS distribuidora,
        COALESCE(d25.linhas_2025, 0) AS linhas_2025,
        COALESCE(d26.linhas_2026, 0) AS linhas_2026,
        COALESCE(d25.linhas_2025, 0) + COALESCE(d26.linhas_2026, 0) AS total_25_26
    FROM d25
    FULL OUTER JOIN d26 USING (cnpj)
    ORDER BY linhas_2026 DESC
    """
    rows = con.execute(sql_dist).fetchall()

    print("\n=== DISTRIBUIDORAS (TOP 25 POR LINHAS EM 2026) ===")
    print(f"{'CNPJ':<16} {'2025':>10} {'2026':>10} {'25+26':>11}  DISTRIBUIDORA")
    for cnpj, nome, l25, l26, tot in rows[:25]:
        print(f"{str(cnpj):<16} {l25:>10,} {l26:>10,} {tot:>11,}  {nome}".replace(",", "."))

    sweet_spot = [r for r in rows if 450_000 <= r[4] <= 1_100_000]
    print(f"\n=== NA FAIXA ALVO (450k a 1,1M SOMANDO 2025+2026): {len(sweet_spot)} empresas ===")
    for cnpj, nome, l25, l26, tot in sweet_spot:
        print(f"  {cnpj} | 2025={l25:,} | 2026={l26:,} | total={tot:,} | {nome}".replace(",", "."))

    # 4. Valores de DscMotivoExpurgo em 2026
    print("\n=== TOP 15 DscMotivoExpurgo (2026) ===")
    expurgos = con.execute(
        f"""
        SELECT DscMotivoExpurgo, COUNT(*) AS linhas
        FROM read_parquet('{url_2026}')
        GROUP BY ALL
        ORDER BY linhas DESC
        LIMIT 15
        """
    ).fetchall()
    for val, qtd in expurgos:
        print(f"  {qtd:>10,} | {val!r}".replace(",", "."))

    # 5. Amostra rápida de 2 linhas de 2026
    print("\n=== AMOSTRA 2026 (2 LINHAS) ===")
    rel = con.execute(f"SELECT * FROM read_parquet('{url_2026}') LIMIT 2")
    col_names = [d[0] for d in rel.description]
    for i, sample in enumerate(rel.fetchall(), 1):
        print(f"-- Linha {i} --")
        for k, v in zip(col_names, sample):
            print(f"  {k}: {v!r}")

    # Salva resultado completo em JSON para reaproveitar depois
    out_path = root / "data" / "_profile_25_26.json"
    out_path.write_text(
        json.dumps(
            {
                "schema_2025": [{"name": r[0], "type": r[1]} for r in desc_2025],
                "schema_2026": [{"name": r[0], "type": r[1]} for r in desc_2026],
                "months_2026": [{"ano": a, "mes": m, "linhas": q} for a, m, q in months],
                "distributors": [
                    {
                        "cnpj": c,
                        "nome": n,
                        "linhas_2025": l25,
                        "linhas_2026": l26,
                        "total_25_26": t,
                    }
                    for c, n, l25, l26, t in rows
                ],
                "expurgos_2026": [{"motivo": v, "linhas": q} for v, q in expurgos],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"\nPerfil salvo em: {out_path}")


if __name__ == "__main__":
    main()
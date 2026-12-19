from __future__ import annotations

from pathlib import Path

import duckdb
import yaml

GOLD_TABLES = [
    "f_interrupcoes",
    "f_conjunto_universo_mes",
    "d_calendario",
    "d_distribuidora",
    "d_conjunto_eletrico",
    "d_causa_interrupcao",
    "mart_qualidade_ingestao",
]


def get_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "config" / "settings.yml").exists():
        return cwd
    return Path(__file__).resolve().parents[2]


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def main() -> None:
    root = get_project_root()
    settings = yaml.safe_load(
        (root / "config" / "settings.yml").read_text(encoding="utf-8")
    )
    warehouse_path = root / settings["paths"]["warehouse"]
    gold_dir = root / settings["paths"]["gold_dir"]
    gold_dir.mkdir(parents=True, exist_ok=True)

    if not warehouse_path.exists():
        raise FileNotFoundError(f"Warehouse DuckDB não encontrado: {warehouse_path}")

    con = duckdb.connect(str(warehouse_path), read_only=True)

    schemas = {
        row[0]
        for row in con.execute(
            "SELECT DISTINCT table_schema FROM information_schema.tables"
        ).fetchall()
    }
    gold_schema = next(
        (s for s in ("main_gold", "gold") if s in schemas),
        None,
    )
    if gold_schema is None:
        raise RuntimeError(f"Schema Gold não encontrado no DuckDB. Schemas: {sorted(schemas)}")

    print(f"\n=== EXPORTANDO GOLD ({gold_schema} -> {gold_dir}) ===")
    for table in GOLD_TABLES:
        out_path = gold_dir / f"{table}.parquet"
        tmp_path = out_path.with_suffix(".parquet.tmp")
        safe_tmp = tmp_path.as_posix().replace("'", "''")
        fqn = f'"{gold_schema}"."{table}"'
        try:
            con.execute(
                f"""
                COPY (SELECT * FROM {fqn})
                TO '{safe_tmp}'
                (FORMAT PARQUET, COMPRESSION SNAPPY);
                """
            )
            tmp_path.replace(out_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

        rows = int(con.execute(f"SELECT COUNT(*) FROM {fqn}").fetchone()[0])
        size_mb = out_path.stat().st_size / (1024 * 1024)
        print(f"  {table:<28} -> {fmt_int(rows):>10} linhas | {size_mb:6.2f} MB")

    print("\n=== AUDITORIA DA GOLD (mart_qualidade_ingestao) ===")
    rel = con.execute(f'SELECT * FROM "{gold_schema}"."mart_qualidade_ingestao"')
    cols = [d[0] for d in rel.description]
    for row in rel.fetchall():
        print(dict(zip(cols, row)))

    con.close()


if __name__ == "__main__":
    main()
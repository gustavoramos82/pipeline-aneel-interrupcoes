from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import duckdb
import yaml


def get_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "config" / "settings.yml").exists():
        return cwd
    return Path(__file__).resolve().parents[2]


def load_settings(root: Path) -> dict[str, Any]:
    return yaml.safe_load(
        (root / "config" / "settings.yml").read_text(encoding="utf-8")
    )


def inspect_parquet_remote(
    con: duckdb.DuckDBPyConnection, url: str, skip_count: bool = False
) -> dict[str, Any]:
    safe_url = url.replace("'", "''")
    desc_rows = con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{safe_url}')"
    ).fetchall()
    columns = [{"name": row[0], "type": row[1]} for row in desc_rows]

    row_count: int | None = None
    count_error: str | None = None
    if not skip_count:
        try:
            row_count = int(
                con.execute(
                    f"SELECT COUNT(*) FROM read_parquet('{safe_url}')"
                ).fetchone()[0]
            )
        except Exception as exc:
            count_error = str(exc)

    return {
        "column_count": len(columns),
        "columns": columns,
        "row_count": row_count,
        "count_error": count_error,
    }


def compute_diff(
    base_cols: list[dict[str, str]], other_cols: list[dict[str, str]]
) -> dict[str, Any]:
    base_map = {c["name"]: c["type"] for c in base_cols}
    other_map = {c["name"]: c["type"] for c in other_cols}

    removed = sorted(set(base_map) - set(other_map))
    added = sorted(set(other_map) - set(base_map))
    type_changes = [
        {"column": col, "base_type": base_map[col], "other_type": other_map[col]}
        for col in sorted(set(base_map) & set(other_map))
        if base_map[col] != other_map[col]
    ]
    return {
        "only_in_base": removed,
        "only_in_other": added,
        "type_changes": type_changes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspeciona esquemas Parquet remotos e compara layouts."
    )
    parser.add_argument(
        "--indices",
        type=str,
        default=None,
        help="Indices dos Parquets listados pelo discover.py (ex.: 0,5,-1).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Inspeciona todos os Parquets do manifesto.",
    )
    parser.add_argument(
        "--skip-count",
        action="store_true",
        help="Pula SELECT COUNT(*) para acelerar inspeção apenas de colunas.",
    )
    args = parser.parse_args()

    root = get_project_root()
    settings = load_settings(root)
    manifest_path = root / settings["paths"]["manifest"]
    report_path = root / settings["paths"]["schema_report"]

    if not manifest_path.exists():
        raise FileNotFoundError(
            "Manifesto não encontrado. Rode antes: uv run python -m aneel_etl.discover"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    parquets = [
        r for r in manifest.get("resources", [])
        if r.get("format") == "PARQUET" or (r.get("url") or "").lower().endswith(".parquet")
    ]
    parquets.sort(key=lambda r: ((r.get("name") or ""), (r.get("last_modified") or "")))

    if not parquets:
        print("Nenhum recurso Parquet encontrado no manifesto.")
        return

    if args.all:
        selected_indices = list(range(len(parquets)))
    elif args.indices:
        selected_indices = [int(i.strip()) for i in args.indices.split(",")]
    else:
        # Padrão: primeiro e último Parquet para detectar quebra de esquema
        selected_indices = [0] if len(parquets) == 1 else [0, len(parquets) - 1]

    con = duckdb.connect(":memory:")
    try:
        con.execute("INSTALL httpfs; LOAD httpfs;")
    except Exception as exc:
        raise RuntimeError(
            f"Falha ao carregar extensão httpfs do DuckDB (verifique firewall/proxy): {exc}"
        ) from exc

    results: list[dict[str, Any]] = []
    for raw_idx in selected_indices:
        res = parquets[raw_idx]
        print(f"Inspecionando [{raw_idx}] {res['name']} ...")
        info = inspect_parquet_remote(con, res["url"], skip_count=args.skip_count)
        entry = {
            "index": raw_idx,
            "id": res["id"],
            "name": res["name"],
            "last_modified": res["last_modified"],
            "url": res["url"],
            **info,
        }
        results.append(entry)
        linhas = (
            f"{info['row_count']:,}".replace(",", ".")
            if info["row_count"] is not None
            else f"n/d ({info['count_error']})"
        )
        print(f"  -> {info['column_count']} colunas | {linhas} linhas")

    diffs: list[dict[str, Any]] = []
    if len(results) >= 2:
        base = results[0]
        print(f"\n=== DIFF DE ESQUEMA (base: {base['name']}) ===")
        for other in results[1:]:
            d = compute_diff(base["columns"], other["columns"])
            diffs.append(
                {
                    "base_name": base["name"],
                    "other_name": other["name"],
                    **d,
                }
            )
            print(f"\nContra: {other['name']}")
            print(f"  Somente na base : {d['only_in_base'] or 'nenhuma'}")
            print(f"  Somente no novo : {d['only_in_other'] or 'nenhuma'}")
            print(f"  Tipos alterados : {d['type_changes'] or 'nenhuma'}")

    report = {"inspected": results, "diffs": diffs}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"\nRelatório salvo em: {report_path}")


if __name__ == "__main__":
    main()
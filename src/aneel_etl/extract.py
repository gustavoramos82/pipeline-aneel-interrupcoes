from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb
import httpx
import yaml


def get_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "config" / "settings.yml").exists():
        return cwd
    return Path(__file__).resolve().parents[2]


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def normalize_cnpjs(raw_cnpjs: list[str]) -> tuple[list[str], list[int]]:
    str_list: list[str] = []
    int_list: list[int] = []
    for raw in raw_cnpjs:
        digits = re.sub(r"\D", "", str(raw))
        if not digits:
            continue
        padded = digits.zfill(14)
        if len(padded) != 14:
            raise ValueError(f"CNPJ inválido no settings.yml: {raw!r}")
        str_list.append(padded)
        int_list.append(int(padded))
    return sorted(set(str_list)), sorted(set(int_list))


def download_direct(url: str, out_path: Path, tmp_path: Path) -> None:
    timeout = httpx.Timeout(connect=30.0, read=120.0, write=30.0, pool=30.0)
    try:
        with httpx.stream("GET", url, follow_redirects=True, timeout=timeout) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0) or 0)
            downloaded = 0
            last_reported_mb = -20
            with tmp_path.open("wb") as f:
                for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                    f.write(chunk)
                    downloaded += len(chunk)
                    mb = downloaded / (1024 * 1024)
                    if mb - last_reported_mb >= 20 or (total and downloaded >= total):
                        last_reported_mb = int(mb)
                        if total:
                            pct = (downloaded / total) * 100
                            total_mb = total / (1024 * 1024)
                            print(f"\r  baixando: {mb:.1f} / {total_mb:.1f} MB ({pct:.0f}%)", end="", flush=True)
                        else:
                            print(f"\r  baixando: {mb:.1f} MB", end="", flush=True)
        print()
        tmp_path.replace(out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def extract_filtered_duckdb(
    con: duckdb.DuckDBPyConnection,
    url: str,
    cnpj_col: str,
    cnpj_ints: list[int],
    res_id: str,
    schema_version: str,
    out_path: Path,
    tmp_path: Path,
) -> None:
    safe_url = url.replace("'", "''")
    safe_tmp = tmp_path.as_posix().replace("'", "''")
    in_values = ", ".join(str(v) for v in cnpj_ints)
    query = f"""
    COPY (
        SELECT
            *,
            '{res_id}' AS _source_resource_id,
            '{schema_version}' AS _schema_version,
            CURRENT_TIMESTAMP AS _ingested_at
        FROM read_parquet('{safe_url}')
        WHERE "{cnpj_col}" IN ({in_values})
    )
    TO '{safe_tmp}'
    (FORMAT PARQUET, COMPRESSION SNAPPY);
    """
    try:
        con.execute(query)
        tmp_path.replace(out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extrai Parquets ANEEL (completo ou recortado por CNPJ) para a camada Bronze."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Rebaixa mesmo se last_modified, modo e filtro não mudaram.",
    )
    args = parser.parse_args()

    root = get_project_root()
    settings = load_yaml(root / "config" / "settings.yml")
    manifest_path = root / settings["paths"]["manifest"]
    bronze_dir = root / settings["paths"]["bronze_dir"]
    bronze_dir.mkdir(parents=True, exist_ok=True)

    if not manifest_path.exists():
        raise FileNotFoundError(
            "Manifesto não encontrado. Rode antes: uv run python -m aneel_etl.discover"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    resources_by_id = {r["id"]: r for r in manifest.get("resources", [])}

    cnpj_strs, cnpj_ints = normalize_cnpjs(
        settings["extract"].get("distributor_cnpjs") or []
    )
    mode = "duckdb_filtered" if cnpj_ints else "direct_download"
    targets = settings["extract"].get("targets") or []
    if not targets:
        raise ValueError("Nenhum target configurado em extract.targets no settings.yml.")

    con = duckdb.connect(":memory:")
    if mode == "duckdb_filtered":
        con.execute("INSTALL httpfs; LOAD httpfs;")

    changed = False
    for target in targets:
        res_id = target["resource_id"]
        if res_id not in resources_by_id:
            raise KeyError(f"resource_id não encontrado no manifesto: {res_id}")

        res = resources_by_id[res_id]
        schema_version = target["schema_version"]
        out_path = bronze_dir / target["output_file"]
        tmp_path = out_path.with_suffix(".parquet.tmp")

        already_synced = (
            not args.force
            and out_path.exists()
            and res.get("last_modified_downloaded") == res.get("last_modified")
            and res.get("cnpj_filter") == cnpj_strs
            and res.get("extraction_mode") == mode
        )
        if already_synced:
            print(f"[SKIP] {out_path.name} já atualizado (mod={res.get('last_modified')}).")
            continue

        escopo = f"filtro={cnpj_strs}" if cnpj_strs else "BRASIL COMPLETO"
        print(f"[EXTRACT:{mode}] {res['name']} -> {out_path.name} ({escopo})")

        if mode == "direct_download":
            download_direct(res["url"], out_path, tmp_path)
        else:
            extract_filtered_duckdb(
                con=con,
                url=res["url"],
                cnpj_col=target["cnpj_column"],
                cnpj_ints=cnpj_ints,
                res_id=res_id,
                schema_version=schema_version,
                out_path=out_path,
                tmp_path=tmp_path,
            )

        safe_out = out_path.as_posix().replace("'", "''")
        rows_saved = int(
            con.execute(f"SELECT COUNT(*) FROM read_parquet('{safe_out}')").fetchone()[0]
        )
        digest = sha256_file(out_path)
        size_mb = out_path.stat().st_size / (1024 * 1024)

        res["local_path"] = out_path.relative_to(root).as_posix()
        res["sha256_local"] = digest
        res["last_modified_downloaded"] = res.get("last_modified")
        res["rows_saved"] = rows_saved
        res["cnpj_filter"] = cnpj_strs
        res["extraction_mode"] = mode
        res["schema_version"] = schema_version
        res["extracted_at"] = datetime.now(timezone.utc).isoformat()
        changed = True

        print(f"  -> {fmt_int(rows_saved)} linhas | {size_mb:.1f} MB | sha256={digest[:12]}...")

    if changed:
        manifest_path.write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(f"\nManifesto atualizado em: {manifest_path}")


if __name__ == "__main__":
    main()
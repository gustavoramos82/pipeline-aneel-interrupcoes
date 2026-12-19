from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml


def get_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "config" / "settings.yml").exists():
        return cwd
    return Path(__file__).resolve().parents[2]


def find_dbt_executable() -> str:
    sibling = Path(sys.executable).parent / ("dbt.exe" if os.name == "nt" else "dbt")
    if sibling.exists():
        return str(sibling)
    found = shutil.which("dbt")
    if found:
        return found
    raise FileNotFoundError("Executável 'dbt' não encontrado no ambiente virtual.")


def run_cmd(cmd: list[str], env: dict[str, str] | None = None, cwd: Path | None = None) -> None:
    print(f"\n>>> {' '.join(cmd)}")
    subprocess.run(cmd, check=True, env=env, cwd=cwd)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline ELT ANEEL Interrupções")
    parser.add_argument("--skip-discover", action="store_true")
    parser.add_argument("--skip-extract", action="store_true")
    parser.add_argument("--skip-dbt", action="store_true")
    parser.add_argument("--skip-export", action="store_true")
    parser.add_argument("--force-extract", action="store_true")
    args = parser.parse_args()

    root = get_project_root()
    settings = yaml.safe_load(
        (root / "config" / "settings.yml").read_text(encoding="utf-8")
    )

    bronze_dir = (root / settings["paths"]["bronze_dir"]).resolve()
    warehouse_path = (root / settings["paths"]["warehouse"]).resolve()
    local_app_data = os.environ.get("LOCALAPPDATA")
    tmp_dir = (
        Path(local_app_data) / "aneel_duckdb_tmp"
        if local_app_data
        else (root / "data" / ".duckdb_tmp")
    ).resolve()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    warehouse_path.parent.mkdir(parents=True, exist_ok=True)

    if not args.skip_discover:
        run_cmd([sys.executable, "-m", "aneel_etl.discover"], cwd=root)

    if not args.skip_extract:
        cmd = [sys.executable, "-m", "aneel_etl.extract"]
        if args.force_extract:
            cmd.append("--force")
        run_cmd(cmd, cwd=root)

    if not args.skip_dbt:
        dbt_exe = find_dbt_executable()
        dbt_dir = root / "dbt_project"
        dbt_env = os.environ.copy()
        dbt_env["BRONZE_DIR"] = bronze_dir.as_posix()
        dbt_env["DBT_DUCKDB_PATH"] = warehouse_path.as_posix()
        dbt_env["DUCKDB_TMP_DIR"] = tmp_dir.as_posix()
        run_cmd(
            [
                dbt_exe,
                "build",
                "--project-dir",
                str(dbt_dir),
                "--profiles-dir",
                str(dbt_dir),
            ],
            env=dbt_env,
            cwd=root,
        )

    if not args.skip_export:
        run_cmd([sys.executable, "-m", "aneel_etl.export_gold"], cwd=root)

    print("\nPipeline concluído com sucesso.")


if __name__ == "__main__":
    main()
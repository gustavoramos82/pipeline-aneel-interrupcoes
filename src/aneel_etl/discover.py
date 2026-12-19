from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import yaml


def get_project_root() -> Path:
    cwd = Path.cwd()
    if (cwd / "config" / "settings.yml").exists():
        return cwd
    return Path(__file__).resolve().parents[2]


def load_settings(root: Path) -> dict[str, Any]:
    settings_path = root / "config" / "settings.yml"
    return yaml.safe_load(settings_path.read_text(encoding="utf-8"))


def load_existing_manifest(manifest_path: Path) -> dict[str, dict[str, Any]]:
    if not manifest_path.exists():
        return {}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {r["id"]: r for r in data.get("resources", []) if "id" in r}


def main() -> None:
    root = get_project_root()
    settings = load_settings(root)

    base_url = settings["aneel"]["ckan_base_url"]
    dataset_id = settings["aneel"]["dataset_id"]
    manifest_path = root / settings["paths"]["manifest"]
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    existing_by_id = load_existing_manifest(manifest_path)

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        response = client.get(base_url, params={"id": dataset_id})
        response.raise_for_status()
        payload = response.json()

    if not payload.get("success"):
        raise RuntimeError(f"CKAN retornou erro para dataset_id={dataset_id}")

    result = payload["result"]
    resources_out: list[dict[str, Any]] = []

    for res in result.get("resources", []):
        res_id = res.get("id")
        prev = existing_by_id.get(res_id, {})
        fmt = (res.get("format") or "").upper()
        url = res.get("url") or ""

        resources_out.append(
            {
                "id": res_id,
                "name": res.get("name"),
                "format": fmt,
                "url": url,
                "last_modified": res.get("last_modified"),
                "created": res.get("created"),
                "size": res.get("size"),
                "mimetype": res.get("mimetype"),
                # Campos preservados para uso do extract.py
                "local_path": prev.get("local_path"),
                "sha256_local": prev.get("sha256_local"),
                "last_modified_downloaded": prev.get("last_modified_downloaded"),
            }
        )

    manifest = {
        "discovered_at": datetime.now(timezone.utc).isoformat(),
        "dataset_id": dataset_id,
        "dataset_title": result.get("title"),
        "metadata_modified": result.get("metadata_modified"),
        "total_resources": len(resources_out),
        "resources": resources_out,
    }

    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    counts = Counter(
        r["format"] or (Path(r["url"]).suffix.lstrip(".").upper() or "SEM_FORMATO")
        for r in resources_out
    )

    print(f"\nDataset: {manifest['dataset_title']}")
    print(f"Manifesto salvo em: {manifest_path}")
    print(f"Resumo por formato: {dict(counts)}\n")

    parquets = [
        r for r in resources_out
        if r["format"] == "PARQUET" or r["url"].lower().endswith(".parquet")
    ]
    parquets.sort(key=lambda r: ((r["name"] or ""), (r["last_modified"] or "")))

    print(f"=== PARQUETS ({len(parquets)}) ===")
    for idx, r in enumerate(parquets):
        print(
            f"[{idx:02d}] id={r['id']} | mod={r['last_modified']} "
            f"| size={r['size']} | name={r['name']}"
        )

    pdfs = [
        r for r in resources_out
        if r["format"] == "PDF" or r["url"].lower().endswith(".pdf")
    ]
    print(f"\n=== PDFs / DICIONARIOS ({len(pdfs)}) ===")
    for r in pdfs:
        print(
            f"id={r['id']} | mod={r['last_modified']} "
            f"| name={r['name']} | url={r['url']}"
        )


if __name__ == "__main__":
    main()
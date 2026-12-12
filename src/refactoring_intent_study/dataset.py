from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

import requests
import yaml
from tqdm import tqdm

from .io_utils import md5_file, safe_extract_zip, sha256_file, write_json

ZENODO_API = "https://zenodo.org/api/records/{record_id}"


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}")
    return data


def download_dataset(project_root: Path, config_path: Path, force: bool = False) -> Path:
    cfg = load_yaml(config_path)
    raw_dir = project_root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / cfg["file_name"]
    expected_md5 = str(cfg.get("expected_md5", "")).lower()
    url = cfg["file_url"]

    if destination.exists() and not force:
        current_md5 = md5_file(destination)
        if expected_md5 and current_md5 != expected_md5:
            raise ValueError(
                f"Arquivo já existe, mas MD5 não confere. Esperado {expected_md5}, obtido {current_md5}. "
                "Use --force para baixar novamente."
            )
        manifest = {
            "dataset": cfg["name"], "version": cfg["version"],
            "zenodo_record": cfg["zenodo_record"], "doi": cfg["doi"],
            "file_name": destination.name, "size_bytes": destination.stat().st_size,
            "md5": current_md5, "sha256": sha256_file(destination),
            "downloaded_at_utc": None, "source_url": url,
            "verification": "passed_existing_file",
        }
        write_json(project_root / "data" / "manifests" / "dataset_download.json", manifest)
        print(f"Dataset já baixado e verificado: {destination}")
        return destination

    partial = destination.with_suffix(destination.suffix + ".part")
    if partial.exists():
        partial.unlink()

    with requests.get(url, stream=True, timeout=(30, 180), headers={"User-Agent": "refactoring-intent-study/0.1"}) as response:
        response.raise_for_status()
        total = int(response.headers.get("content-length") or cfg.get("expected_size_bytes") or 0)
        md5 = hashlib.md5()
        sha = hashlib.sha256()
        with partial.open("wb") as f, tqdm(total=total, unit="B", unit_scale=True, desc="DevGPT.zip") as bar:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                f.write(chunk)
                md5.update(chunk)
                sha.update(chunk)
                bar.update(len(chunk))
    actual_md5 = md5.hexdigest()
    actual_sha = sha.hexdigest()
    if expected_md5 and actual_md5.lower() != expected_md5:
        partial.unlink(missing_ok=True)
        raise ValueError(
            "MD5 do download não confere. "
            f"Esperado={expected_md5}; obtido={actual_md5}. O arquivo parcial foi descartado."
        )
    if cfg.get("expected_size_bytes") and partial.stat().st_size != int(cfg["expected_size_bytes"]):
        partial.unlink(missing_ok=True)
        raise ValueError(
            f"Tamanho divergente: esperado {cfg['expected_size_bytes']}, "
            f"obtido {partial.stat().st_size}. Arquivo parcial descartado."
        )
    partial.replace(destination)
    manifest = {
        "dataset": cfg["name"],
        "version": cfg["version"],
        "zenodo_record": cfg["zenodo_record"],
        "doi": cfg["doi"],
        "file_name": destination.name,
        "size_bytes": destination.stat().st_size,
        "md5": actual_md5,
        "sha256": actual_sha,
        "downloaded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source_url": url,
        "verification": "passed",
    }
    write_json(project_root / "data" / "manifests" / "dataset_download.json", manifest)
    print(f"Download concluído e verificado: {destination}")
    print(f"MD5: {actual_md5}\nSHA-256: {actual_sha}")
    return destination


def extract_dataset(project_root: Path, archive: Path, force: bool = False) -> Path:
    target = project_root / "data" / "raw" / "extracted"
    if target.exists() and any(target.iterdir()) and not force:
        print(f"Pasta já contém arquivos: {target}. Use --force para extrair novamente.")
        return target
    if force and target.exists():
        import shutil
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    files = safe_extract_zip(archive, target)
    json_files = [p for p in files if p.suffix.lower() == ".json"]
    if not json_files:
        raise ValueError("O ZIP foi extraído, mas nenhum arquivo JSON foi encontrado.")
    manifest = {
        "archive": str(archive),
        "extracted_directory": str(target),
        "files_extracted": len(files),
        "json_files": len(json_files),
        "json_paths": [str(p.relative_to(target)) for p in json_files],
    }
    write_json(project_root / "data" / "manifests" / "dataset_extract.json", manifest)
    print(f"Extração concluída: {len(json_files)} JSONs em {target}")
    return target


def inspect_dataset(extracted_dir: Path, project_root: Path) -> dict[str, Any]:
    from .io_utils import iter_json_records
    json_files = sorted(extracted_dir.rglob("*.json"))
    inventory = []
    for path in json_files:
        count = 0
        for _ in iter_json_records(path):
            count += 1
        inventory.append({
            "path": str(path.relative_to(extracted_dir)),
            "size_bytes": path.stat().st_size,
            "records": count,
        })
    summary = {
        "extracted_directory": str(extracted_dir),
        "json_files": len(json_files),
        "total_records": sum(item["records"] for item in inventory),
        "files": inventory,
    }
    write_json(project_root / "data" / "manifests" / "dataset_inventory.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary

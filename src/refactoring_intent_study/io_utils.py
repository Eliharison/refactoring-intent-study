from __future__ import annotations

import csv
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Iterable, Iterator

try:
    import ijson
except ImportError:  # fallback para instalações sem o extra de streaming
    ijson = None


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def md5_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_extract_zip(zip_path: Path, destination: Path) -> list[Path]:
    """Extract ZIP safely; reject entries that escape destination."""
    destination = destination.resolve()
    extracted: list[Path] = []
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            target = (destination / info.filename).resolve()
            if target != destination and destination not in target.parents:
                raise ValueError(f"Unsafe ZIP path rejected: {info.filename}")
            # Reject Unix symlinks rather than materializing them.
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise ValueError(f"Symlink in ZIP rejected: {info.filename}")
        zf.extractall(destination)
        extracted = [destination / i.filename for i in zf.infolist() if not i.is_dir()]
    return extracted


def iter_json_records(path: Path) -> Iterator[dict[str, Any]]:
    """Stream a top-level JSON array; handle object-wrapped/single records too."""
    with path.open("rb") as f:
        first = b""
        while not first:
            c = f.read(1)
            if not c:
                return
            if not c.isspace():
                first = c
        f.seek(0)
        if first == b"[" and ijson is not None:
            for item in ijson.items(f, "item"):
                if isinstance(item, dict):
                    yield item
            return
        if first == b"{" and ijson is not None:
            for prefix, event, _ in ijson.parse(f):
                if prefix == "Sources" and event == "start_array":
                    f.seek(0)
                    for item in ijson.items(f, "Sources.item"):
                        if isinstance(item, dict):
                            yield item
                    return
            f.seek(0)
        # Fallback uses stdlib JSON; for large snapshots install ijson to stream arrays.
        data = json.load(f)
    if isinstance(data, dict):
        for key in ("Sources", "data", "items", "records", "results"):
            value = data.get(key)
            if isinstance(value, list):
                for item in value:
                    if isinstance(item, dict):
                        yield item
                return
        yield data
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                yield item


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            count += 1
    return count


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if line.strip():
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"Invalid JSONL {path}:{line_no}: {exc}") from exc
                if isinstance(obj, dict):
                    yield obj


def write_csv(path: Path, rows: Iterable[dict[str, Any]], fieldnames: list[str] | None = None) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    iterator = iter(rows)
    first = next(iterator, None)
    if fieldnames is None:
        fieldnames = list(first.keys()) if first else []
    count = 0
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        if first is not None:
            writer.writerow(_csv_safe(first))
            count += 1
        for row in iterator:
            writer.writerow(_csv_safe(row))
            count += 1
    return count


def _csv_safe(row: dict[str, Any]) -> dict[str, Any]:
    safe = {}
    for key, value in row.items():
        if isinstance(value, (list, dict)):
            value = json.dumps(value, ensure_ascii=False)
        # Mitigate spreadsheet formula injection in human-review CSV exports.
        # Original unescaped text remains preserved in conversations.jsonl.
        if isinstance(value, str) and value[:1] in {"=", "+", "-", "@", "\t", "\r"}:
            value = "'" + value
        safe[key] = value
    return safe


def read_csv(path: Path) -> list[dict[str, str]]:
    csv.field_size_limit(2**31 - 1)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def normalise_share_url(url: str | None) -> str | None:
    if not url:
        return None
    url = url.strip()
    match = re.search(r"/share/([A-Za-z0-9-]{12,})", url)
    if match:
        return f"share:{match.group(1)}"
    return url.rstrip("/")


def text_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(text_value(x) for x in value)
    if isinstance(value, dict):
        # Newer conversation formats may store parts/content as nested objects.
        for key in ("text", "content", "parts", "value"):
            if key in value:
                return text_value(value[key])
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def first_nonempty(obj: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = obj.get(key)
        if value not in (None, "", [], {}):
            return text_value(value)
    return ""

def frozen_blob(path: Path) -> str:
    """Recreate the Git object ID of an LF-normalized annotation without a checkout."""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data, usedforsecurity=False).hexdigest()

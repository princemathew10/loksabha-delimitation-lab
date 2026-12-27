"""Provenance tracking manifest for all downloaded raw files."""
from __future__ import annotations

import csv
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import requests

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MANIFEST_PATH = REPO_ROOT / "data" / "raw" / "manifest.csv"
FIELDNAMES = [
    "file_path",
    "source_name",
    "source_url",
    "download_date_utc",
    "http_status",
    "sha256",
    "bytes",
    "license",
    "notes",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def record_manifest_entry(
    file_path: Path,
    source_name: str,
    source_url: str,
    http_status: Optional[int],
    license_id: str,
    notes: str = "",
    manifest_path: Path = MANIFEST_PATH,
) -> dict:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        rel = str(file_path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        rel = str(file_path)

    rows = []
    if manifest_path.exists():
        with open(manifest_path, "r", encoding="utf-8", newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if r.get("file_path") != rel]

    entry = {
        "file_path": rel,
        "source_name": source_name,
        "source_url": source_url,
        "download_date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "http_status": "" if http_status is None else str(http_status),
        "sha256": sha256_file(file_path) if file_path.exists() else "",
        "bytes": str(file_path.stat().st_size) if file_path.exists() else "0",
        "license": license_id,
        "notes": notes,
    }
    rows.append(entry)
    rows.sort(key=lambda r: r["file_path"])
    with open(manifest_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return entry


def download_with_provenance(
    url: str,
    dest: Path,
    source_name: str,
    license_id: str,
    notes: str = "",
    timeout: int = 60,
    verify: bool = True,
    overwrite: bool = False,
) -> dict:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0 and not overwrite:
        return record_manifest_entry(dest, source_name, url, 200, license_id, f"cached; {notes}".strip("; "))

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
        )
    }
    r = requests.get(url, headers=headers, timeout=timeout, stream=True, verify=verify)
    r.raise_for_status()
    tmp = dest.with_suffix(dest.suffix + ".part")
    with open(tmp, "wb") as fh:
        for chunk in r.iter_content(chunk_size=1 << 18):
            if chunk:
                fh.write(chunk)
    tmp.replace(dest)
    return record_manifest_entry(dest, source_name, url, r.status_code, license_id, notes)

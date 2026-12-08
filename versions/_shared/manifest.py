"""Reproducibility manifest writer and environment metadata capture."""
from __future__ import annotations

import datetime as dt
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

from .datasets import PROD_ROOT, sha256_file

TRACKED_PACKAGES = ("numpy", "scipy", "torch", "transformers", "sentence-transformers", "pymupdf", "tiktoken", "rank-bm25", "httpx")


def git_commit(repo_dir: Path = PROD_ROOT) -> str:
    try:
        # "-dirty" when tracked files differ from HEAD: a run on uncommitted code must not claim the commit's name
        out = subprocess.check_output(["git", "-C", str(repo_dir), "describe", "--always", "--dirty", "--abbrev=7"], stderr=subprocess.DEVNULL)
        return out.decode("utf-8").strip()
    except Exception:
        return "unknown"


def package_versions() -> Dict[str, str]:
    vers: Dict[str, str] = {}
    for pkg in TRACKED_PACKAGES:
        try:
            vers[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            vers[pkg] = "not-installed"
    return vers


def write_manifest(
    out_path: Path,
    *,
    version_id: str,
    track: str,
    mode: str,
    config: Dict[str, Any],
    inputs: Dict[str, Any],
    outputs: Dict[str, Any],
    extra: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    resolved_inputs: Dict[str, Any] = {}
    for k, v in inputs.items():
        if isinstance(v, Path):
            resolved_inputs[k] = {
                "path": str(v),
                "sha256": sha256_file(v) if v.is_file() else None,
            }
        else:
            resolved_inputs[k] = v

    tz = dt.timezone(dt.timedelta(hours=7))
    payload: Dict[str, Any] = {
        "version_id": version_id,
        "track": track,
        "mode": mode,
        "timestamp": dt.datetime.now(tz).isoformat(timespec="seconds"),
        "backend_git_commit": git_commit(PROD_ROOT),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": package_versions(),
        "config": config,
        "inputs": resolved_inputs,
        "outputs": outputs,
    }
    if extra:
        payload["extra"] = extra
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return payload

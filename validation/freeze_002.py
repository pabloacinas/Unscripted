"""Create and verify SHA-256 freeze manifests for Unscripted v2 experiments."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
PILOTO_001_FREEZE_SHA256 = "eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        newline="\n",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        tmp_path = Path(handle.name)
        try:
            json.dump(payload, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            handle.close()
            tmp_path.unlink(missing_ok=True)
            raise
    os.replace(tmp_path, path)


def _is_temp_file(path: Path) -> bool:
    name = path.name
    return name.startswith(".") or name.endswith(".tmp") or name.endswith(".part")


def collect_experiment_files(exp_dir: Path) -> dict[str, str]:
    """Hash all key immutable artifacts inside runs/exp-<id>/."""
    files: dict[str, str] = {}

    for top_name in ("manifest.json", "config.json", "metrics.jsonl", "events_highlights.jsonl", "report.md"):
        candidate = exp_dir / top_name
        if candidate.is_file():
            files[top_name] = sha256_file(candidate)

    latest_path = exp_dir / "checkpoints" / "latest.json"
    if latest_path.is_file():
        files["checkpoints/latest.json"] = sha256_file(latest_path)
        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        ckpt_rel = latest.get("checkpoint_dir")
        if isinstance(ckpt_rel, str) and ckpt_rel:
            ckpt_dir = Path(ckpt_rel)
            if not ckpt_dir.is_absolute():
                ckpt_dir = exp_dir / ckpt_dir
            if not ckpt_dir.is_dir():
                alt = exp_dir / "checkpoints" / ckpt_rel
                if alt.is_dir():
                    ckpt_dir = alt
            if ckpt_dir.is_dir():
                for path in sorted(ckpt_dir.rglob("*")):
                    if path.is_file() and not _is_temp_file(path):
                        rel = path.relative_to(exp_dir).as_posix()
                        files[rel] = sha256_file(path)

    champions_dir = exp_dir / "champions"
    if champions_dir.is_dir():
        for path in sorted(champions_dir.rglob("*")):
            if path.is_file() and not _is_temp_file(path):
                rel = path.relative_to(exp_dir).as_posix()
                files[rel] = sha256_file(path)

    return dict(sorted(files.items()))


def collect_source_hashes(root: Path = ROOT) -> dict[str, str]:
    """Hash v2 simulation and learning source modules."""
    sources: dict[str, str] = {}
    world_v2 = root / "world" / "v2.py"
    if world_v2.is_file():
        sources["world/v2.py"] = sha256_file(world_v2)

    learning_dir = root / "learning"
    if learning_dir.is_dir():
        for path in sorted(learning_dir.glob("v2_*.py")):
            if path.is_file() and not path.name.startswith("test_"):
                sources[path.relative_to(root).as_posix()] = sha256_file(path)
    return dict(sorted(sources.items()))


def freeze_experiment(exp_dir: Path, *, root: Path = ROOT, out_path: Path | None = None) -> dict:
    """Generate freeze.json with SHA-256 hashes for an experiment directory."""
    exp_dir = Path(exp_dir).resolve()
    root = Path(root).resolve()
    if not exp_dir.is_dir():
        raise FileNotFoundError(f"Experiment directory not found: {exp_dir}")
    if (exp_dir / "freeze.json").exists() and out_path is None:
        raise FileExistsError(f"Refusing to overwrite existing freeze manifest: {exp_dir / 'freeze.json'}")
    # Never allow freezing inside piloto-001
    if exp_dir.name == "piloto-001":
        raise ValueError("Refusing to write freeze manifest into immutable runs/piloto-001/")

    files = collect_experiment_files(exp_dir)
    if "config.json" not in files or "metrics.jsonl" not in files:
        raise ValueError("Experiment directory must contain at least config.json and metrics.jsonl to freeze")

    sources = collect_source_hashes(root)
    commit_path = root / "validation" / "holdout_002.commitment.json"
    pilot_freeze_path = root / "runs" / "piloto-001" / "freeze.json"

    freeze_doc = {
        "schema_version": 2,
        "experiment_id": exp_dir.name,
        "frozen_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "file_count": len(files),
        "files": files,
        "source_sha256": sources,
        "holdout_002_commitment_sha256": sha256_file(commit_path) if commit_path.is_file() else None,
        "piloto_001_freeze_sha256": sha256_file(pilot_freeze_path) if pilot_freeze_path.is_file() else None,
    }

    target = Path(out_path) if out_path is not None else exp_dir / "freeze.json"
    _write_json_atomic(target, freeze_doc)
    return freeze_doc


def verify_freeze(exp_dir: Path, *, freeze_path: Path | None = None) -> dict:
    """Verify every SHA-256 hash recorded in an experiment's freeze.json."""
    exp_dir = Path(exp_dir).resolve()
    target = Path(freeze_path) if freeze_path is not None else exp_dir / "freeze.json"
    if not target.is_file():
        raise FileNotFoundError(f"Missing freeze manifest: {target}")
    doc = json.loads(target.read_text(encoding="utf-8"))
    if doc.get("schema_version") != 2 or not isinstance(doc.get("files"), dict):
        raise ValueError(f"Invalid v2 freeze manifest schema: {target}")

    mismatches: list[dict[str, str]] = []
    for rel, expected in doc["files"].items():
        path = exp_dir / rel
        if not path.is_file():
            mismatches.append({"file": rel, "error": "missing"})
            continue
        actual = sha256_file(path)
        if actual != expected:
            mismatches.append({"file": rel, "error": "sha256_mismatch", "expected": expected, "actual": actual})

    return {
        "ok": len(mismatches) == 0,
        "experiment_id": doc.get("experiment_id"),
        "checked_files": len(doc["files"]),
        "mismatches": mismatches,
        "freeze_sha256": sha256_file(target),
        "source_sha256": doc.get("source_sha256", {}),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Freeze or verify a v2 Unscripted experiment directory.")
    parser.add_argument("--exp", type=Path, required=True, help="Path to runs/exp-<id>/")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root directory")
    parser.add_argument("--out", type=Path, default=None, help="Optional output path for freeze.json")
    parser.add_argument("--verify", action="store_true", help="Verify an existing freeze.json instead of creating one")
    args = parser.parse_args(argv)

    if args.verify:
        result = verify_freeze(args.exp, freeze_path=args.out)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result["ok"] else 1

    doc = freeze_experiment(args.exp, root=args.root, out_path=args.out)
    print(f"Frozen {doc['experiment_id']}: {doc['file_count']} files, {len(doc['source_sha256'])} source files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

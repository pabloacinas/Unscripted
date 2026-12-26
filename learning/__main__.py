"""Run the four pre-registered pilot arms from a public pilot manifest."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys


def _read_manifest(path: Path) -> tuple[dict, str]:
    payload = path.read_bytes()
    manifest = json.loads(payload.decode("utf-8-sig"))
    lengths = {"train": 8, "validation": 4, "replicas": 2}
    if not isinstance(manifest, dict) or set(manifest) != set(lengths):
        raise ValueError("pilot manifest must contain exactly train, validation and replicas")
    for field, length in lengths.items():
        values = manifest[field]
        limit = 2**64 if field == "replicas" else 2**32
        if (not isinstance(values, list) or len(values) != length
                or any(type(value) is not int or not 0 <= value < limit for value in values)
                or len(set(values)) != length):
            raise ValueError(f"{field} must have {length} distinct unsigned integer seeds")
    if set(manifest["train"]) & set(manifest["validation"]):
        raise ValueError("training and validation seeds must be disjoint")
    return manifest, sha256(payload).hexdigest()


def _run_pilot(manifest: dict, manifest_sha256: str, output_dir: Path) -> int:
    from .artifacts import write_json
    from .evaluation import ScenarioCase
    from .training import TrainConfig, train

    output_dir.mkdir(parents=True)
    write_json(output_dir / "input.json", manifest)
    report = {
        "schema_version": 1,
        "public_manifest_sha256": manifest_sha256,
        "status": "running",
        "runs": [],
    }
    report_path = output_dir / "pilot-summary.json"
    write_json(report_path, report)
    try:
        for index, evolution_seed in enumerate(manifest["replicas"], start=1):
            for arm, cooperation in (("enabled", True), ("disabled", False)):
                run_dir = Path(f"replica-{index:02d}") / arm / "learning"
                entry = {
                    "replica": index, "arm": arm, "evolution_seed": evolution_seed,
                    "directory": run_dir.as_posix(), "status": "running",
                }
                report["runs"].append(entry)
                write_json(report_path, report)
                config = TrainConfig(evolution_seed)
                training = {
                    g: [ScenarioCase("base", seed, cooperation)
                        for seed in manifest["train"][2*g:2*g+2]]
                    for g in range(config.max_generations)
                }
                validation = [ScenarioCase("base", seed, cooperation) for seed in manifest["validation"]]
                summary = train(config, training, validation, output_dir=output_dir / run_dir)
                entry.update(asdict(summary))
                write_json(report_path, report)
                if summary.status == "interrupted":
                    raise KeyboardInterrupt
    except KeyboardInterrupt:
        report["status"] = "interrupted"
        write_json(report_path, report)
        return 130
    except Exception as error:
        entry.update(status="failed", error=str(error))
        report["status"] = "failed"
        write_json(report_path, report)
        raise
    report["status"] = ("completed" if all(run["status"] == "completed" for run in report["runs"])
                        else "stopped")
    write_json(report_path, report)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("validation/pilot.json"))
    parser.add_argument("--output-dir", type=Path, required=True, help="new directory for the four arms")
    args = parser.parse_args(argv)
    try:
        manifest, digest = _read_manifest(args.manifest)
        if args.output_dir.exists():
            raise ValueError(f"output directory already exists: {args.output_dir}")
        # The package API is lazy, so NumPy and the world have not been imported here.
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS"):
            os.environ[key] = "1"
        return _run_pilot(manifest, digest, args.output_dir)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    sys.exit(main())

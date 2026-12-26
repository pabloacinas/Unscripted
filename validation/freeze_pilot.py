"""One-time freezing of public inputs and a separately held test bank."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode()


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def freeze(private_dir, draw=secrets.randbits, validation_dir=None):
    validation_dir = (validation_dir or Path(__file__).resolve().parent).resolve()
    private_dir = private_dir.resolve()
    shared_root = validation_dir.parents[1]
    if private_dir == shared_root or private_dir.is_relative_to(shared_root):
        raise ValueError("the reserve must be outside the shared directory")

    public_path = validation_dir / "pilot.json"
    commitment_path = validation_dir / "pilot.commitment.json"
    private_path = private_dir / "pilot.holdout.json"
    for path in (public_path, commitment_path, private_path):
        if path.exists():
            raise FileExistsError(path.name)

    used = set(range(100))

    def take(count):
        result = []
        while len(result) < count:
            seed = draw(32)
            if seed not in used:
                used.add(seed)
                result.append(seed)
        return result

    public = {
        "train": take(8),
        "validation": take(4),
        "replicas": take(2),
    }
    reserve = {
        "version": 1,
        "known": {"base": take(4)},
        "generalization": {"sparse": take(2), "rush": take(2)},
    }
    public_bytes = json_bytes(public)
    private_bytes = json_bytes(reserve)
    commitment = {
        "version": 1,
        "counts": {"known": {"base": 4}, "generalization": {"sparse": 2, "rush": 2}},
        "draw": "secrets.randbits(32), without replacement; excludes 0..99",
        "sha256": {
            "pilot.json": hashlib.sha256(public_bytes).hexdigest(),
            "holdout": hashlib.sha256(private_bytes).hexdigest(),
            "PILOTO.md": hashlib.sha256((validation_dir / "PILOTO.md").read_bytes()).hexdigest(),
            "pilot_analysis.py": hashlib.sha256((validation_dir / "pilot_analysis.py").read_bytes()).hexdigest(),
        },
    }

    private_dir.mkdir(parents=True, exist_ok=True)
    write_new(private_path, private_bytes)
    write_new(commitment_path, json_bytes(commitment))
    write_new(public_path, public_bytes)
    return commitment


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", required=True, type=Path)
    arguments = parser.parse_args()
    print(json.dumps(freeze(arguments.private_dir), indent=2, sort_keys=True))

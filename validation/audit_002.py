"""Independent integrity, anti-cheat and traceability auditor for Unscripted v2."""

from __future__ import annotations

import argparse
import ast
import hashlib
import inspect
import json
from pathlib import Path
from typing import Any

import numpy as np

from validation.freeze_002 import PILOTO_001_FREEZE_SHA256, sha256_file, verify_freeze
from world.v2 import (
    ACTION_NAMES,
    AGENT_NAMES,
    HEIGHT,
    OBS_NAMES_V2,
    WIDTH,
    WORLD_REVISION_V2,
    WorldV2,
)

ROOT = Path(__file__).resolve().parents[1]
PILOT_HOLDOUT_SHA256 = "6ec0457f856ba570a351549946e1f8ff8a225dbfe03d379cae894183b9c250bc"
EXPECTED_HOLDOUT_COUNTS = {
    "known_base_normal": 16,
    "gen_sparse_normal": 8,
    "gen_rush_normal": 8,
    "gen_base_hard": 8,
}
REQUIRED_METRIC_KEYS = {
    "gen",
    "train",
    "eval",
    "randomBaseline",
    "diversity",
    "actionFreq",
    "deathCauses",
    "sharedFood",
    "interactionMatrix4x4",
    "cpuSeconds",
    "wallSeconds",
    "stepsCumulative",
    "stepsPerSecond",
    "championModelPath",
    "championSha256",
}


def _collect_piloto_001_seeds(root: Path) -> set[int]:
    forbidden = set(range(100))
    pilot_json = root / "validation" / "pilot.json"
    if pilot_json.is_file():
        pub = json.loads(pilot_json.read_text(encoding="utf-8"))
        for key in ("replicas", "train", "validation"):
            forbidden.update(int(x) for x in pub.get(key, []))

    opened_json = root / "runs" / "piloto-001" / "validation" / "casos-abiertos.json"
    if opened_json.is_file():
        op = json.loads(opened_json.read_text(encoding="utf-8"))
        forbidden.update(int(x) for x in op.get("known", {}).get("base", []))
        for fam in ("sparse", "rush"):
            forbidden.update(int(x) for x in op.get("generalization", {}).get(fam, []))

    pilot_dir = root / "runs" / "piloto-001"
    if pilot_dir.is_dir():
        for cfg_path in pilot_dir.rglob("config.json"):
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if "evolution_seed" in cfg.get("train_config", {}):
                forbidden.add(int(cfg["train_config"]["evolution_seed"]))
            for gen_cases in cfg.get("training", {}).values():
                for c in gen_cases:
                    forbidden.add(int(c["seed"]))
            for c in cfg.get("validation", []):
                forbidden.add(int(c["seed"]))
    return forbidden


def _extract_seeds_recursive(obj: Any) -> set[int]:
    found: set[int] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            kl = k.lower()
            if ("seed" in kl) and isinstance(v, int) and not isinstance(v, bool):
                found.add(v)
            elif ("seed" in kl) and isinstance(v, list):
                for item in v:
                    if isinstance(item, int) and not isinstance(item, bool):
                        found.add(item)
                    else:
                        found.update(_extract_seeds_recursive(item))
            else:
                found.update(_extract_seeds_recursive(v))
    elif isinstance(obj, list):
        for item in obj:
            found.update(_extract_seeds_recursive(item))
    return found


def check_piloto_001_intact(root: Path = ROOT) -> dict:
    """Verify piloto-001 freeze manifest, all 79 artifacts, and v1 commitment files."""
    run = root / "runs" / "piloto-001"
    freeze_path = run / "freeze.json"
    errors: list[str] = []

    if not freeze_path.is_file():
        return {"ok": False, "errors": ["missing runs/piloto-001/freeze.json"], "checked_files": 0}

    freeze_sha = sha256_file(freeze_path)
    if freeze_sha != PILOTO_001_FREEZE_SHA256:
        errors.append(f"freeze.json sha256 mismatch: {freeze_sha} != {PILOTO_001_FREEZE_SHA256}")

    files = json.loads(freeze_path.read_text(encoding="utf-8"))
    if len(files) != 79:
        errors.append(f"expected 79 frozen entries, got {len(files)}")

    actual = {
        p.relative_to(run).as_posix()
        for p in run.rglob("*")
        if p.is_file() and p.relative_to(run).parts[0] != "validation" and p != freeze_path
    }
    if set(files) != actual:
        missing = sorted(set(files) - actual)
        extra = sorted(actual - set(files))
        if missing:
            errors.append(f"missing frozen files: {missing[:5]}")
        if extra:
            errors.append(f"unexpected extra files: {extra[:5]}")

    for rel, expected in files.items():
        path = run / rel
        if not path.is_file() or sha256_file(path) != expected:
            errors.append(f"digest mismatch: {rel}")

    commit_path = root / "validation" / "pilot.commitment.json"
    if not commit_path.is_file():
        errors.append("missing validation/pilot.commitment.json")
    else:
        commit = json.loads(commit_path.read_text(encoding="utf-8"))["sha256"]
        if commit.get("holdout") != PILOT_HOLDOUT_SHA256:
            errors.append("pilot.commitment.json holdout hash mismatch")
        for name in ("pilot.json", "PILOTO.md", "pilot_analysis.py"):
            p = commit_path.parent / name
            if not p.is_file() or sha256_file(p) != commit.get(name):
                errors.append(f"v1 commitment file mismatch: {name}")

    return {
        "ok": len(errors) == 0,
        "freeze_sha256": freeze_sha,
        "checked_files": len(files),
        "errors": errors,
    }


def check_holdout_commitment(root: Path = ROOT) -> dict:
    """Verify holdout_002 commitment hash, counts and disjointness without revealing seeds."""
    cases_path = root / "validation" / "holdout_002_cases.json"
    commit_path = root / "validation" / "holdout_002.commitment.json"
    errors: list[str] = []

    if not cases_path.is_file():
        return {"ok": False, "errors": ["missing validation/holdout_002_cases.json"]}
    if not commit_path.is_file():
        return {"ok": False, "errors": ["missing validation/holdout_002.commitment.json"]}

    commit = json.loads(commit_path.read_text(encoding="utf-8"))
    actual_sha = sha256_file(cases_path)
    if commit.get("holdout_sha256") != actual_sha:
        errors.append("holdout_002_cases.json SHA-256 differs from commitment")

    # Ensure no raw seed list leaked into the public commitment
    if "seeds" in commit or "cases" in commit:
        errors.append("commitment file must not contain raw seeds or cases")

    data = json.loads(cases_path.read_text(encoding="utf-8"))
    cases = data.get("cases", [])
    if len(cases) != 40:
        errors.append(f"expected 40 holdout cases, got {len(cases)}")

    counts: dict[str, int] = {}
    seeds: set[int] = set()
    for c in cases:
        g = c.get("group")
        counts[g] = counts.get(g, 0) + 1
        s = c.get("seed")
        if type(s) is not int or not (0 <= s < 2**32):
            errors.append(f"invalid uint32 seed in case {c.get('case_id')}")
            continue
        if s in seeds:
            errors.append(f"duplicate seed in case {c.get('case_id')}")
        seeds.add(s)
        if c.get("waves_target") != 10:
            errors.append(f"unexpected waves_target in case {c.get('case_id')}")

    if counts != EXPECTED_HOLDOUT_COUNTS:
        errors.append(f"unexpected group counts: {counts} != {EXPECTED_HOLDOUT_COUNTS}")

    forbidden = _collect_piloto_001_seeds(root)
    overlap = len(seeds & forbidden)
    if overlap != 0:
        errors.append(f"holdout_002 overlaps with forbidden/piloto-001 seeds: {overlap} conflicts")

    return {
        "ok": len(errors) == 0,
        "holdout_sha256": actual_sha,
        "commitment_sha256": sha256_file(commit_path),
        "total_cases": len(cases),
        "counts": counts,
        "excluded_seeds_checked": len(forbidden),
        "overlap_count": overlap,
        "errors": errors,
    }


def audit_world_v2_integrity(root: Path = ROOT) -> dict:
    """Static and dynamic anti-cheat checks on world/v2.py."""
    errors: list[str] = []
    checks: dict[str, bool] = {}

    world_path = root / "world" / "v2.py"
    source = world_path.read_text(encoding="utf-8")

    # 1. Static check: forbidden imports and metadata references
    tree = ast.parse(source, filename=str(world_path))
    forbidden_imports = {"learning", "server", "visual", "urllib", "requests", "http", "socket", "openai", "anthropic"}
    imported_roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])
    bad_imports = sorted(imported_roots & forbidden_imports)
    checks["static_no_forbidden_imports"] = not bad_imports
    if bad_imports:
        errors.append(f"world/v2.py imports forbidden modules: {bad_imports}")

    sig_init = list(inspect.signature(WorldV2.__init__).parameters.keys())
    sig_step = list(inspect.signature(WorldV2.step).parameters.keys())
    forbidden_params = {"generation", "gen", "experiment_id", "candidate_id", "fitness"}
    bad_params = sorted((set(sig_init) | set(sig_step)) & forbidden_params)
    checks["no_generation_params"] = not bad_params
    if bad_params:
        errors.append(f"WorldV2 accepts forbidden metadata params: {bad_params}")

    # Check AST identifiers do not leak generation/holdout identifiers
    bad_names_found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id.lower() in {"holdout", "experiment_id", "candidate_id"}:
            bad_names_found.append(node.id)
    checks["static_no_leak_names"] = not bad_names_found
    if bad_names_found:
        errors.append(f"world/v2.py references suspicious names: {sorted(set(bad_names_found))}")

    # 2. Protagonist symmetry at tick 0
    w0 = WorldV2(42, cooperation=True, scenario_id="base", difficulty="normal", waves_target=10)
    names = tuple(a["name"] for a in w0.agents)
    stats_init = [(a["hp"], a["energy"], a["hunger"], a["food"], a["alive"]) for a in w0.agents]
    sym_ok = (names == AGENT_NAMES == ("Alpha", "Beta", "Gamma", "Delta")) and (len(set(stats_init)) == 1) and (stats_init[0] == (100, 100, 0, 1, True))
    checks["alpha_delta_symmetry"] = sym_ok
    if not sym_ok:
        errors.append(f"Asymmetric initial protagonists: names={names}, stats={stats_init}")

    # 3. RNG isolation between base and rush
    wb = WorldV2(77, cooperation=True, scenario_id="base", difficulty="normal")
    wr = WorldV2(77, cooperation=True, scenario_id="rush", difficulty="normal")
    rng_iso = (
        [(a["x"], a["y"]) for a in wb.agents] == [(a["x"], a["y"]) for a in wr.agents]
        and wb.resources == wr.resources
    )
    checks["rng_isolation_base_rush"] = rng_iso
    if not rng_iso:
        errors.append("RNG layout differs between base and rush for the same seed")

    # 4. Determinism and fast_step parity (record_events=False vs True)
    seq = [[i % 10, (i + 3) % 10, (i + 5) % 10, (i + 7) % 10] for i in range(60)]
    w_ev = WorldV2(13, cooperation=True, scenario_id="base", difficulty="normal")
    w_fast = WorldV2(13, cooperation=True, scenario_id="base", difficulty="normal")
    obs_match = True
    obs_bounds_ok = True
    for acts in seq:
        o1 = w_ev.observe()
        o2 = w_fast.observe()
        if o1.shape != (4, 53) or o1.dtype != np.float32 or not np.isfinite(o1).all() or np.any(np.abs(o1) > 1.00001):
            obs_bounds_ok = False
        if not np.array_equal(o1, o2):
            obs_match = False
        w_ev.step(acts, record_events=True)
        w_fast.step(acts, record_events=False)
        if w_ev.done:
            break
    det_ok = obs_match and (w_ev.metrics() == w_fast.metrics())
    checks["determinism_and_fast_parity"] = det_ok
    checks["obs_v2_bounds_and_shape"] = obs_bounds_ok and len(OBS_NAMES_V2) == 53
    if not det_ok:
        errors.append("Divergence between record_events=True and record_events=False")
    if not obs_bounds_ok:
        errors.append("OBS_NAMES_V2 observations out of [-1, 1] or non-finite")

    # 5. Cooperation ablation isolation (give_food disabled affects only transfer effect)
    wc_on = WorldV2(25, cooperation=True, scenario_id="base", difficulty="normal")
    wc_off = WorldV2(25, cooperation=False, scenario_id="base", difficulty="normal")
    wc_off.step([9, 9, 9, 9], record_events=True)
    m_off = wc_off.metrics()
    coop_ok = (
        m_off["transfer_units"] == 0
        and m_off["transfer_attempts"] == 4
        and all(a["decision"]["reason"] == "disabled" and a["decision"]["resolution"] == "no_effect" for a in wc_off.agents)
        and [(a["x"], a["y"]) for a in wc_on.agents] == [(a["x"], a["y"]) for a in wc_off.agents]
    )
    checks["cooperation_ablation_isolated"] = coop_ok
    if not coop_ok:
        errors.append("cooperation=False did not cleanly disable only give_food effect")

    # 6. Exact wave boundary & victory rule
    wv = WorldV2(9, cooperation=True, scenario_id="base", difficulty="normal", waves_target=10)
    # Place agents far from death? Just verify boundary math via controlled hp=100, food=4, enemies cleared
    for t in range(300):
        # keep agents fed/alive deterministically only for this unit test via direct state setup
        if wv.tick % 30 == 10:
            wv.enemies.clear()
        for a in wv.agents:
            a["hunger"] = 0
            a["hp"] = 100
        wv.step([0, 0, 0, 0], record_events=True)
    mv = wv.metrics()
    vic_ok = mv["won"] is True and mv["end_reason"] == "victory" and mv["waves_cleared"] == 10 and mv["alive_end"] == 4
    checks["victory_rule_w10_4"] = vic_ok
    if not vic_ok:
        errors.append(f"Victory check failed: {mv}")

    # Extinction exact boundary at tick 30 retains 29/30 without closing wave 1
    we = WorldV2(9, cooperation=True, scenario_id="base", difficulty="normal", waves_target=10)
    for _ in range(29):
        if we.tick % 30 == 10:
            we.enemies.clear()
        we.step([0, 0, 0, 0], record_events=False)
    for a in we.agents:
        a["hunger"] = 100
        a["hp"] = 1
    we.step([0, 0, 0, 0], record_events=True)
    me = we.metrics()
    bound_ok = (
        me["end_reason"] == "extinction"
        and me["won"] is False
        and me["waves_cleared"] == 0
        and abs(me["wave_fraction"] - 29.0 / 30.0) < 1e-9
    )
    checks["extinction_boundary_29_30"] = bound_ok
    if not bound_ok:
        errors.append(f"Extinction boundary check failed: {me}")

    return {
        "ok": len(errors) == 0,
        "world_revision": WORLD_REVISION_V2,
        "checks": checks,
        "errors": errors,
    }


def _validate_metric_line(row: dict, idx: int, holdout_seeds: set[int]) -> list[str]:
    errors: list[str] = []
    missing = sorted(REQUIRED_METRIC_KEYS - set(row.keys()))
    if missing:
        errors.append(f"metrics.jsonl line {idx} missing keys: {missing}")
        return errors
    if row["gen"] != idx:
        errors.append(f"metrics.jsonl line {idx} expected gen={idx}, got {row['gen']}")

    for section in ("train", "eval"):
        sec = row[section]
        wr = sec.get("winRate")
        if wr is None or not (0.0 <= float(wr) <= 1.0):
            errors.append(f"gen {idx} {section}.winRate out of [0,1]: {wr}")
        if sec.get("validEpisodes", 0) > sec.get("plannedEpisodes", 0):
            errors.append(f"gen {idx} {section} validEpisodes > plannedEpisodes")

    inv = row["actionFreq"].get("invalidRate")
    if inv is None or not (0.0 <= float(inv) <= 1.0):
        errors.append(f"gen {idx} actionFreq.invalidRate out of [0,1]: {inv}")
    if len(row["actionFreq"].get("attempted", [])) != len(ACTION_NAMES):
        errors.append(f"gen {idx} actionFreq.attempted length != {len(ACTION_NAMES)}")
    if len(row["actionFreq"].get("applied", [])) != len(ACTION_NAMES):
        errors.append(f"gen {idx} actionFreq.applied length != {len(ACTION_NAMES)}")

    mat = row["interactionMatrix4x4"]
    if (
        not isinstance(mat, list)
        or len(mat) != 4
        or any(not isinstance(r, list) or len(r) != 4 or any(x < 0 for x in r) for r in mat)
    ):
        errors.append(f"gen {idx} invalid interactionMatrix4x4")

    dc = row["deathCauses"]
    for key in ("enemy", "hunger", "other"):
        if dc.get(key, -1) < 0:
            errors.append(f"gen {idx} negative deathCauses.{key}")

    sf = row["sharedFood"]
    if sf.get("effective", 0) > sf.get("attempts", 0):
        errors.append(f"gen {idx} sharedFood.effective > attempts")
    if sf.get("needful", 0) > sf.get("effective", 0):
        errors.append(f"gen {idx} sharedFood.needful > effective")

    if holdout_seeds:
        leaked = _extract_seeds_recursive(row) & holdout_seeds
        if leaked:
            errors.append(f"gen {idx} leaked holdout seeds into metrics.jsonl")
    return errors


def audit_experiment_dir(
    exp_dir: Path,
    *,
    root: Path = ROOT,
    require_freeze: bool = True,
    check_holdout_leakage: bool = True,
) -> dict:
    """Audit a single v2 experiment directory (runs/exp-<id>/)."""
    exp_dir = Path(exp_dir).resolve()
    errors: list[str] = []
    warnings: list[str] = []

    if not exp_dir.is_dir():
        return {"ok": False, "experiment_id": exp_dir.name, "errors": ["directory not found"]}

    freeze_info = None
    freeze_path = exp_dir / "freeze.json"
    if freeze_path.is_file():
        freeze_info = verify_freeze(exp_dir, freeze_path=freeze_path)
        if not freeze_info["ok"]:
            errors.append(f"freeze verification failed: {freeze_info['mismatches'][:3]}")
    elif require_freeze:
        errors.append("missing freeze.json")
    else:
        warnings.append("no freeze.json present (unfrozen draft)")

    holdout_seeds: set[int] = set()
    if check_holdout_leakage:
        hc = root / "validation" / "holdout_002_cases.json"
        if hc.is_file():
            holdout_seeds = {int(c["seed"]) for c in json.loads(hc.read_text(encoding="utf-8")).get("cases", [])}

    for req_file in ("manifest.json", "config.json", "metrics.jsonl"):
        if not (exp_dir / req_file).is_file():
            errors.append(f"missing required file: {req_file}")

    if (exp_dir / "config.json").is_file() and holdout_seeds:
        cfg = json.loads((exp_dir / "config.json").read_text(encoding="utf-8"))
        leaked = _extract_seeds_recursive(cfg) & holdout_seeds
        if leaked:
            errors.append(f"CRITICAL: config.json contains {len(leaked)} seed(s) from holdout_002!")

    if (exp_dir / "manifest.json").is_file():
        man = json.loads((exp_dir / "manifest.json").read_text(encoding="utf-8"))
        if man.get("world_revision") not in ("v2", None):
            warnings.append(f"manifest world_revision={man.get('world_revision')}")

    gen_count = 0
    if (exp_dir / "metrics.jsonl").is_file():
        lines = [ln for ln in (exp_dir / "metrics.jsonl").read_text(encoding="utf-8").splitlines() if ln.strip()]
        gen_count = len(lines)
        for idx, line in enumerate(lines):
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                errors.append(f"metrics.jsonl line {idx} invalid JSON: {exc}")
                continue
            errors.extend(_validate_metric_line(row, idx, holdout_seeds))

    # Checkpoint validation
    ckpt_ok = False
    latest_path = exp_dir / "checkpoints" / "latest.json"
    if latest_path.is_file():
        latest = json.loads(latest_path.read_text(encoding="utf-8"))
        ckpt_rel = latest.get("checkpoint_dir")
        ckpt_dir = (exp_dir / ckpt_rel) if ckpt_rel else None
        if ckpt_dir is not None and not ckpt_dir.is_dir() and ckpt_rel:
            alt = exp_dir / "checkpoints" / ckpt_rel
            if alt.is_dir():
                ckpt_dir = alt
        if ckpt_dir is None or not ckpt_dir.is_dir():
            errors.append(f"checkpoint_dir not found: {ckpt_rel}")
        else:
            pop_p = ckpt_dir / "population.npz"
            rng_p = ckpt_dir / "rng_state.json"
            state_p = ckpt_dir / "state.json"
            missing_cp = [p.name for p in (pop_p, rng_p, state_p) if not p.is_file()]
            if missing_cp:
                errors.append(f"checkpoint missing files: {missing_cp}")
            else:
                if "population_sha256" in latest and sha256_file(pop_p) != latest["population_sha256"]:
                    errors.append("checkpoint population_sha256 mismatch")
                if "state_sha256" in latest and sha256_file(state_p) != latest["state_sha256"]:
                    errors.append("checkpoint state_sha256 mismatch")
                ckpt_ok = True
    else:
        warnings.append("no checkpoints/latest.json found")

    # Champions verification
    champ_dirs = sorted((exp_dir / "champions").glob("gen-*")) if (exp_dir / "champions").is_dir() else []
    for cd in champ_dirs:
        mp = cd / "manifest.json"
        pp = cd / "params.npz"
        if not mp.is_file() or not pp.is_file():
            errors.append(f"incomplete champion directory: {cd.name}")
            continue
        cm = json.loads(mp.read_text(encoding="utf-8"))
        expected_sha = cm.get("params_sha256")
        if expected_sha and sha256_file(pp) != expected_sha:
            errors.append(f"champion params_sha256 mismatch in {cd.name}")

    return {
        "ok": len(errors) == 0,
        "experiment_id": exp_dir.name,
        "generations_recorded": gen_count,
        "checkpoint_ok": ckpt_ok,
        "champions_checked": len(champ_dirs),
        "freeze_checked": freeze_info is not None,
        "warnings": warnings,
        "errors": errors,
    }


def run_full_audit(
    root: Path = ROOT,
    exp_dirs: list[Path] | None = None,
    *,
    require_freeze: bool = True,
) -> dict:
    piloto = check_piloto_001_intact(root)
    holdout = check_holdout_commitment(root)
    world_v2 = audit_world_v2_integrity(root)
    experiments = [
        audit_experiment_dir(p, root=root, require_freeze=require_freeze)
        for p in (exp_dirs or [])
    ]
    all_ok = piloto["ok"] and holdout["ok"] and world_v2["ok"] and all(e["ok"] for e in experiments)
    return {
        "ok": all_ok,
        "piloto_001": piloto,
        "holdout_002": holdout,
        "world_v2": world_v2,
        "experiments": experiments,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Independent integrity auditor for Unscripted v2.")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--exp", type=Path, action="append", default=[], help="Experiment dir(s) to audit")
    parser.add_argument("--allow-unfrozen", action="store_true", help="Warn instead of fail when freeze.json is absent")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args(argv)

    report = run_full_audit(args.root, args.exp, require_freeze=not args.allow_unfrozen)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

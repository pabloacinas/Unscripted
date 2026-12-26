"""Open the committed cases only after the frozen pilot has passed the audit."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import platform
from statistics import mean
from time import monotonic, process_time

from validation.audit_pilot import (
    COMMIT, FREEZE, HOLDOUT, ROOT, RUN, audit_hashes, digest, play, read, require, save,
)
from validation.pilot_analysis import auxiliary, paired_waves, random_actions, random_seed, summarize
from learning import load_team
from world import ACTION_NAMES, OBS_NAMES, WORLD_REVISION
import numpy as np


ARMS = ("azar", "g0", "seleccionado", "ablacion", "reentrenado")
FAMILIES = ("base", "sparse", "rush")
CONTRASTS = (("seleccionado", "azar"), ("seleccionado", "g0"),
             ("seleccionado", "ablacion"), ("reentrenado", "ablacion"))


def opened_cases(path, public):
    payload = path.read_bytes()
    require(sha256(payload).hexdigest() == HOLDOUT, "huella de los bytes de la reserva")
    reserve = json.loads(payload)
    require(reserve["version"] == 1 and set(reserve["known"]) == {"base"} and
            set(reserve["generalization"]) == {"sparse", "rush"}, "esquema de reserva")
    families = reserve["known"] | reserve["generalization"]
    cases = [(f"{family}-{index}", family, seed) for family in FAMILIES
             for index, seed in enumerate(families[family])]
    require(Counter(family for _, family, _ in cases) == {"base": 4, "sparse": 2, "rush": 2},
            "tamaños de reserva")
    combined = [*public["train"], *public["validation"], *public["replicas"],
                *(seed for _, _, seed in cases)]
    require(len(combined) == 22 and len(set(combined)) == 22
            and all(type(seed) is int and 100 <= seed < 2**32 for seed in combined), "disjunción de semillas")
    return payload, cases


def behavior(frames):
    attempted, applied = [Counter() for _ in range(4)], [Counter() for _ in range(4)]
    live_ticks = [0] * 4
    deliveries = []
    for before, after in zip(frames, frames[1:]):
        for old, current in zip(before["agents"], after["agents"]):
            aid = current["id"]
            live_ticks[aid] += old["alive"]
            if current["action"] is not None:
                action = ACTION_NAMES[current["action"]]
                attempted[aid][action] += 1
                if current["decision"]["resolution"] == "applied":
                    applied[aid][action] += 1
        for event in after["events"]:
            if event["type"] == "give":
                actor, target = event["actor"]["id"], event["target"]["id"]
                deliveries.append(dict(tick=after["tick"], actor=actor, target=target,
                                       units=event["payload"]["amount"],
                                       donor_before=before["agents"][actor]["food"],
                                       receiver_hunger_before=before["agents"][target]["hunger"],
                                       receiver_food_before=before["agents"][target]["food"]))
    return dict(live_ticks=live_ticks, actions_attempted=attempted,
                actions_applied=applied, effective_deliveries=deliveries)


def analyze(episodes, cases):
    groups = {family: [case for case, group, _ in cases if family == group] for family in FAMILIES}
    groups["generalizacion"] = groups["sparse"] + groups["rush"]
    groups["total"] = [(case) for case, _, _ in cases]
    summaries, contrasts = [], []
    for replica in (1, 2):
        observed = {arm: {row["case"]: row for row in episodes if row["replica"] == replica and
                    row["arm"] == arm and row["valid"]} for arm in ARMS}
        for family, ids in groups.items():
            rows = {arm: {case: item for case, item in observed[arm].items() if case in ids} for arm in ARMS}
            for arm, bank in rows.items():
                values = list(bank.values())
                summaries.append(dict(replica=replica, family=family, arm=arm, **summarize(ids, bank),
                                      give_attempts=sum(e["give_attempts"] for e in values),
                                      give_effective=sum(e["give_effective"] for e in values),
                                      food_given=sum(e["food_given"] for e in values),
                                      live_decision_ticks=sum(sum(e["behavior"]["live_ticks"]) for e in values),
                                      mean_first_death_if_observed=mean(deaths) if (deaths := [
                                          e["first_death_tick"] for e in values if e["first_death_tick"] is not None])
                                      else None))
            for left, right in CONTRASTS:
                paired = paired_waves(ids, rows[left], rows[right])
                contrasts.append(dict(replica=replica, family=family, left=left, right=right, **paired))
    return dict(summaries=summaries, contrasts=contrasts)


def execute(reserve, out, before):
    audit_hashes(RUN)
    public = read(RUN / "input.json")
    evidence = read(before)
    require(evidence["freeze_sha256"] == FREEZE and evidence["holdout_commitment_sha256"] == HOLDOUT
            and (evidence["frozen_files"], evidence["replayed_training"], evidence["replayed_validation"],
                 evidence["checked_exports"]) == (79, 256, 64, 16), "acta de auditoría previa")
    require(len(evidence["runs"]) == 4 and {(x["replica"], x["arm"]) for x in evidence["runs"]} ==
            {(r, arm) for r in (1, 2) for arm in ("enabled", "disabled")}, "modelos aprobados")
    run_map = {(row["replica"], row["arm"]): row for row in evidence["runs"]}
    models = {}
    teams = {}
    for replica in (1, 2):
        enabled, disabled = [run_map[replica, arm] for arm in ("enabled", "disabled")]
        models.update({(replica, "g0"): enabled["generation_0"], (replica, "seleccionado"): enabled["selected"],
                       (replica, "reentrenado"): disabled["selected"], (replica, "ablacion"): enabled["selected"]})
        for arm in ARMS[1:]:
            meta = models[replica, arm]
            model = RUN / meta["path"]
            require(digest(model / "params.npz") == meta["weights_sha256"]
                    and digest(model / "manifest.json") == meta["manifest_sha256"], (replica, arm))
            teams[replica, arm] = load_team(model, obs_names=OBS_NAMES, action_names=ACTION_NAMES)

    out.mkdir(parents=True, exist_ok=True)
    require(not any((out / name).exists() for name in (
        "apertura.json", "casos-abiertos.json", "episodios.jsonl", "trazas", "resultados.json")), "salida ya usada")
    before_hash = digest(before)
    source = {path.name: digest(path) for path in (Path(__file__), ROOT / "validation/audit_pilot.py",
                                                 ROOT / "validation/pilot_analysis.py")}
    save(out / "apertura.json", dict(utc=datetime.now(timezone.utc).isoformat(), freeze_sha256=FREEZE,
         compromiso_sha256=digest(COMMIT), holdout_sha256=HOLDOUT, auditoria_sha256=before_hash,
         scripts_sha256=source, python=platform.python_version(), numpy=np.__version__, mundo=WORLD_REVISION))

    payload, cases = opened_cases(reserve, public)
    with (out / "casos-abiertos.json").open("xb") as stream:
        stream.write(payload)
    traces = out / "trazas"
    traces.mkdir()
    episodes = []
    cpu_start, wall_start = process_time(), monotonic()
    with (out / "episodios.jsonl").open("x", encoding="utf-8", newline="\n") as journal:
        for replica in (1, 2):
            for arm in ARMS:
                for case, family, seed in cases:
                    label = f"r{replica}-{arm}-{case}"
                    enabled = arm in {"azar", "g0", "seleccionado"}
                    comparator_seed = random_seed(public["replicas"][replica-1], family, seed) if arm == "azar" else None
                    if comparator_seed is None:
                        team = teams[replica, arm]
                        decide = lambda obs, tick: team.act(obs)
                    else:
                        decide = lambda obs, tick: random_actions(comparator_seed, tick)
                    row = dict(id=label, replica=replica, arm=arm, case=case, scenario=family, seed=seed,
                               model=models.get((replica, arm)), comparator_seed=str(comparator_seed)
                               if comparator_seed is not None else None, cooperation=enabled,
                               world_revision=WORLD_REVISION, max_steps=300)
                    try:
                        metrics, actions, frames, checksum = play(decide, seed, family, enabled)
                        trace_name = None
                        if (replica == 1 and case.endswith("-0")) or metrics["won"]:
                            repeated = play(decide, seed, family, enabled)
                            require(repeated == (metrics, actions, frames, checksum), (label, "reproducción"))
                            replay = play(lambda _obs, tick: actions[tick], seed, family, enabled)
                            require(replay == repeated, (label, "reproducción desde las acciones"))
                            trace_path = traces / f"{label}.json.gz"
                            data = dict(id=label, actions_sha256=checksum, metrics=metrics, raw_actions=actions,
                                        frames=frames)
                            with trace_path.open("xb") as stream:
                                stream.write(gzip.compress(json.dumps(data, ensure_ascii=False, allow_nan=False,
                                                                      separators=(",", ":")).encode(), mtime=0))
                            trace_name = f"trazas/{trace_path.name}"
                        row.update(valid=True, **metrics, auxiliary=auxiliary(metrics), actions_sha256=checksum,
                                   behavior=behavior(frames), trace=trace_name)
                    except (ValueError, KeyError, AssertionError, RuntimeError) as error:
                        row.update(valid=False, error=str(error))
                    episodes.append(row)
                    journal.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
                    journal.flush()
    results = analyze(episodes, cases)
    results.update(planned=80, valid=sum(row["valid"] for row in episodes),
                   replays=sum(bool(row.get("trace")) for row in episodes),
                   cpu_seconds=process_time()-cpu_start, wall_seconds=monotonic()-wall_start,
                   terminal_reasons=dict(Counter(row["end_reason"] for row in episodes if row["valid"])),
                   trace_sha256={path.name: digest(path) for path in sorted(traces.glob("*.json.gz"))},
                   episodes_sha256=digest(out / "episodios.jsonl"))
    save(out / "resultados.json", results)
    print(f"Episodios válidos: {results['valid']}/80; replays: {results['replays']}")
    return results["valid"] == 80


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--custody", type=Path)
    source.add_argument("--opened", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    path = args.custody or args.opened
    if args.custody:
        require(not path.resolve().is_relative_to(ROOT.parent), "la custodia debe estar fuera de Shared")
    raise SystemExit(0 if execute(path, args.out, args.audit) else 1)

"""Check the frozen pilot before accessing any held-out case."""
import os

THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "BLIS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
for variable in THREAD_VARS:
    os.environ[variable] = "1"

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
from struct import pack

import numpy as np

from learning import load_team
from learning.policy import TOURNAMENT, evolution_rng, initial_team, mutate_team
from validation.pilot_analysis import audit_snapshots, auxiliary, champion_rank
from world import ACTION_NAMES, HEIGHT, OBS_NAMES, WIDTH, WORLD_REVISION, World

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "runs/piloto-001"
FREEZE = "eb04f05991d3cec095096439c240ef8b03f9358bd19f494603d3eadd8862d4af"
HOLDOUT = "6ec0457f856ba570a351549946e1f8ff8a225dbfe03d379cae894183b9c250bc"
COMMIT = ROOT / "validation/pilot.commitment.json"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(condition, label):
    if not condition:
        raise ValueError(f"Verificación fallida: {label}")


def save(path, data):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def audit_hashes(run):
    freeze = run / "freeze.json"
    require(digest(freeze) == FREEZE, "huella de freeze.json")
    files = read(freeze)
    actual = {p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file()
              and p.relative_to(run).parts[0] != "validation" and p != freeze}
    require(len(files) == 79 and set(files) == actual, "inventario congelado")
    for name, expected in files.items():
        require(digest(run / name) == expected, name)
    commitment = read(COMMIT)["sha256"]
    require(commitment["holdout"] == HOLDOUT, "compromiso publicado en S02")
    for name in ("pilot.json", "PILOTO.md", "pilot_analysis.py"):
        require(digest(COMMIT.parent / name) == commitment[name], name)
    require(digest(run / "input.json") == commitment["pilot.json"], "insumos del piloto")
    return files


def play(decide, seed, scenario, cooperation, export=None):
    world = World(seed, cooperation, scenario)
    frames = [world.snapshot()]
    actions = []
    packed = sha256()
    if export is not None:
        require(export[0] == frames[0], "fotograma inicial")
    while not world.done:
        obs = world.observe()
        decision = decide(obs, world.tick)
        raw = decision.actions if export is not None else decision
        indices = [int(value) for value in raw]
        packed.update(pack("<4i", *indices))
        actions.append(indices)
        world.step(indices)
        frame = world.snapshot()
        frames.append(frame)
        if export is not None:
            compare_frame(export, frame, indices, obs, decision)
    if export is not None:
        require(len(export) == len(frames), "longitud de traza exportada")
    metrics = audit_snapshots(frames)
    require(all(metrics[key] == value for key, value in world.metrics().items()), "métricas del motor")
    return metrics, actions, frames, packed.hexdigest()


def compare_frame(export, frame, indices, obs, decision):
    tick = frame["tick"]
    require(tick < len(export), f"traza truncada en tick {tick}")
    displayed = export[tick]
    require(displayed["rawActions"] == indices, f"acciones crudas, tick {tick}")
    for key in frame.keys() - {"agents"}:
        require(displayed[key] == frame[key], f"{key}, tick {tick}")
    require(len(displayed["agents"]) == 4, f"agentes, tick {tick}")
    for index, (expected, shown) in enumerate(zip(frame["agents"], displayed["agents"])):
        require({k: v for k, v in shown.items() if k != "decision"} ==
                {k: v for k, v in expected.items() if k != "decision"}, f"agente {index}, tick {tick}")
        if expected["decision"] is None:
            require(shown["decision"] is None, f"decisión de agente muerto, tick {tick}")
            continue
        own = shown["decision"]
        require({k: v for k, v in own.items() if k != "neural"} ==
                {k: v for k, v in expected["decision"].items() if k != "neural"}, f"decisión, tick {tick}")
        neural = own["neural"]
        require(neural["input"] == obs[index].tolist(), f"observación, tick {tick}")
        for observed, computed in zip([*neural["layers"], neural["output"]],
                                      [decision.h1[index], decision.h2[index], decision.logits[index]], strict=True):
            np.testing.assert_allclose(observed, computed, rtol=1e-6, atol=1e-7,
                                       err_msg=f"activación agente {index}, tick {tick}")


def verify_episode(team, episode, trace=None):
    infer = team.act if trace is None else team.decide
    actual, _, _, action_hash = play(lambda obs, _tick: infer(obs), episode["seed"],
                                    episode["scenario_id"], episode["cooperation"],
                                    None if trace is None else trace["frames"])
    require(action_hash == episode["actions_sha256"], "digest de acciones")
    for key in ("won", "steps", "end_reason", "wave_fraction", "waves_cleared",
                "all_alive_steps", "alive_end", "final_hp_normalized"):
        require(actual[key] == episode[key], f"métrica {key}")
    require(actual["first_death_tick"] == episode["first_death_step"]
            and actual["give_attempts"] == episode["transfer_attempts"]
            and actual["food_given"] == episode["transfer_units"], "eventos del episodio")


def evaluation_cases(evaluation, seeds, enabled):
    episodes = evaluation["episodes"]
    require(evaluation["completed"] and evaluation["stop_reason"] is None, "evaluación parcial")
    require([(e["scenario_id"], e["seed"], e["cooperation"], e["max_steps"]) for e in episodes] ==
            [("base", seed, enabled, 300) for seed in seeds], "agenda de episodios")
    require(all(auxiliary(e) == e["auxiliary_score"] for e in episodes), "aptitud de episodio")
    score = evaluation["score"]
    require(score["wins"] == sum(e["won"] for e in episodes)
            and score["auxiliary_mean"] == mean(map(auxiliary, episodes)), "aptitud agregada")
    return episodes


def audit(run):
    files = audit_hashes(run)
    public = read(run / "input.json")
    summary = read(run / "pilot-summary.json")
    catalog = read(run / "data/index.json")
    manifest_hash = digest(run / "input.json")
    require(summary["public_manifest_sha256"] == manifest_hash and summary["status"] == "completed",
            "resumen de campaña")
    expected_groups = {(r, arm) for r in (1, 2) for arm in ("enabled", "disabled")}
    require(len(summary["runs"]) == 4 and {(x["replica"], x["arm"]) for x in summary["runs"]} ==
            expected_groups, "diseño factorial")
    require(len(catalog["runs"]) == 4 and {row["runId"] for row in catalog["runs"]} ==
            {f"r{r}-{arm}" for r, arm in expected_groups}, "catálogo")

    evidence = []
    for row in summary["runs"]:
        replica, arm = row["replica"], row["arm"]
        enabled = arm == "enabled"
        rid = f"r{replica}-{arm}"
        rel = f"replica-{replica:02d}/{arm}/learning"
        require(row["directory"] == rel, rid)
        directory = run / rel
        config = read(directory / "config.json")
        training = config["train_config"]
        seed = public["replicas"][replica - 1]
        limits = dict(evolution_seed=seed, population_size=8, elites=2, max_generations=4,
                      max_steps=50000, max_cpu_seconds=120, max_wall_seconds=180)
        require(all(training[key] == value for key, value in limits.items()) and row["evolution_seed"] == seed,
                (rid, "configuración"))
        threads = config["environment"]["thread_environment"]
        require(all(threads.get(key) == "1" for key in THREAD_VARS), (rid, "hilos de cálculo"))
        sources = config["environment"]["source_sha256"]
        require(set(sources) == {"world/__init__.py", *(f"learning/{name}.py" for name in
                ("__init__", "__main__", "artifacts", "evaluation", "policy", "training"))},
                (rid, "inventario de fuentes"))
        for name, expected in sources.items():
            require(digest(ROOT / name) == expected, (rid, name))
        require(config["world_revision"] == WORLD_REVISION and config["obs_names"] == list(OBS_NAMES)
                and config["action_names"] == list(ACTION_NAMES), (rid, "contrato del mundo"))
        run_record = read(directory / "run.json")
        require(all(run_record[key] == row[key] for key in (
            "status", "stop_reason", "steps", "cpu_seconds", "wall_seconds", "generations_completed",
            "selected_generation", "selected_model_path")), (rid, "resumen de brazo"))
        require(row["status"] == "completed" and row["stop_reason"] == "generation_limit"
                and row["generations_completed"] == 4 and row["steps"] <= limits["max_steps"]
                and 0 <= row["cpu_seconds"] <= limits["max_cpu_seconds"]
                and 0 <= row["wall_seconds"] <= limits["max_wall_seconds"], (rid, "topes"))
        entries = run_record["generations"]
        require([entry["generation"] for entry in entries] == list(range(4)), (rid, "generaciones"))
        index = next(item for item in catalog["runs"] if item["runId"] == rid)
        require(index["metricsUrl"] == f"/data/{rid}-metrics.json" and len(index["replays"]) == 4, rid)
        series, = read(run / "data" / f"{rid}-metrics.json")["series"]
        require(series["manifestId"] == manifest_hash and series["replicateId"] == replica and
                series["arm"] == arm and series["split"] == "validation" and len(series["points"]) == 4,
                (rid, "serie"))
        total_steps = 0
        models, ranks = [], []
        parents, parent_order = {}, []
        initial_fingerprints = []
        verified_frames = 0
        train_cases = lambda values: [
            dict(seed=value, scenario_id="base", cooperation=enabled, max_steps=300) for value in values]
        require(config["validation"] == train_cases(public["validation"]), (rid, "configuración de validación"))
        for generation, entry in enumerate(entries):
            model_name = f"generation-{generation:04d}/model"
            record_name = f"generation-{generation:04d}/record.json"
            require(entry["model_path"] == model_name and entry["record_path"] == record_name, (rid, generation))
            model = directory / model_name
            record = read(directory / record_name)
            require(record["generation"] == generation and record["model_path"] == "model", (rid, generation))
            candidates = record["candidates"]
            require([c["candidate_id"] for c in candidates] == list(range(8)), (rid, generation, "candidatos"))
            seeds = public["train"][2 * generation:2 * generation + 2]
            require(config["training"][str(generation)] == train_cases(seeds), (rid, generation, "agenda config"))
            teams, ordering = {}, []
            for candidate in candidates:
                cid = candidate["candidate_id"]
                if generation == 0:
                    parent, origin = None, "initial"
                    team = initial_team(seed, cid)
                    initial_fingerprints.append(sha256(b"".join(arr.tobytes() for arr in team.parameters.values())).hexdigest())
                elif cid < 2:
                    parent, origin = parent_order[cid], "elite"
                    team = parents[parent]
                else:
                    draw = evolution_rng(seed, TOURNAMENT, generation, cid).choice(
                        8, size=training["tournament_size"], replace=False)
                    parent, origin = parent_order[min(draw)], "mutation"
                    team = mutate_team(parents[parent], seed, generation, cid,
                                       training["mutation_probability"], training["mutation_deviation"])
                require((candidate["parent_id"], candidate["origin"], candidate["parent_generation"]) ==
                        (parent, origin, generation - 1 if parent is not None else None), (rid, generation, cid, "linaje"))
                episodes = evaluation_cases(candidate["training"], seeds, enabled)
                for episode in episodes:
                    verify_episode(team, episode)
                    total_steps += episode["steps"]
                ordering.append((-sum(e["won"] for e in episodes), -mean(map(auxiliary, episodes)), cid))
                teams[cid] = team
            parent_order = [cid for _, _, cid in sorted(ordering)]
            parents = teams
            champion = parent_order[0]
            require(all(candidates[cid]["rank"] == rank for rank, cid in enumerate(parent_order, start=1)) and
                    champion == entry["champion_id"] == record["champion_id"], (rid, generation, "clasificación"))
            model_info = read(model / "manifest.json")
            model_hash = digest(model / "params.npz")
            require((model_info["generation"], model_info["candidate_id"], model_info["params_sha256"]) ==
                    (generation, champion, model_hash) and record["params_sha256"] == model_hash, model)
            loaded = load_team(model, obs_names=OBS_NAMES, action_names=ACTION_NAMES)
            require(all(np.array_equal(loaded.parameters[key], array) for key, array in teams[champion].parameters.items()),
                    (rid, generation, "pesos del campeón"))
            models.append(dict(path=f"{rel}/{model_name}", generation=generation, candidate=champion,
                               weights_sha256=model_hash, manifest_sha256=digest(model / "manifest.json")))
            validation = evaluation_cases(record["validation"], public["validation"], enabled)
            ranks.append(champion_rank(generation, validation))
            eid = f"{rid}-g{generation}"
            entry = index["replays"][generation]
            require((entry["episodeId"], entry["generation"], entry["traceUrl"], entry["arm"], entry["split"],
                     entry["status"], entry["caseId"]) ==
                    (eid, generation, f"/data/{eid}.json", arm, "validation", "finished", "base-0"), eid)
            trace = read(run / "data" / f"{eid}.json")
            provenance = trace["provenance"]
            first = validation[0]
            require((trace["episodeId"], trace["runId"], trace["seed"], trace["generation"], trace["schemaVersion"],
                     trace["width"], trace["height"], trace["capture"]["neuralMode"]) ==
                    (eid, rid, str(first["seed"]), generation, 1, WIDTH, HEIGHT, "all_decisions") and
                    trace["actionNames"] == list(ACTION_NAMES) and trace["obsNames"] == list(OBS_NAMES), eid)
            require(provenance == dict(arm=arm, caseId="base-0", split="validation", replicateId=replica,
                    manifestId=manifest_hash, scenarioId="base", worldRevision=WORLD_REVISION,
                    configId=digest(directory / "config.json"), modelId=model_hash, cooperation=enabled), eid)
            require(trace["result"] == dict(status="finished", terminalTick=first["steps"],
                    terminationReason=first["end_reason"], wavesCompleted=first["waves_cleared"],
                    survivors=first["alive_end"], victory=first["won"]), eid)
            for position, episode in enumerate(validation):
                verify_episode(loaded, episode, trace if position == 0 else None)
                total_steps += episode["steps"]
            verified_frames += len(trace["frames"])
            point = series["points"][generation]
            require((point["generation"], point["plannedEpisodes"], point["validEpisodes"], point["invalidEpisodes"],
                     point["wins"], point["meanWavesCompleted"], point["meanSurvivors"], point["exampleEpisodeIds"],
                     point["status"]) == (generation, 4, 4, 0, ranks[-1][0], mean(e["waves_cleared"] for e in validation),
                     mean(e["alive_end"] for e in validation), [eid], "complete"), (eid, "métricas publicadas"))
        require(total_steps == row["steps"], (rid, "transiciones agregadas"))
        selected = max(range(4), key=ranks.__getitem__)
        require(row["selected_generation"] == selected and
                row["selected_model_path"] == f"generation-{selected:04d}/model", (rid, "selección final"))
        evidence.append(dict(replica=replica, arm=arm, generation_0=models[0], selected=models[selected],
                             steps=total_steps, cpu_seconds=row["cpu_seconds"], wall_seconds=row["wall_seconds"],
                             validation_rank=ranks, initial_fingerprints=initial_fingerprints,
                             frames_checked=verified_frames))
    for replica in (1, 2):
        first, second = [row for row in evidence if row["replica"] == replica]
        require(first["initial_fingerprints"] == second["initial_fingerprints"], (replica, "población inicial"))
    return dict(freeze_sha256=FREEZE, holdout_commitment_sha256=HOLDOUT, frozen_files=len(files),
                replayed_training=256, replayed_validation=64, checked_exports=16, runs=evidence)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    evidence = audit(RUN)
    save(args.out, evidence)
    print("79 huellas, 256 episodios de entrenamiento reproducidos, 64 de validación y 16 exportaciones verificados.")

"""Audit every champion and publish only verified replays."""
import os
for var in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[var] = "1"
from hashlib import sha256
from pathlib import Path
import json
import sys
from statistics import mean
from tempfile import TemporaryDirectory
import learning
import world


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.write_text(json.dumps(data,allow_nan=False,separators=(",",":")),encoding="utf8")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check(ok, context):
    if not ok:
        raise ValueError(f"Inconsistent pilot: {context}")


def replay(team, episode, capture):
    w = world.World(episode["seed"],episode["cooperation"],episode["scenario_id"])
    frames = [w.snapshot()] if capture else []
    h = sha256()
    while not w.done:
        obs = w.observe()
        d = team.decide(obs)
        h.update(learning.action_bytes(d.actions))
        w.step(d.actions)
        if capture:
            frame = w.snapshot()
            frame["rawActions"] = d.actions.tolist()
            for i,a in enumerate(frame["agents"]):
                if a["decision"]:
                    a["decision"]["neural"] = dict(input=obs[i].tolist(),
                        layers=[d.h1[i].tolist(),d.h2[i].tolist()],output=d.logits[i].tolist())
            frames.append(frame)
    check(h.hexdigest()==episode["actions_sha256"],"action digest")
    for k,v in w.metrics().items():
        check(episode[k]==v,k)
    return frames


def export(root, out):
    summary = read(root/"pilot-summary.json")
    inputs = read(root/"input.json")
    mid = summary["public_manifest_sha256"]
    check(summary["status"]=="completed" and len(summary["runs"])==4,"incomplete")
    catalog = []
    layers = [dict(id="h1",size=32,activation="tanh"),dict(id="h2",size=16,activation="tanh")]
    specs = {str(i):dict(layers=layers,outputKind="logits") for i in range(4)}
    stats = {k:dict(min=0,max=4 if k=="food" else 100,unit="uds" if k=="food" else "%",
                    higherIsBetter=k!="hunger") for k in ("food","hp","energy","hunger")}
    for run in summary["runs"]:
        path = root/run["directory"]
        arm,r = run["arm"],run["replica"]
        enabled = arm=="enabled"
        rid = f"r{r}-{arm}"
        config = read(path/"config.json")
        check(config["world_revision"]==world.WORLD_REVISION and
              config["train_config"]["evolution_seed"]==inputs["replicas"][r-1],rid)
        entries = read(path/"run.json")["generations"]
        check([e["generation"] for e in entries]==list(range(4)),rid)
        points,episodes = [],[]
        for entry in entries:
            g = entry["generation"]
            record = read(path/entry["record_path"])
            model = path/entry["model_path"]
            check(digest(model/"params.npz")==record["params_sha256"],model)
            team = learning.load_team(model,obs_names=world.OBS_NAMES,action_names=world.ACTION_NAMES)
            check(len(record["candidates"])==8,"population")
            for c in record["candidates"]:
                check([e["seed"] for e in c["training"]["episodes"]]==inputs["train"][2*g:2*g+2],"agenda")
            cases = record["validation"]["episodes"]
            check([e["seed"] for e in cases]==inputs["validation"],"validation")
            for j,e in enumerate(cases):
                check(e["cooperation"]==enabled and e["scenario_id"]=="base","arm")
                frames = replay(team,e,j==0)
                if j:
                    continue
                eid = f"{rid}-g{g}"
                common = dict(arm=arm,caseId="base-0",split="validation")
                episodes.append(dict(**common,episodeId=eid,traceUrl=f"/data/{eid}.json",
                                     generation=g,status="finished"))
                trace = dict(schemaVersion=1,runId=rid,episodeId=eid,seed=str(e["seed"]),generation=g,
                    width=world.WIDTH,height=world.HEIGHT,actionNames=world.ACTION_NAMES,obsNames=world.OBS_NAMES,
                    statDefinitions=stats,frames=frames,capture=dict(neuralMode="all_decisions",policySpecs=specs),
                    provenance=dict(**common,replicateId=r,manifestId=mid,scenarioId="base",
                        worldRevision=world.WORLD_REVISION,configId=digest(path/"config.json"),
                        modelId=record["params_sha256"],cooperation=enabled),
                    result=dict(status="finished",terminalTick=e["steps"],terminationReason=e["end_reason"],
                                wavesCompleted=e["waves_cleared"],survivors=e["alive_end"],victory=e["won"]))
                write(out/f"{eid}.json",trace)
            points.append(dict(generation=g,status="complete",plannedEpisodes=4,validEpisodes=4,
                invalidEpisodes=0,wins=sum(e["won"] for e in cases),winRateBounds=None,
                meanWavesCompleted=mean(e["waves_cleared"] for e in cases),
                meanSurvivors=mean(e["alive_end"] for e in cases),exampleEpisodeIds=[eid],
                cpuSecondsCumulative=run["cpu_seconds"] if g==3 else None))
        metrics = f"{rid}-metrics.json"
        write(out/metrics,dict(schemaVersion=1,runId=rid,series=[dict(seriesId=rid,comparisonGroupId=rid,
              arm=arm,split="validation",manifestId=mid,replicateId=r,aggregation="mean",points=points)]))
        label = "con transferencia" if enabled else "sin transferencia"
        catalog.append(dict(runId=rid,label=f"Réplica {r} · {label}",replays=episodes,metricsUrl="/data/"+metrics))
        print(rid,[(p["meanWavesCompleted"],p["wins"]) for p in points])
    write(out/"index.json",dict(schemaVersion=1,runs=catalog))


if __name__=="__main__":
    root = Path(sys.argv[1])
    if (root/"data").exists():
        sys.exit("data already exists")
    with TemporaryDirectory(dir=root) as temp:
        dest = Path(temp)/"data"
        dest.mkdir()
        export(root,dest)
        dest.rename(root/"data")


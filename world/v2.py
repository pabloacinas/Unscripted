"""Deterministic survival environment v2 for Unscripted Iteration 002.

Preserves world/__init__.py (v1) untouched for piloto-001 reproducibility while
adding:
- Symmetric named protagonists: Alpha, Beta, Gamma, Delta (identical starting stats).
- Configurable waves_target, scenario_id (base/sparse/rush), difficulty (easy/normal/hard),
  and cooperation toggle.
- Separated RNG substreams (layout vs enemy spawns) so base and rush share exact
  initial layouts for the same seed.
- 53-feature bounded observation vector (OBS_NAMES_V2) computed via fast linear scans
  without sorted(lambda) allocations.
- Native per-agent live telemetry counters without deepcopy during training.
- Zero knowledge of generation, candidate_id, or experiment metadata.
"""

from copy import deepcopy
from numbers import Integral
from random import Random

import numpy as np

WORLD_REVISION_V2 = "v2"
WIDTH, HEIGHT = 15, 11
WAVE_TICKS = 30
PREP_TICKS = 10
ATTACK_TICKS = 20
DEFAULT_WAVES_TARGET = 10
DEFAULT_MAX_STEPS = DEFAULT_WAVES_TARGET * WAVE_TICKS

AGENT_NAMES = ("Alpha", "Beta", "Gamma", "Delta")
ACTION_NAMES = (
    "wait",
    "move_n",
    "move_e",
    "move_s",
    "move_w",
    "gather_food",
    "eat",
    "rest",
    "melee",
    "give_food",
)
DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))
SCENARIOS = ("base", "sparse", "rush")
DIFFICULTIES = ("easy", "normal", "hard")

OBS_NAMES_V2 = (
    "hp",
    "energy",
    "hunger",
    "food",
    "attack_phase",
    "wave",
    "phase_remaining",
    "blocked_n",
    "blocked_e",
    "blocked_s",
    "blocked_w",
    "food_present",
    "food_dx",
    "food_dy",
    "food_can_gather",
    "food_dist",
    "enemy0_present",
    "enemy0_dx",
    "enemy0_dy",
    "enemy0_hp",
    "enemy0_can_melee",
    "enemy0_dist",
    "enemy1_present",
    "enemy1_dx",
    "enemy1_dy",
    "enemy1_hp",
    "enemies_nearby_r3",
    *(
        f"ally{i}_{key}"
        for i in range(3)
        for key in ("present", "dx", "dy", "hp", "hunger", "food", "can_give")
    ),
    "can_eat",
    "can_rest",
    "last_action_failed",
    "last_move_dx",
    "last_move_dy",
)

assert len(OBS_NAMES_V2) == 53

_LAYOUT_XOR = 0xA5A55A5A
_SPAWN_XOR = 0x5A5AA5A5
_MAX_MANHATTAN = float((WIDTH - 1) + (HEIGHT - 1))  # 24.0
_DX_SCALE = float(WIDTH - 1)  # 14.0
_DY_SCALE = float(HEIGHT - 1)  # 10.0

_DIFFICULTY_RESOURCE_COUNTS = {
    "easy": {"base": 28, "rush": 28, "sparse": 16},
    "normal": {"base": 24, "rush": 24, "sparse": 12},
    "hard": {"base": 20, "rush": 20, "sparse": 10},
}


def _ref(entity):
    if entity is None:
        return None
    kind = "agent" if "alive" in entity else "resource" if "quantity" in entity else "enemy"
    return {"type": kind, "id": entity["id"]}


def _closest_in_radius_one(ax, ay, items, exclude_id=None):
    best = None
    best_key = None
    for b in items:
        if exclude_id is not None and b["id"] == exclude_id:
            continue
        d = abs(b["x"] - ax) + abs(b["y"] - ay)
        if d <= 1:
            key = (d, b["y"], b["x"], b["id"])
            if best_key is None or key < best_key:
                best_key = key
                best = b
    return best


def _closest_any(ax, ay, items):
    best = None
    best_key = None
    for b in items:
        d = abs(b["x"] - ax) + abs(b["y"] - ay)
        key = (d, b["y"], b["x"], b["id"])
        if best_key is None or key < best_key:
            best_key = key
            best = b
    return best


def _enemy_params(difficulty: str, wave: int, scenario_id: str) -> tuple[int, int, int]:
    rush = 1 if scenario_id == "rush" else 0
    if difficulty == "normal":
        return 10 + 2 * wave, 2 + wave, 1 + (wave - 1) // 3 + rush
    if difficulty == "easy":
        return max(6, 8 + (3 * wave) // 2), max(1, 1 + (3 * wave) // 4), max(1, 1 + (wave - 1) // 4 + rush)
    if difficulty == "hard":
        return 12 + 3 * wave, 3 + (5 * wave) // 4, 1 + (wave - 1) // 2 + rush
    raise ValueError(f"unknown difficulty: {difficulty}")


class WorldV2:
    """Deterministic survival world v2 with 53-feature observations and live telemetry."""

    revision = WORLD_REVISION_V2

    def __init__(
        self,
        seed: int,
        cooperation: bool = True,
        scenario_id: str = "base",
        difficulty: str = "normal",
        waves_target: int = DEFAULT_WAVES_TARGET,
        max_steps: int | None = None,
    ):
        if scenario_id not in SCENARIOS:
            raise ValueError(f"unknown scenario: {scenario_id}")
        if difficulty not in DIFFICULTIES:
            raise ValueError(f"unknown difficulty: {difficulty}")
        if isinstance(waves_target, bool) or not isinstance(waves_target, Integral) or not 1 <= int(waves_target) <= 30:
            raise ValueError("waves_target must be an integer between 1 and 30")
        if not isinstance(cooperation, bool):
            raise ValueError("cooperation must be a boolean")

        self.seed = int(seed)
        self.cooperation = cooperation
        self.scenario_id = scenario_id
        self.difficulty = difficulty
        self.waves_target = int(waves_target)
        self.max_steps = self.waves_target * WAVE_TICKS if max_steps is None else int(max_steps)
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive")

        seed32 = self.seed & 0xFFFFFFFF
        rng_layout = Random(seed32 ^ _LAYOUT_XOR)
        self.rng_spawns = Random(seed32 ^ _SPAWN_XOR)

        self.tick = 0
        self.waves = 0
        self.all_alive_steps = 0
        self.done = False
        self.events: list[dict] = []
        self.enemies: list[dict] = []
        self.first_death_tick: int | None = None

        starts = [(6, 4), (8, 4), (6, 6), (8, 6)]
        rng_layout.shuffle(starts)
        self.agents: list[dict] = []
        self._agent_stats: list[dict] = []
        self._actions_attempted: list[list[int]] = [[0] * 10 for _ in range(4)]
        self._actions_applied: list[list[int]] = [[0] * 10 for _ in range(4)]
        self._last_failed: list[int] = [0, 0, 0, 0]
        self._last_dx: list[int] = [0, 0, 0, 0]
        self._last_dy: list[int] = [0, 0, 0, 0]
        self._transfer_attempts = 0
        self._transfer_units = 0
        self._needful_transfers = 0
        self._interaction_matrix: list[list[int]] = [[0] * 4 for _ in range(4)]
        self._death_causes = {"enemy": 0, "hunger": 0, "other": 0}

        for i, (x, y) in enumerate(starts):
            self.agents.append(
                {
                    "id": i,
                    "name": AGENT_NAMES[i],
                    "x": x,
                    "y": y,
                    "hp": 100,
                    "energy": 100,
                    "hunger": 0,
                    "food": 1,
                    "alive": True,
                    "action": None,
                    "decision": None,
                }
            )
            self._agent_stats.append(
                {
                    "gathered": 0,
                    "eaten": 0,
                    "kills": 0,
                    "damage_dealt": 0,
                    "damage_taken": 0,
                    "shared_given": 0,
                    "shared_received": 0,
                    "needful_gives": 0,
                    "invalid_actions": 0,
                    "alive_ticks": 0,
                    "death_cause": None,
                    "death_tick": None,
                }
            )

        # Always draw 28 cells from rng_layout so base/rush share identical layouts
        cells = rng_layout.sample(range(WIDTH * HEIGHT), 28)
        n_res = _DIFFICULTY_RESOURCE_COUNTS[difficulty][scenario_id]
        self.resources: list[dict] = [
            {"id": i, "kind": "berries", "x": c % WIDTH, "y": c // WIDTH, "quantity": 3, "maxQuantity": 3}
            for i, c in enumerate(cells[:n_res])
        ]
        self._obs_buf = np.zeros((4, 53), dtype=np.float32)

    @property
    def wave(self) -> int:
        return min(self.waves_target, self.waves + 1)

    @property
    def phase(self) -> str:
        return "attack" if self.tick - WAVE_TICKS * self.waves >= PREP_TICKS or self.tick == self.max_steps else "preparation"

    def observe(self) -> np.ndarray:
        obs = np.zeros((4, 53), dtype=np.float32)
        agents = self.agents
        resources = self.resources
        enemies = self.enemies
        attack = 1.0 if self.phase == "attack" else 0.0
        mod = self.tick % WAVE_TICKS
        remaining = 0.0 if self.done else ((WAVE_TICKS - mod) / ATTACK_TICKS if attack else (PREP_TICKS - mod) / PREP_TICKS)
        wave_norm = self.wave / float(self.waves_target)
        coop = self.cooperation

        live_agents = [a for a in agents if a["alive"]]

        for a in live_agents:
            aid = a["id"]
            ax = a["x"]
            ay = a["y"]
            afood = a["food"]
            aenergy = a["energy"]
            row = obs[aid]

            row[0] = a["hp"] / 100.0
            row[1] = aenergy / 100.0
            row[2] = a["hunger"] / 100.0
            row[3] = afood / 4.0
            row[4] = attack
            row[5] = wave_norm
            row[6] = remaining
            row[7] = 1.0 if ay == 0 else 0.0
            row[8] = 1.0 if ax == WIDTH - 1 else 0.0
            row[9] = 1.0 if ay == HEIGHT - 1 else 0.0
            row[10] = 1.0 if ax == 0 else 0.0

            # Closest food across full arena (linear scan)
            if resources:
                best_r = None
                best_key = None
                best_d = 999
                for r in resources:
                    d = abs(r["x"] - ax) + abs(r["y"] - ay)
                    key = (d, r["y"], r["x"], r["id"])
                    if best_key is None or key < best_key:
                        best_key = key
                        best_r = r
                        best_d = d
                row[11] = 1.0
                row[12] = (best_r["x"] - ax) / _DX_SCALE
                row[13] = (best_r["y"] - ay) / _DY_SCALE
                row[14] = 1.0 if (best_d <= 1 and afood < 4) else 0.0
                row[15] = best_d / _MAX_MANHATTAN

            # Two closest enemies + local density within r <= 3 (single linear scan)
            if enemies:
                e0 = None
                e0_key = None
                e0_d = 999
                e1 = None
                e1_key = None
                nearby_r3 = 0
                for e in enemies:
                    d = abs(e["x"] - ax) + abs(e["y"] - ay)
                    if d <= 3:
                        nearby_r3 += 1
                    key = (d, e["y"], e["x"], e["id"])
                    if e0_key is None or key < e0_key:
                        e1 = e0
                        e1_key = e0_key
                        e0 = e
                        e0_key = key
                        e0_d = d
                    elif e1_key is None or key < e1_key:
                        e1 = e
                        e1_key = key
                row[16] = 1.0
                row[17] = (e0["x"] - ax) / _DX_SCALE
                row[18] = (e0["y"] - ay) / _DY_SCALE
                hp0 = e0["hp"] / 30.0
                row[19] = 1.0 if hp0 > 1.0 else hp0
                row[20] = 1.0 if (e0_d <= 1 and aenergy >= 3) else 0.0
                row[21] = e0_d / _MAX_MANHATTAN
                if e1 is not None:
                    row[22] = 1.0
                    row[23] = (e1["x"] - ax) / _DX_SCALE
                    row[24] = (e1["y"] - ay) / _DY_SCALE
                    hp1 = e1["hp"] / 30.0
                    row[25] = 1.0 if hp1 > 1.0 else hp1
                row[26] = 1.0 if nearby_r3 >= 4 else nearby_r3 / 4.0

            # Up to 3 live allies sorted by (dist, y, x, id)
            allies = []
            for b in live_agents:
                if b["id"] == aid:
                    continue
                d = abs(b["x"] - ax) + abs(b["y"] - ay)
                allies.append((d, b["y"], b["x"], b["id"], b))
            if len(allies) > 1:
                allies.sort()
            for j, (d, _by, _bx, _bid, b) in enumerate(allies):
                k = 27 + 7 * j
                row[k] = 1.0
                row[k + 1] = (b["x"] - ax) / _DX_SCALE
                row[k + 2] = (b["y"] - ay) / _DY_SCALE
                row[k + 3] = b["hp"] / 100.0
                row[k + 4] = b["hunger"] / 100.0
                row[k + 5] = b["food"] / 4.0
                row[k + 6] = 1.0 if (coop and d <= 1 and afood > 0 and b["food"] < 4) else 0.0

            # Immediate proprioception
            row[48] = 1.0 if afood > 0 else 0.0
            row[49] = 1.0 if aenergy < 100 else 0.0
            row[50] = float(self._last_failed[aid])
            row[51] = float(self._last_dx[aid])
            row[52] = float(self._last_dy[aid])

        return obs

    def _event(self, typ: str, actor=None, target=None, **payload):
        self.events.append({"type": typ, "actor": _ref(actor), "target": _ref(target), "payload": payload})

    def _damage(self, source, target, amount: int, *, record_events: bool, cause_if_agent: str):
        amount = min(amount, target["hp"])
        target["hp"] -= amount
        if source is not None and "alive" in source:
            self._agent_stats[source["id"]]["damage_dealt"] += amount
        if "alive" in target:
            self._agent_stats[target["id"]]["damage_taken"] += amount
        if record_events:
            self._event("damage", source, target, amount=amount)
        if target["hp"] == 0:
            if "alive" in target:
                target["alive"] = False
                st = self._agent_stats[target["id"]]
                st["death_cause"] = cause_if_agent
                st["death_tick"] = self.tick + 1
                self._death_causes[cause_if_agent] = self._death_causes.get(cause_if_agent, 0) + 1
                if self.first_death_tick is None:
                    self.first_death_tick = self.tick + 1
                if record_events:
                    self._event("death", source, target, cause=cause_if_agent)
            else:
                if source is not None and "alive" in source:
                    self._agent_stats[source["id"]]["kills"] += 1
                self.enemies.remove(target)
                if record_events:
                    self._event("death", source, target)

    def _resolve(self, a: dict, i: int, b, *, record_events: bool):
        aid = a["id"]
        st = self._agent_stats[aid]
        self._last_dx[aid] = 0
        self._last_dy[aid] = 0

        if i == 0:
            return None
        if 1 <= i <= 4:
            dx, dy = DIRECTIONS[i - 1]
            x, y = a["x"] + dx, a["y"] + dy
            if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
                return "boundary"
            if a["energy"] < 1:
                return "energy"
            a["x"] = x
            a["y"] = y
            a["energy"] -= 1
            self._last_dx[aid] = dx
            self._last_dy[aid] = dy
            return None
        if i == 5:
            if b is None or b["quantity"] == 0 or a["food"] >= 4:
                return "unavailable"
            b["quantity"] -= 1
            a["food"] += 1
            st["gathered"] += 1
            if record_events:
                self._event("gather", a, b, amount=1)
            if b["quantity"] == 0:
                self.resources.remove(b)
                if record_events:
                    self._event("depleted", a, b)
            return None
        if i == 6:
            if a["food"] == 0:
                return "empty"
            a["food"] -= 1
            a["hunger"] = max(0, a["hunger"] - 50)
            a["hp"] = min(100, a["hp"] + 15)
            st["eaten"] += 1
            if record_events:
                self._event("eat", a, a, amount=1)
            return None
        if i == 7:
            if a["energy"] == 100:
                return "full"
            a["energy"] = min(100, a["energy"] + 12)
            return None
        if i == 8:
            if b is None or b["hp"] == 0 or a["energy"] < 3:
                return "unavailable"
            a["energy"] -= 3
            self._damage(a, b, 15, record_events=record_events, cause_if_agent="enemy")
            return None
        if i == 9:
            self._transfer_attempts += 1
            if record_events:
                self._event("give_attempt", a, b)
            if not self.cooperation:
                return "disabled"
            if b is None or a["food"] == 0 or b["food"] >= 4:
                return "unavailable"
            pre_donor_food = a["food"]
            pre_rec_food = b["food"]
            pre_rec_hunger = b["hunger"]
            a["food"] -= 1
            b["food"] += 1
            self._transfer_units += 1
            st["shared_given"] += 1
            self._agent_stats[b["id"]]["shared_received"] += 1
            self._interaction_matrix[aid][b["id"]] += 1
            needful = pre_rec_hunger >= 50 or pre_rec_food == 0
            if needful:
                self._needful_transfers += 1
                st["needful_gives"] += 1
            if record_events:
                self._event(
                    "give",
                    a,
                    b,
                    amount=1,
                    donor_food_before=pre_donor_food,
                    recipient_food_before=pre_rec_food,
                    recipient_hunger_before=pre_rec_hunger,
                    needful=needful,
                )
            return None
        return "invalid"

    def _spawn(self, *, record_events: bool):
        enemy_hp, _enemy_dmg, count = _enemy_params(self.difficulty, self.wave, self.scenario_id)
        for j in range(count):
            x = self.rng_spawns.randrange(WIDTH)
            y = self.rng_spawns.randrange(HEIGHT)
            if self.rng_spawns.randrange(2):
                x = self.rng_spawns.choice((0, WIDTH - 1))
            else:
                y = self.rng_spawns.choice((0, HEIGHT - 1))
            e = {"id": self.wave * 10 + j, "kind": "wolf", "x": x, "y": y, "hp": enemy_hp, "maxHp": enemy_hp}
            self.enemies.append(e)
            if record_events:
                self._event("spawn", None, e)

    def step(self, actions, *, record_events: bool = True):
        if self.done:
            raise RuntimeError("episode finished")
        if len(actions) != 4:
            raise ValueError("expected four action indices")
        parsed = []
        for idx in actions:
            if not isinstance(idx, Integral) or isinstance(idx, bool):
                raise ValueError("expected four action indices")
            val = int(idx)
            if not 0 <= val < 10:
                raise ValueError("expected four action indices")
            parsed.append(val)

        if record_events:
            self.events = []
        elif self.events:
            self.events.clear()

        live = [a for a in self.agents if a["alive"]]
        pending = []
        tick_mod = self.tick % 4
        for j in range(4):
            k = (j + tick_mod) % 4
            a = self.agents[k]
            act = parsed[k]
            a["action"] = None
            a["decision"] = None
            if a["alive"]:
                if act == 5:
                    target = _closest_in_radius_one(a["x"], a["y"], self.resources)
                elif act == 8:
                    target = _closest_in_radius_one(a["x"], a["y"], self.enemies)
                elif act == 9:
                    target = _closest_in_radius_one(a["x"], a["y"], live, exclude_id=a["id"])
                else:
                    target = None
                pending.append((a, act, target))

        for a, act, target in pending:
            aid = a["id"]
            reason = self._resolve(a, act, target, record_events=record_events)
            self._actions_attempted[aid][act] += 1
            self._agent_stats[aid]["alive_ticks"] += 1
            if reason is None:
                self._actions_applied[aid][act] += 1
                self._last_failed[aid] = 0
            else:
                self._agent_stats[aid]["invalid_actions"] += 1
                self._last_failed[aid] = 1
            a["action"] = act
            if record_events:
                a["decision"] = {
                    "observedTick": self.tick,
                    "reason": reason,
                    "neural": None,
                    "resolution": "no_effect" if reason else "applied",
                }

        _, enemy_dmg, _ = _enemy_params(self.difficulty, self.wave, self.scenario_id)
        for e in self.enemies:
            alive_now = [a for a in live if a["alive"]]
            if not alive_now:
                break
            target = _closest_any(e["x"], e["y"], alive_now)
            if abs(e["x"] - target["x"]) + abs(e["y"] - target["y"]) <= 1:
                self._damage(e, target, enemy_dmg, record_events=record_events, cause_if_agent="enemy")
            else:
                if target["x"] != e["x"]:
                    e["x"] += 1 if target["x"] > e["x"] else -1
                else:
                    e["y"] += 1 if target["y"] > e["y"] else -1

        for a in live:
            if a["alive"]:
                a["hunger"] = min(100, a["hunger"] + 1)
                if a["hunger"] == 100:
                    self._damage(None, a, 1, record_events=record_events, cause_if_agent="hunger")

        self.tick += 1
        count = sum(1 for a in self.agents if a["alive"])
        if count == 4:
            self.all_alive_steps += 1
        if count and self.tick % WAVE_TICKS == PREP_TICKS:
            self._spawn(record_events=record_events)
        if count and self.tick % WAVE_TICKS == 0:
            self.waves += 1
            if record_events:
                for e in self.enemies:
                    self._event("retreat", e)
            self.enemies.clear()
            if record_events:
                self._event("wave_end", wave=self.waves)
        self.done = (count == 0) or (self.tick >= self.max_steps)
        if self.done and record_events:
            self._event("end", **self.metrics())

    def metrics(self) -> dict:
        n = sum(1 for a in self.agents if a["alive"])
        end_reason = (
            "extinction"
            if n == 0
            else ("victory" if (self.waves == self.waves_target and n == 4) else "horizon")
            if self.done
            else None
        )
        wave_fraction = min(WAVE_TICKS - 1, self.tick - WAVE_TICKS * self.waves) / float(WAVE_TICKS)
        if self.waves == self.waves_target:
            wave_fraction = 0.0
        alive_ticks = [st["alive_ticks"] for st in self._agent_stats]
        total_live = sum(alive_ticks)
        total_invalid = sum(st["invalid_actions"] for st in self._agent_stats)
        return {
            "world_revision": WORLD_REVISION_V2,
            "steps": self.tick,
            "max_steps": self.max_steps,
            "end_reason": end_reason,
            "won": self.waves == self.waves_target and n == 4,
            "waves_cleared": self.waves,
            "waves_target": self.waves_target,
            "wave_fraction": wave_fraction,
            "all_alive_steps": self.all_alive_steps,
            "alive_end": n,
            "final_hp_normalized": [a["hp"] / 100.0 for a in self.agents],
            "alive_ticks_by_agent": alive_ticks,
            "total_live_ticks": total_live,
            "total_invalid_actions": total_invalid,
            "total_gathered": sum(st["gathered"] for st in self._agent_stats),
            "total_eaten": sum(st["eaten"] for st in self._agent_stats),
            "total_kills": sum(st["kills"] for st in self._agent_stats),
            "total_enemy_damage": sum(st["damage_dealt"] for st in self._agent_stats),
            "death_causes": dict(self._death_causes),
            "first_death_tick": self.first_death_tick,
            "transfer_attempts": self._transfer_attempts,
            "transfer_units": self._transfer_units,
            "needful_transfers": self._needful_transfers,
            "interaction_matrix_4x4": [list(row) for row in self._interaction_matrix],
            "actions_attempted": [list(row) for row in self._actions_attempted],
            "actions_applied": [list(row) for row in self._actions_applied],
        }

    def snapshot(self) -> dict:
        agents_snap = []
        for a, st in zip(self.agents, self._agent_stats):
            agents_snap.append(
                {
                    "id": a["id"],
                    "name": a["name"],
                    "x": a["x"],
                    "y": a["y"],
                    "hp": a["hp"],
                    "energy": a["energy"],
                    "hunger": a["hunger"],
                    "food": a["food"],
                    "alive": a["alive"],
                    "action": a["action"],
                    "decision": deepcopy(a["decision"]),
                    "stats": {
                        "gathered": st["gathered"],
                        "eaten": st["eaten"],
                        "kills": st["kills"],
                        "damageDealt": st["damage_dealt"],
                        "damageTaken": st["damage_taken"],
                        "sharedGiven": st["shared_given"],
                        "sharedReceived": st["shared_received"],
                        "invalidActions": st["invalid_actions"],
                        "deathCause": st["death_cause"],
                        "deathTick": st["death_tick"],
                    },
                }
            )
        return {
            "worldRevision": WORLD_REVISION_V2,
            "tick": self.tick,
            "wave": self.wave,
            "wavesTarget": self.waves_target,
            "phase": self.phase,
            "wavesCompleted": self.waves,
            "done": self.done,
            "width": WIDTH,
            "height": HEIGHT,
            "agents": agents_snap,
            "enemies": deepcopy(self.enemies),
            "resources": deepcopy(self.resources),
            "events": deepcopy(self.events),
        }

"""Deterministic survival environment. No policy or training dependencies."""
from copy import deepcopy
from numbers import Integral
from random import Random

import numpy as np

WIDTH, HEIGHT, MAX_STEPS = 15, 11, 300
WORLD_REVISION = "v1"
ACTION_NAMES = tuple("wait move_n move_e move_s move_w gather_food eat rest melee give_food".split())
DIRECTIONS = ((0,-1), (1,0), (0,1), (-1,0))
OBS_NAMES = tuple("hp energy hunger food attack_phase wave phase_remaining blocked_n blocked_e blocked_s blocked_w food_present food_dx food_dy enemy_present enemy_dx enemy_dy enemy_hp".split()) + tuple(
    f"ally{i}_{key}" for i in range(3) for key in ("present","dx","dy","hp","hunger","food"))


def distance(a, b):
    return abs(a["x"]-b["x"]) + abs(a["y"]-b["y"])


def nearby(a, items, radius):
    return sorted((b for b in items if b is not a and distance(a,b) <= radius),
                  key=lambda b: (distance(a,b), b["y"], b["x"], b["id"]))


def ref(entity):
    if entity is None:
        return None
    kind = "agent" if "alive" in entity else "resource" if "quantity" in entity else "enemy"
    return dict(type=kind, id=entity["id"])


class World:
    def __init__(self, seed, cooperation=True, scenario_id="base"):
        if scenario_id not in ("base", "rush", "sparse"):
            raise ValueError("unknown scenario")
        self.rng = Random(int(seed))
        self.cooperation, self.scenario_id = cooperation, scenario_id
        self.tick = self.waves = self.all_alive_steps = 0
        self.done = False
        self.events, self.enemies = [], []
        starts = [(6,4),(8,4),(6,6),(8,6)]
        self.rng.shuffle(starts)
        self.agents = [dict(id=i,x=x,y=y,hp=100,energy=100,hunger=0,food=1,
                            alive=True,action=None,decision=None) for i,(x,y) in enumerate(starts)]
        cells = self.rng.sample(range(WIDTH*HEIGHT), 24)
        self.resources = [dict(id=i,kind="berries",x=c%WIDTH,y=c//WIDTH,quantity=3)
                          for i,c in enumerate(cells[:12 if scenario_id=="sparse" else 24])]

    @property
    def wave(self):
        return min(10, self.waves+1)

    @property
    def phase(self):
        return "attack" if self.tick-30*self.waves >= 10 or self.tick == MAX_STEPS else "preparation"

    def observe(self):
        obs = np.zeros((4,len(OBS_NAMES)), dtype=np.float32)
        live = [a for a in self.agents if a["alive"]]
        attack = self.phase == "attack"
        remaining = (30-self.tick%30)/20 if attack else (10-self.tick%30)/10
        for a in live:
            x,y = a["x"],a["y"]
            row = obs[a["id"]]
            row[:11] = (a["hp"]/100,a["energy"]/100,a["hunger"]/100,a["food"]/4,
                        attack,self.wave/10,0 if self.done else remaining,
                        y==0,x==WIDTH-1,y==HEIGHT-1,x==0)
            for start,items in ((11,self.resources),(14,self.enemies),(18,live)):
                for j,b in enumerate(nearby(a,items,4)[:3 if start==18 else 1]):
                    k = start+6*j
                    row[k:k+3] = (1,(b["x"]-x)/4,(b["y"]-y)/4)
                    if start==14:
                        row[k+3] = b["hp"]/30
                    if start==18:
                        row[k+3:k+6] = (b["hp"]/100,b["hunger"]/100,b["food"]/4)
        return obs

    def _event(self, typ, actor=None, target=None, **payload):
        self.events.append(dict(type=typ,actor=ref(actor),target=ref(target),payload=payload))

    def _damage(self, source, target, amount):
        amount = min(amount,target["hp"])
        target["hp"] -= amount
        self._event("damage",source,target,amount=amount)
        if not target["hp"]:
            self._event("death",source,target)
            if "alive" in target:
                target["alive"] = False
            else:
                self.enemies.remove(target)

    def _resolve(self,a,i,b):
        if i==0:
            return None
        if 1<=i<=4:
            dx,dy = DIRECTIONS[i-1]
            x,y = a["x"]+dx,a["y"]+dy
            if not (0<=x<WIDTH and 0<=y<HEIGHT):
                return "boundary"
            if a["energy"]<1:
                return "energy"
            a.update(x=x,y=y,energy=a["energy"]-1)
        elif i==5:
            if not b or not b["quantity"] or a["food"]>=4:
                return "unavailable"
            b["quantity"] -= 1
            a["food"] += 1
            self._event("gather",a,b,amount=1)
            if not b["quantity"]:
                self.resources.remove(b)
                self._event("depleted",a,b)
        elif i==6:
            if not a["food"]:
                return "empty"
            a["food"] -= 1
            a.update(hunger=max(0,a["hunger"]-50),hp=min(100,a["hp"]+15))
            self._event("eat",a,a,amount=1)
        elif i==7:
            if a["energy"]==100:
                return "full"
            a["energy"] = min(100,a["energy"]+12)
        elif i==8:
            if not b or not b["hp"] or a["energy"]<3:
                return "unavailable"
            a["energy"] -= 3
            self._damage(a,b,15)
        elif i==9:
            self._event("give_attempt",a,b)
            if not self.cooperation:
                return "disabled"
            if not b or not a["food"] or b["food"]>=4:
                return "unavailable"
            a["food"] -= 1
            b["food"] += 1
            self._event("give",a,b,amount=1)
        return None

    def _spawn(self):
        for j in range(1+(self.wave-1)//3+int(self.scenario_id=="rush")):
            x,y = self.rng.randrange(WIDTH),self.rng.randrange(HEIGHT)
            if self.rng.randrange(2):
                x = self.rng.choice((0,WIDTH-1))
            else:
                y = self.rng.choice((0,HEIGHT-1))
            e = dict(id=self.wave*10+j,kind="wolf",x=x,y=y,hp=10+2*self.wave)
            self.enemies.append(e)
            self._event("spawn",None,e)

    def step(self,actions):
        if self.done:
            raise RuntimeError("episode finished")
        if len(actions)!=4 or any(not isinstance(i,Integral) or isinstance(i,bool)
                                  or not 0<=i<len(ACTION_NAMES) for i in actions):
            raise ValueError("expected four action indices")
        self.events = []
        live = [a for a in self.agents if a["alive"]]
        targets = {5:self.resources,8:self.enemies,9:live}
        pending = []
        for j in range(4):
            k = (j+self.tick)%4
            a,i = self.agents[k],int(actions[k])
            a.update(action=None,decision=None)
            if a["alive"]:
                options = nearby(a,targets[i],1) if i in targets else []
                pending.append((a,i,options[0] if options else None))
        for a,i,b in pending:
            reason = self._resolve(a,i,b)
            a.update(action=i,decision=dict(observedTick=self.tick,reason=reason,neural=None,
                                            resolution="no_effect" if reason else "applied"))
        for e in self.enemies:
            options = nearby(e,[a for a in live if a["alive"]],WIDTH+HEIGHT)
            if not options:
                break
            b = options[0]
            if distance(e,b)<=1:
                self._damage(e,b,2+self.wave)
            else:
                axis = "x" if b["x"]!=e["x"] else "y"
                e[axis] += 1 if b[axis]>e[axis] else -1
        for a in live:
            if a["alive"]:
                a["hunger"] = min(100,a["hunger"]+1)
                if a["hunger"]==100:
                    self._damage(None,a,1)
        self.tick += 1
        count = sum(a["alive"] for a in self.agents)
        self.all_alive_steps += int(count==4)
        if count and self.tick%30==10:
            self._spawn()
        if count and self.tick%30==0:
            self.waves += 1
            for e in self.enemies:
                self._event("retreat",e)
            self.enemies.clear()
            self._event("wave_end",wave=self.waves)
        self.done = not count or self.tick==MAX_STEPS
        if self.done:
            self._event("end",**self.metrics())

    def metrics(self):
        n = sum(a["alive"] for a in self.agents)
        return dict(steps=self.tick,end_reason="extinction" if not n else "horizon" if self.done else None,
                    won=self.waves==10 and n==4,waves_cleared=self.waves,wave_fraction=min(29,self.tick-30*self.waves)/30,
                    all_alive_steps=self.all_alive_steps,alive_end=n,
                    final_hp_normalized=[a["hp"]/100 for a in self.agents])

    def snapshot(self):
        return deepcopy(dict(tick=self.tick,wave=self.wave,phase=self.phase,wavesCompleted=self.waves,
                             done=self.done,agents=self.agents,enemies=self.enemies,
                             resources=self.resources,events=self.events))


import { AGENTS } from "../constants.mjs";
import { loadSprites } from "./sprites.mjs";

const PAD = 2; // 2-tile decorative perimeter strictly OUTSIDE the playable [0..W-1, 0..H-1] grid

function hash2d(x, y, seed = 13) {
  let h = (x * 374761393 + y * 668265263 + seed * 1442695041) | 0;
  h = ((h ^ (h >> 13)) * 1274126177) | 0;
  return (h ^ (h >> 16)) >>> 0;
}

/**
 * Pixel-crisp 2D Canvas renderer for Unscripted survival world.
 * Supports live streaming frames, replay playback, dual synchronized comparison,
 * smooth interpolation, phase lighting, discrete particles, and pan/zoom/follow camera.
 */
export class WorldRenderer {
  constructor(canvas, { onSelectAgent = null, onManualCamera = null, settings = {} } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.onSelectAgent = onSelectAgent;
    this.onManualCamera = onManualCamera;
    this.settings = settings;

    this.assets = null;
    this.terrainCache = null;
    this.cacheKey = null;

    this.width = 15;
    this.height = 11;
    this.seedNum = 1;
    this.scenarioId = "base";

    this.frame = null;
    this.prevFrame = null;
    this.selectedAgent = 0;
    this.progress = 1;
    this.facing = [2, 2, 2, 2]; // 0:N 1:E 2:S 3:W
    this.attackBlend = 0; // 0 = preparation, 1 = attack

    this.camera = { zoom: settings.initialZoom || 1, x: 0, y: 0, follow: Boolean(settings.autoFollow) };
    this.hitAreas = [];
    this.drag = null;
    this.particles = [];
    this.ambientMotes = Array.from({ length: 24 }, (_, i) => ({
      x: ((i * 73) % 100) / 100,
      y: ((i * 41) % 100) / 100,
      vx: 0.004 + (i % 5) * 0.0012,
      vy: 0.001 + (i % 3) * 0.0008,
      size: i % 3 === 0 ? 2 : 1,
    }));

    this._bindEvents();
    this._rafDraw = null;
    this.ro = new ResizeObserver(() => {
      if (this._rafDraw) return;
      this._rafDraw = requestAnimationFrame(() => {
        this._rafDraw = null;
        this.draw();
      });
    });
    this.ro.observe(canvas.parentElement || canvas);

    loadSprites()
      .then((assets) => {
        this.assets = assets;
        this._rebuildTerrain();
        this.draw();
      })
      .catch(() => {});
  }

  updateSettings(settings) {
    this.settings = settings;
    this.draw();
  }

  setArena({ width = 15, height = 11, seed = "1", scenarioId = "base" }) {
    const seedNum = Number.parseInt(String(seed).slice(-8), 10) || 1;
    if (this.width !== width || this.height !== height || this.seedNum !== seedNum || this.scenarioId !== scenarioId) {
      this.width = width;
      this.height = height;
      this.seedNum = seedNum;
      this.scenarioId = scenarioId;
      this._rebuildTerrain();
    }
  }

  setFrame(frame, prevFrame = null, progress = 1) {
    if (frame && this.frame && frame.tick !== this.frame.tick) {
      this._updateFacing(this.frame, frame);
      this._spawnFrameEffects(frame);
    } else if (frame && prevFrame) {
      this._updateFacing(prevFrame, frame);
    }
    this.prevFrame = prevFrame;
    this.frame = frame;
    this.progress = Math.max(0, Math.min(1, progress));
    const targetBlend = frame?.phase === "attack" ? 1 : 0;
    this.attackBlend += (targetBlend - this.attackBlend) * (this.settings.reducedMotion ? 1 : 0.25);
    this.draw();
  }

  selectAgent(id) {
    this.selectedAgent = id;
    this.draw();
  }

  setFollow(enabled) {
    this.camera.follow = Boolean(enabled);
    this.draw();
  }

  fit() {
    this.camera.zoom = 1;
    this.camera.x = 0;
    this.camera.y = 0;
    this.camera.follow = false;
    this.onManualCamera?.();
    this.draw();
  }

  zoomBy(factor, anchor = null) {
    const w = this.canvas.clientWidth || 1;
    const h = this.canvas.clientHeight || 1;
    const pt = anchor || { x: w / 2, y: h / 2 };
    const next = Math.max(0.65, Math.min(3.5, this.camera.zoom * factor));
    const ratio = next / this.camera.zoom;
    if (!this.camera.follow) {
      this.camera.x = (w / 2 + this.camera.x - pt.x) * ratio + pt.x - w / 2;
      this.camera.y = (h / 2 + this.camera.y - pt.y) * ratio + pt.y - h / 2;
    }
    this.camera.zoom = next;
    this.draw();
  }

  _updateFacing(prev, cur) {
    if (!prev?.agents || !cur?.agents) return;
    for (let i = 0; i < cur.agents.length; i++) {
      const a = cur.agents[i];
      const p = prev.agents[i];
      if (!a || !p || a.x == null || p.x == null) continue;
      if (a.x > p.x) this.facing[i] = 1;
      else if (a.x < p.x) this.facing[i] = 3;
      else if (a.y < p.y) this.facing[i] = 0;
      else if (a.y > p.y) this.facing[i] = 2;
    }
  }

  _spawnFrameEffects(frame) {
    if (this.settings.effectsDensity === "off" || this.settings.reducedMotion) return;
    const T = this.assets?.tileSize || 32;
    const lookup = (ref) => {
      if (!ref) return null;
      const list = ref.type === "agent" ? frame.agents : ref.type === "enemy" ? frame.enemies : frame.resources;
      return list?.find((e) => e.id === ref.id) || null;
    };
    for (const ev of frame.events || []) {
      const to = lookup(ev.target);
      const from = lookup(ev.actor);
      if (ev.type === "damage" && to && to.x != null) {
        this.particles.push({
          kind: "text",
          x: (to.x + PAD + 0.5) * T,
          y: (to.y + PAD + 0.15) * T,
          text: `-${ev.payload?.amount ?? ""}`,
          color: "#f08575",
          life: 1,
        });
      } else if (ev.type === "eat" && from && from.x != null) {
        this.particles.push({
          kind: "text",
          x: (from.x + PAD + 0.5) * T,
          y: (from.y + PAD + 0.15) * T,
          text: "+15 HP",
          color: "#8ce0a8",
          life: 1,
        });
      } else if (ev.type === "give" && from && to && from.x != null && to.x != null) {
        this.particles.push({
          kind: "arc",
          x0: (from.x + PAD + 0.5) * T,
          y0: (from.y + PAD + 0.4) * T,
          x1: (to.x + PAD + 0.5) * T,
          y1: (to.y + PAD + 0.4) * T,
          color: "#f2c683",
          life: 1,
        });
      }
    }
    if (this.particles.length > 36) this.particles.splice(0, this.particles.length - 36);
  }

  _rebuildTerrain() {
    if (!this.assets) return;
    const T = this.assets.tileSize;
    const totalW = (this.width + PAD * 2) * T;
    const totalH = (this.height + PAD * 2) * T;
    const key = `${this.width}x${this.height}:${this.seedNum}:${this.scenarioId}`;
    if (this.cacheKey === key && this.terrainCache) return;
    this.cacheKey = key;

    const off = document.createElement("canvas");
    off.width = totalW;
    off.height = totalH;
    const c = off.getContext("2d");
    c.imageSmoothingEnabled = false;

    const terrainImg = this.assets.sheets.terrain.image;
    const perimImg = this.assets.sheets.perimeter.image;
    const midY = Math.floor(this.height / 2);
    const midX = Math.floor(this.width / 2);

    // 1. Decorative outer perimeter strictly outside [0..width-1, 0..height-1]
    for (let gy = -PAD; gy < this.height + PAD; gy++) {
      for (let gx = -PAD; gx < this.width + PAD; gx++) {
        const px = (gx + PAD) * T;
        const py = (gy + PAD) * T;
        const inside = gx >= 0 && gx < this.width && gy >= 0 && gy < this.height;
        if (!inside) {
          const h = hash2d(gx + 31, gy + 17, this.seedNum);
          const isOuter = gx < -1 || gx > this.width || gy < -1 || gy > this.height;
          const variant = isOuter ? 7 : h % 7;
          c.drawImage(perimImg, variant * T, 0, T, T, px, py, T, T);
        } else {
          // Walkable playable terrain (NO fake obstacles)
          const h = hash2d(gx, gy, this.seedNum);
          let variant = h % 4;
          if (Math.abs(gy - midY) === 0 || Math.abs(gx - midX) === 0) {
            variant = h % 3 === 0 ? 4 : 6; // worn gravel / dirt cross-path
          } else if (this.scenarioId === "sparse" && h % 5 === 0) {
            variant = 5; // cracked dry asphalt
          } else if (h % 9 === 0) {
            variant = 7;
          }
          c.drawImage(terrainImg, variant * T, 0, T, T, px, py, T, T);
        }
      }
    }

    // Subtle crisp boundary line around playable 15x11 arena
    c.strokeStyle = "rgba(212, 162, 89, 0.28)";
    c.lineWidth = 1;
    c.strokeRect(PAD * T + 0.5, PAD * T + 0.5, this.width * T - 1, this.height * T - 1);

    this.terrainCache = off;
  }

  _interp(cur, prev) {
    if (!prev || prev.x == null || cur.x == null || this.progress >= 1 || this.settings.reducedMotion) {
      return { x: cur.x, y: cur.y };
    }
    const dist = Math.abs(cur.x - prev.x) + Math.abs(cur.y - prev.y);
    if (dist !== 1) return { x: cur.x, y: cur.y };
    return {
      x: prev.x + (cur.x - prev.x) * this.progress,
      y: prev.y + (cur.y - prev.y) * this.progress,
    };
  }

  _survivorFrameName(agent, moved, dir) {
    if (!agent.alive) return "fallen";
    const applied = agent.decision?.resolution === "applied";
    if (applied) {
      if (agent.action === 5) return "gather";
      if (agent.action === 6) return "eat";
      if (agent.action === 7) return "rest";
      if (agent.action === 8) return "melee";
      if (agent.action === 9) return "give";
    }
    if (moved) {
      if (dir === 0) return "walk_n";
      if (dir === 1 || dir === 3) return "walk_e";
      return this.progress < 0.5 ? "walk_s0" : "walk_s1";
    }
    if (dir === 0) return "walk_n";
    if (dir === 1 || dir === 3) return "walk_e";
    return "idle";
  }

  draw() {
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    if (!w || !h) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (this.canvas.width !== Math.round(w * dpr) || this.canvas.height !== Math.round(h * dpr)) {
      this.canvas.width = Math.round(w * dpr);
      this.canvas.height = Math.round(h * dpr);
    }
    const ctx = this.ctx;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = false;
    this.hitAreas = [];

    ctx.fillStyle = "#090d0c";
    ctx.fillRect(0, 0, w, h);

    if (!this.assets || !this.terrainCache) {
      ctx.fillStyle = "#8a9b91";
      ctx.font = "14px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("Cargando escenario pixel art…", w / 2, h / 2);
      return;
    }

    const T = this.assets.tileSize;
    const sceneW = this.terrainCache.width;
    const sceneH = this.terrainCache.height;
    const baseScale = Math.min((w - 16) / sceneW, (h - 16) / sceneH);
    const scale = baseScale * this.camera.zoom;

    const frame = this.frame;
    const prev = this.prevFrame;

    // Camera follow
    if (this.camera.follow && frame?.agents?.[this.selectedAgent]) {
      const ag = frame.agents[this.selectedAgent];
      if (ag.x != null) {
        const pt = this._interp(ag, prev?.agents?.[this.selectedAgent]);
        this.camera.x = (sceneW / 2 - (pt.x + PAD + 0.5) * T) * scale;
        this.camera.y = (sceneH / 2 - (pt.y + PAD + 0.5) * T) * scale;
      }
    }

    const ox = (w - sceneW * scale) / 2 + this.camera.x;
    const oy = (h - sceneH * scale) / 2 + this.camera.y;

    ctx.save();
    ctx.translate(ox, oy);
    ctx.scale(scale, scale);

    // 1. Terrain + outer perimeter
    ctx.drawImage(this.terrainCache, 0, 0);

    if (frame) {
      // 2. Resources (3 quantity states)
      const resImg = this.assets.sheets.resources.image;
      for (const r of frame.resources || []) {
        const col = r.quantity >= 3 ? 0 : r.quantity === 2 ? 1 : 2;
        ctx.drawImage(resImg, col * T, 0, T, T, (r.x + PAD) * T, (r.y + PAD) * T, T, T);
      }

      // 3. Enemies
      const enemyImg = this.assets.sheets.enemies.image;
      const prevEnemies = new Map((prev?.enemies || []).map((e) => [e.id, e]));
      for (const e of frame.enemies || []) {
        const pe = prevEnemies.get(e.id);
        const pt = this._interp(e, pe);
        const flipW = pe && e.x < pe.x;
        const attacking = (frame.events || []).some((ev) => ev.type === "damage" && ev.actor?.type === "enemy" && ev.actor.id === e.id);
        const col = attacking ? 3 : this.progress < 0.5 ? 1 : 2;
        const dx = (pt.x + PAD) * T;
        const dy = (pt.y + PAD) * T;
        ctx.save();
        if (flipW) {
          ctx.translate(dx + T, dy);
          ctx.scale(-1, 1);
          ctx.drawImage(enemyImg, col * T, 0, T, T, 0, 0, T, T);
        } else {
          ctx.drawImage(enemyImg, col * T, 0, T, T, dx, dy, T, T);
        }
        ctx.restore();
        // Compact enemy HP bar if damaged
        const maxHp = e.maxHp || 20;
        if (e.hp < maxHp) {
          ctx.fillStyle = "rgba(10,14,13,0.8)";
          ctx.fillRect(dx + 6, dy + 1, 20, 3);
          ctx.fillStyle = "#c85648";
          ctx.fillRect(dx + 6, dy + 1, Math.max(2, (20 * e.hp) / maxHp), 3);
        }
      }

      // 4. Survivors (Alpha, Beta, Gamma, Delta)
      const survImg = this.assets.sheets.survivors.image;
      const ordered = [...(frame.agents || [])].sort((a, b) => (a.y ?? 0) - (b.y ?? 0));
      for (const ag of ordered) {
        if (ag.x == null || ag.y == null) continue;
        const pa = prev?.agents?.[ag.id];
        const pt = this._interp(ag, pa);
        const moved = Boolean(pa && (pa.x !== ag.x || pa.y !== ag.y));
        const dir = this.facing[ag.id] ?? 2;
        const frameName = this._survivorFrameName(ag, moved, dir);
        const col = this.assets.frameIndex[frameName] ?? 0;
        const dx = (pt.x + PAD) * T;
        const dy = (pt.y + PAD) * T;
        const accent = AGENTS[ag.id]?.accent || "#d4a259";

        // Warm subtle lantern halo during attack phase
        if (ag.alive && this.attackBlend > 0.15) {
          const g = ctx.createRadialGradient(dx + T / 2, dy + T / 2, 2, dx + T / 2, dy + T / 2, T * 1.45);
          g.addColorStop(0, `rgba(232, 188, 116, ${0.16 * this.attackBlend})`);
          g.addColorStop(1, "rgba(232, 188, 116, 0)");
          ctx.fillStyle = g;
          ctx.fillRect(dx - T, dy - T, T * 3, T * 3);
        }

        // Selection ring under selected survivor
        if (ag.id === this.selectedAgent) {
          ctx.strokeStyle = accent;
          ctx.lineWidth = 1.4;
          ctx.beginPath();
          ctx.ellipse(dx + T / 2, dy + T - 4, 11, 5, 0, 0, Math.PI * 2);
          ctx.stroke();
        }

        ctx.save();
        const flipWest = dir === 3 && (frameName === "walk_e" || frameName === "melee" || frameName === "give");
        if (flipWest) {
          ctx.translate(dx + T, dy);
          ctx.scale(-1, 1);
          ctx.drawImage(survImg, col * T, ag.id * T, T, T, 0, 0, T, T);
        } else {
          ctx.drawImage(survImg, col * T, ag.id * T, T, T, dx, dy, T, T);
        }
        ctx.restore();

        // Compact name badge + HP bar for selected or hurt agents
        ctx.fillStyle = "rgba(10, 14, 13, 0.82)";
        ctx.fillRect(dx + 2, dy - 7, 28, 7);
        ctx.fillStyle = accent;
        ctx.font = "700 6px monospace";
        ctx.textAlign = "center";
        ctx.fillText((ag.name || AGENTS[ag.id]?.name || "").slice(0, 5).toUpperCase(), dx + 16, dy - 1.5);

        if (ag.alive && (ag.hp < 100 || ag.id === this.selectedAgent)) {
          ctx.fillStyle = "rgba(10, 14, 13, 0.85)";
          ctx.fillRect(dx + 4, dy + T - 2, 24, 3);
          ctx.fillStyle = ag.hp > 45 ? "#68c488" : ag.hp > 20 ? "#d99b43" : "#c85648";
          ctx.fillRect(dx + 4, dy + T - 2, Math.max(1, (24 * ag.hp) / 100), 3);
        }

        this.hitAreas.push({
          id: ag.id,
          x: ox + dx * scale,
          y: oy + (dy - 8) * scale,
          w: T * scale,
          h: (T + 10) * scale,
        });
      }

      // 5. Discrete particles & floating numbers
      if (this.settings.effectsDensity !== "off") {
        for (let i = this.particles.length - 1; i >= 0; i--) {
          const p = this.particles[i];
          ctx.save();
          ctx.globalAlpha = Math.max(0, p.life);
          if (p.kind === "text" && this.settings.showFloatingNumbers) {
            ctx.font = "700 8px monospace";
            ctx.textAlign = "center";
            ctx.fillStyle = "#080b0a";
            ctx.fillText(p.text, p.x + 1, p.y - (1 - p.life) * 14 + 1);
            ctx.fillStyle = p.color;
            ctx.fillText(p.text, p.x, p.y - (1 - p.life) * 14);
          } else if (p.kind === "arc") {
            const t = 1 - p.life;
            const ax = p.x0 + (p.x1 - p.x0) * t;
            const ay = p.y0 + (p.y1 - p.y0) * t - Math.sin(t * Math.PI) * 10;
            ctx.fillStyle = p.color;
            ctx.fillRect(ax - 2, ay - 2, 4, 4);
          }
          ctx.restore();
          p.life -= 0.08;
          if (p.life <= 0) this.particles.splice(i, 1);
        }
      }
    }

    ctx.restore();

    // 6. Phase ambient lighting overlay + vignette (screen space)
    if (this.attackBlend > 0.02) {
      ctx.fillStyle = `rgba(14, 24, 34, ${0.24 * this.attackBlend})`;
      ctx.fillRect(0, 0, w, h);
    }
    const vig = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.34, w / 2, h / 2, Math.max(w, h) * 0.72);
    vig.addColorStop(0, "rgba(0,0,0,0)");
    vig.addColorStop(1, `rgba(5, 8, 7, ${0.38 + 0.24 * this.attackBlend})`);
    ctx.fillStyle = vig;
    ctx.fillRect(0, 0, w, h);

    // Subtle drifting ash motes
    if (this.settings.effectsDensity === "normal" && !this.settings.reducedMotion) {
      ctx.fillStyle = "rgba(218, 224, 214, 0.14)";
      for (const m of this.ambientMotes) {
        m.x = (m.x + m.vx * 0.25) % 1;
        m.y = (m.y + m.vy * 0.25) % 1;
        ctx.fillRect(m.x * w, m.y * h, m.size, m.size);
      }
    }
  }

  _pointer(ev) {
    const rect = this.canvas.getBoundingClientRect();
    return { x: ev.clientX - rect.left, y: ev.clientY - rect.top };
  }

  _bindEvents() {
    this.canvas.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0 || this.drag) return;
      const pt = this._pointer(ev);
      this.drag = { id: ev.pointerId, pt, cx: this.camera.x, cy: this.camera.y, moved: false };
      this.canvas.setPointerCapture(ev.pointerId);
    });
    this.canvas.addEventListener("pointermove", (ev) => {
      if (!this.drag || this.drag.id !== ev.pointerId) return;
      const pt = this._pointer(ev);
      const dx = pt.x - this.drag.pt.x;
      const dy = pt.y - this.drag.pt.y;
      if (!this.drag.moved && Math.hypot(dx, dy) < 5) return;
      this.drag.moved = true;
      this.camera.follow = false;
      this.onManualCamera?.();
      this.canvas.classList.add("grabbing");
      this.camera.x = this.drag.cx + dx;
      this.camera.y = this.drag.cy + dy;
      this.draw();
    });
    const endDrag = (ev) => {
      if (!this.drag || this.drag.id !== ev.pointerId) return;
      if (!this.drag.moved && ev.type === "pointerup") {
        const pt = this._pointer(ev);
        const hit = [...this.hitAreas].reverse().find((a) => pt.x >= a.x && pt.x <= a.x + a.w && pt.y >= a.y && pt.y <= a.y + a.h);
        if (hit) this.onSelectAgent?.(hit.id);
      }
      this.drag = null;
      this.canvas.classList.remove("grabbing");
    };
    this.canvas.addEventListener("pointerup", endDrag);
    this.canvas.addEventListener("pointercancel", endDrag);
    this.canvas.addEventListener("wheel", (ev) => {
      ev.preventDefault();
      this.zoomBy(ev.deltaY < 0 ? 1.12 : 1 / 1.12, this._pointer(ev));
    }, { passive: false });
  }

  destroy() {
    this.ro.disconnect();
  }
}

const TILE = 24;
export const COLORS = ["#7ad9cc", "#f2bc6f", "#ccb1ef", "#bbd980"];

function buffer(width, height) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  return canvas.getContext("2d");
}

function box(ctx, color, x, y, w, h) {
  ctx.fillStyle = color;
  ctx.fillRect(x, y, w, h);
}

function polygon(ctx, color, points) {
  ctx.fillStyle = color;
  ctx.beginPath();
  points.forEach(([x, y], i) => i ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  ctx.closePath();
  ctx.fill();
}

function person(color, direction, stride, pose) {
  const ctx = buffer(TILE, TILE);
  box(ctx, "#111b18", 5, 20, 14, 3);
  if (pose === "down") {
    box(ctx, "#111b18", 3, 14, 18, 7);
    box(ctx, "#546155", 8, 15, 11, 5);
    box(ctx, "#9b9577", 4, 15, 4, 4);
    box(ctx, color, 12, 16, 5, 2);
    return ctx.canvas;
  }
  ctx.translate(direction === "west" ? 24 : 0, 0);
  if (direction === "west") ctx.scale(-1, 1);
  const nod = stride === 2 || stride === 4 ? -1 : 0;
  box(ctx, "#18211d", 5, 11 + nod, 14, 10);
  box(ctx, "#202923", 7, 17, 4, 5 - (stride === 1 ? 2 : 0));
  box(ctx, "#202923", 13, 17, 4, 5 - (stride === 3 ? 2 : 0));
  box(ctx, "#6a7660", 8, 12 + nod, 8, 6);
  box(ctx, "#454f40", 7, 11 + nod, 10, 4);
  box(ctx, color, direction === "north" ? 8 : 9, 13 + nod, direction === "north" ? 7 : 6, 2);
  box(ctx, "#1c251e", 8, 4 + nod, 9, 8);
  box(ctx, "#bdb18a", 9, 5 + nod, 7, 5);
  box(ctx, "#e5d4a0", 10, 5 + nod, 5, 2);
  if (direction !== "north") box(ctx, "#293630", direction === "south" ? 9 : 13, 9 + nod, direction === "south" ? 7 : 4, 2);
  if (direction === "north") box(ctx, "#384538", 9, 9 + nod, 7, 2);
  if (pose === "act") box(ctx, "#b6a883", 17, 12, 4, 3);
  return ctx.canvas;
}

function wolf(stance) {
  const ctx = buffer(TILE, TILE);
  polygon(ctx, "#131b17", [[1,17],[6,14],[18,14],[24,18],[21,21],[4,21]]);
  polygon(ctx, "#5c3a32", [[2,12],[6,8],[12,7],[16,9],[19,5],[21,7],[23,12],[21,16],[13,17],[9,15],[3,15]]);
  polygon(ctx, "#ac6650", [[4,11],[7,9],[12,8],[17,11],[19,8],[21,9],[22,12],[18,14],[13,13],[9,14]]);
  box(ctx, "#302822", 6 + stance, 14, 3, 5);
  box(ctx, "#302822", 15 - stance, 15, 3, 4);
  box(ctx, "#f5cf94", 20, 10, 1, 1);
  return ctx.canvas;
}

function berries() {
  const ctx = buffer(TILE, TILE);
  polygon(ctx, "#15221d", [[4,16],[6,11],[11,8],[17,10],[21,15],[18,20],[8,20]]);
  polygon(ctx, "#62794a", [[5,16],[7,12],[11,12],[10,9],[14,10],[17,12],[19,11],[19,16],[15,18],[8,18]]);
  box(ctx, "#a0a667", 8, 13, 3, 2);
  for (const [x, y] of [[11,11],[16,13],[13,16]]) {
    box(ctx, "#c8aa79", x, y, 2, 2);
    box(ctx, "#f5d6a0", x, y, 1, 1);
  }
  return ctx.canvas;
}

function soil(index) {
  const ctx = buffer(TILE, TILE);
  box(ctx, ["#25312a", "#29342d", "#26332d", "#2d3831"][index], 0, 0, TILE, TILE);
  for (let i = 0; i < 17; i++) {
    const x = (7 * i + index * 6) % TILE;
    const y = (11 * i + index * 3 + Math.floor(i / 5)) % TILE;
    box(ctx, i % 4 === 0 ? "#41453a" : "#334039", x, y, 1 + (i % 3 === 0), 1);
  }
  if (index === 2) {
    polygon(ctx, "#39453e", [[4,15],[6,12],[10,12],[12,14],[10,16],[5,16]]);
    box(ctx, "#4a554b", 6, 12, 4, 1);
  }
  if (index === 3) {
    box(ctx, "#465043", 14, 3, 1, 3);
    box(ctx, "#3b493d", 16, 4, 1, 2);
  }
  return ctx.canvas;
}

const directions = ["north", "east", "south", "west"];
function art() {
  const sprites = COLORS.map(color => ({
    fallen: person(color, "south", 0, "down"),
    walks: directions.map(direction => Array.from({ length: 5 }, (_, stride) => person(color, direction, stride, ""))),
    acts: directions.map(direction => person(color, direction, 0, "act"))
  }));
  return {
    sprites,
    wolves: [wolf(0), wolf(1)],
    food: berries(),
    soil: Array.from({ length: 4 }, (_, index) => soil(index))
  };
}

function facing(previous, current, fallback) {
  if (!previous || current.x === null || previous.x === null) return fallback;
  if (current.x > previous.x) return 1;
  if (current.x < previous.x) return 3;
  if (current.y < previous.y) return 0;
  if (current.y > previous.y) return 2;
  return fallback;
}

function makeScene(trace, tiles) {
  const ctx = buffer(trace.width * TILE, trace.height * TILE);
  for (let y = 0; y < trace.height; y++) {
    for (let x = 0; x < trace.width; x++) {
      const index = ((x * 19) ^ (y * 37) ^ (x * y * 3)) & 3;
      ctx.drawImage(tiles[index], x * TILE, y * TILE);
      box(ctx, "#1f2c26", x * TILE, y * TILE, 1, 1);
    }
  }
  return ctx.canvas;
}

function positioned(entity, previous, progress) {
  if (!previous || previous.x === null || Math.abs(entity.x - previous.x) + Math.abs(entity.y - previous.y) !== 1) return entity;
  return {
    x: previous.x + (entity.x - previous.x) * progress,
    y: previous.y + (entity.y - previous.y) * progress
  };
}

function drawEmpty(ctx, width, height) {
  box(ctx, "#101915", 0, 0, width, height);
  ctx.strokeStyle = "#304038";
  ctx.lineWidth = 1;
  for (const [offset, scale, rings] of [[.06, 1, 15], [.94, -.69, 13]]) {
    for (let ring = 1; ring <= rings; ring++) {
      const radius = ring * 14;
      ctx.beginPath();
      for (let angle = 0; angle <= 6.29; angle += .08) {
        const profile = 1 + .16 * Math.cos(angle * 3) + .09 * Math.sin(angle * 5 + ring * .15);
        const x = width * offset + Math.cos(angle) * radius * profile * scale;
        const y = height * (scale > 0 ? .8 : .18) + Math.sin(angle) * radius * profile;
        if (angle === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      ctx.closePath();
      ctx.stroke();
    }
  }
}

export function mapView(canvas, onSelect, onManual) {
  const ctx = canvas.getContext("2d");
  const sprites = art();
  const camera = { zoom: 1, x: 0, y: 0, follow: false };
  let trace, scene, bearings, frameIndex = 0, selected = 0, progress = 1, animate = false;
  let transform, hitAreas = [], drag;
  const observer = new ResizeObserver(draw);
  observer.observe(canvas);

  function fit() {
    Object.assign(camera, { zoom: 1, x: 0, y: 0, follow: false });
    onManual();
    draw();
  }

  function draw() {
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (canvas.width !== Math.round(width * dpr) || canvas.height !== Math.round(height * dpr)) {
      canvas.width = Math.round(width * dpr);
      canvas.height = Math.round(height * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.imageSmoothingEnabled = false;
    hitAreas = [];
    if (!trace) {
      drawEmpty(ctx, width, height);
      return;
    }
    const frame = trace.frames[frameIndex];
    const previous = progress < 1 ? trace.frames[frameIndex - 1] : null;
    const scale = Math.min((width - 20) / scene.width, (height - 20) / scene.height) * camera.zoom;
    const positions = frame.agents.map((agent, id) => agent.x === null ? null : positioned(agent, previous?.agents[id], progress));
    const followed = positions[selected] ?? trace.frames[frameIndex].agents[selected];
    if (camera.follow && followed.x !== null) {
      camera.x = (scene.width / 2 - (followed.x + .5) * TILE) * scale;
      camera.y = (scene.height / 2 - (followed.y + .5) * TILE) * scale;
    }
    const x = (width - scene.width * scale) / 2 + camera.x;
    const y = (height - scene.height * scale) / 2 + camera.y;
    transform = { x, y, scale };
    box(ctx, "#101714", 0, 0, width, height);
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    ctx.drawImage(scene, 0, 0);
    for (const resource of frame.resources) ctx.drawImage(sprites.food, resource.x * TILE, resource.y * TILE);
    const oldEnemies = new Map(previous?.enemies.map(enemy => [enemy.id, enemy]));
    for (const enemy of frame.enemies) {
      const point = positioned(enemy, oldEnemies.get(enemy.id), progress);
      ctx.drawImage(sprites.wolves[point === enemy || progress >= .5 ? 0 : 1], point.x * TILE, point.y * TILE);
    }
    const ordered = frame.agents.filter(agent => positions[agent.id]).sort((a, b) => Number(a.id === selected) - Number(b.id === selected));
    for (const agent of ordered) {
      const point = positions[agent.id];
      const left = point.x * TILE;
      const top = point.y * TILE;
      const stand = sprites.sprites[agent.id];
      const direction = bearings[frameIndex][agent.id];
      const acted = animate && progress < .72 && agent.decision?.resolution === "applied" && agent.action > 4;
      const stride = point === agent || progress >= 1 ? 0 : Math.min(4, 1 + Math.floor(progress * 4));
      ctx.drawImage(!agent.alive ? stand.fallen : acted ? stand.acts[direction] : stand.walks[direction][stride], left, top);
      if (agent.id === selected) {
        ctx.strokeStyle = COLORS[agent.id];
        ctx.lineWidth = .7;
        ctx.strokeRect(left + 1, top + 1, TILE - 2, TILE - 2);
      }
      box(ctx, "#151f1b", left + 6, top - 4, 12, 8);
      ctx.fillStyle = COLORS[agent.id];
      ctx.textAlign = "center";
      ctx.font = "700 6px monospace";
      ctx.fillText("P" + (agent.id + 1), left + 12, top + 2.2);
      for (let bar = 0; bar <= agent.id; bar++) box(ctx, COLORS[agent.id], left + 8 + bar * 2, top + 4, 1, 1.5);
      hitAreas.push({ id: agent.id, x: x + left * scale, y: y + (top - 4) * scale, width: TILE * scale, height: (TILE + 4) * scale });
    }
    if (animate && progress < 1) drawEffects(frame, previous);
    ctx.restore();
  }

  function drawEffects(frame, previous) {
    function lookup(ref) {
      if (!ref) return null;
      const key = { agent: "agents", enemy: "enemies", resource: "resources" }[ref.type];
      const target = frame[key].find(entity => entity.id === ref.id) ?? previous?.[key].find(entity => entity.id === ref.id);
      return target?.x === null ? null : target;
    }
    ctx.save();
    ctx.globalAlpha = 1 - progress;
    for (const event of frame.events) {
      const to = lookup(event.target);
      if (!to) continue;
      const endX = (to.x + .5) * TILE;
      const endY = (to.y + .5) * TILE;
      if (event.type === "damage") {
        box(ctx, "#f18462", endX - 5, endY - 1, 10, 2);
        box(ctx, "#f18462", endX - 1, endY - 5, 2, 10);
      }
      if (event.type === "give" || event.type === "gather") {
        const actor = lookup(event.actor);
        if (!actor) continue;
        const from = event.type === "give" ? actor : to;
        const dest = event.type === "give" ? to : actor;
        const x = (from.x + .5 + (dest.x - from.x) * progress) * TILE;
        const y = (from.y + .5 + (dest.y - from.y) * progress) * TILE;
        box(ctx, "#f5d18d", x - 1, y - 3, 3, 3);
      }
    }
    ctx.restore();
  }

  function zoom(factor, point = { x: canvas.clientWidth / 2, y: canvas.clientHeight / 2 }) {
    if (!trace || !transform) return;
    const next = Math.max(.65, Math.min(4, camera.zoom * factor));
    const ratio = next / camera.zoom;
    if (!camera.follow) {
      camera.x = (canvas.clientWidth / 2 + camera.x - point.x) * ratio + point.x - canvas.clientWidth / 2;
      camera.y = (canvas.clientHeight / 2 + camera.y - point.y) * ratio + point.y - canvas.clientHeight / 2;
    }
    camera.zoom = next;
    draw();
  }

  function pointer(event) {
    const rect = canvas.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  canvas.addEventListener("pointerdown", event => {
    if (!trace || event.button !== 0 || drag) return;
    const point = pointer(event);
    drag = { id: event.pointerId, point, x: camera.x, y: camera.y, moved: false };
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", event => {
    if (drag?.id !== event.pointerId) return;
    const point = pointer(event);
    const dx = point.x - drag.point.x;
    const dy = point.y - drag.point.y;
    if (!drag.moved && Math.hypot(dx, dy) < 5) return;
    drag.moved = true;
    camera.follow = false;
    onManual();
    canvas.classList.add("grabbing");
    camera.x = drag.x + dx;
    camera.y = drag.y + dy;
    draw();
  });
  function release(event) {
    if (drag?.id !== event.pointerId) return;
    if (!drag.moved && event.type === "pointerup") {
      const point = pointer(event);
      const hit = hitAreas.slice().reverse().find(area => point.x >= area.x && point.x <= area.x + area.width
        && point.y >= area.y && point.y <= area.y + area.height);
      if (hit) onSelect(hit.id);
    }
    drag = null;
    canvas.classList.remove("grabbing");
  }
  canvas.addEventListener("pointerup", release);
  canvas.addEventListener("pointercancel", release);
  canvas.addEventListener("lostpointercapture", release);
  canvas.addEventListener("wheel", event => {
    if (!trace) return;
    event.preventDefault();
    zoom(event.deltaY < 0 ? 1.12 : 1 / 1.12, pointer(event));
  }, { passive: false });

  draw();
  return {
    load(data) {
      trace = data;
      frameIndex = 0;
      progress = 1;
      drag = null;
      canvas.classList.remove("grabbing");
      canvas.classList.toggle("ready", Boolean(data));
      if (data) {
        scene = makeScene(data, sprites.soil);
        bearings = [];
        data.frames.forEach((frame, i) => {
          bearings.push(frame.agents.map((agent, id) => facing(data.frames[i - 1]?.agents[id], agent, bearings[i - 1]?.[id] ?? 2)));
        });
      }
      fit();
    },
    render(index, id, fraction = 1, animated = false) {
      frameIndex = index; selected = id; progress = fraction; animate = animated;
      draw();
    },
    fit, zoom,
    follow(enabled) { camera.follow = enabled; draw(); }
  };
}

import { loadSprites } from "./sprites.mjs";

/**
 * Atmospheric live pixel-art backdrop for the Main Menu.
 * Purely ambient survival scene using the local terrain, perimeter, resource, and survivor sheets.
 */
export function mountMenuBackdrop(canvas, reducedMotion = false) {
  const ctx = canvas.getContext("2d");
  let raf = null;
  let running = true;
  let assets = null;
  const embers = Array.from({ length: 42 }, (_, i) => ({
    x: ((i * 67) % 100) / 100,
    y: ((i * 29) % 100) / 100,
    speed: 0.00018 + (i % 6) * 0.00008,
    drift: ((i % 7) - 3) * 0.00004,
    size: i % 4 === 0 ? 3 : 2,
    warm: i % 3 === 0,
  }));

  loadSprites().then((loaded) => {
    assets = loaded;
    draw(performance.now());
  }).catch(() => {});

  function draw(now) {
    if (!running) return;
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (w && h) {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
        canvas.width = Math.round(w * dpr);
        canvas.height = Math.round(h * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.imageSmoothingEnabled = false;
      ctx.fillStyle = "#0a0f0d";
      ctx.fillRect(0, 0, w, h);

      if (assets) {
        const T = assets.tileSize;
        const scale = 2.4;
        const step = T * scale;
        const cols = Math.ceil(w / step) + 3;
        const rows = Math.ceil(h / step) + 3;
        const panX = reducedMotion ? 0 : Math.sin(now * 0.00014) * 24;
        const panY = reducedMotion ? 0 : Math.cos(now * 0.00011) * 14;

        const terrain = assets.sheets.terrain.image;
        const perim = assets.sheets.perimeter.image;
        const res = assets.sheets.resources.image;
        const surv = assets.sheets.survivors.image;

        for (let gy = -1; gy < rows; gy++) {
          for (let gx = -1; gx < cols; gx++) {
            const x = gx * step + panX;
            const y = gy * step + panY;
            const hash = Math.abs((gx * 37) ^ (gy * 91)) % 8;
            const isEdge = gy <= 0 || gy >= rows - 2 || gx >= cols - 2;
            ctx.drawImage(isEdge ? perim : terrain, hash * T, 0, T, T, x, y, step, step);
          }
        }

        // Subtle camp clearing on the right side of the menu
        const campX = Math.round(w * 0.68) + panX;
        const campY = Math.round(h * 0.52) + panY;

        // Warm campfire glow
        const pulse = reducedMotion ? 1 : 0.92 + Math.sin(now * 0.004) * 0.08;
        const glow = ctx.createRadialGradient(campX, campY, 6, campX, campY, 175 * pulse);
        glow.addColorStop(0, "rgba(232, 168, 84, 0.32)");
        glow.addColorStop(0.5, "rgba(180, 108, 48, 0.11)");
        glow.addColorStop(1, "rgba(10, 15, 13, 0)");
        ctx.fillStyle = glow;
        ctx.fillRect(0, 0, w, h);

        // Campfire pixel core
        ctx.fillStyle = "#362720";
        ctx.fillRect(campX - 8, campY + 2, 16, 6);
        ctx.fillStyle = "#e6a952";
        ctx.fillRect(campX - 4, campY - 4, 8, 8);
        ctx.fillStyle = "#fff1c7";
        ctx.fillRect(campX - 2, campY - 2, 4, 4);

        // Resources & the four protagonists resting/watching around the clearing
        ctx.drawImage(res, 0, 0, T, T, campX + 95, campY - 78, step, step);
        ctx.drawImage(res, T, 0, T, T, campX - 110, campY + 64, step, step);

        const spots = [
          [0, -68, -42, 0],
          [1, 56, -34, 7],
          [2, -52, 44, 7],
          [3, 64, 48, 0],
        ];
        for (const [id, dx, dy, frameCol] of spots) {
          ctx.drawImage(surv, frameCol * T, id * T, T, T, campX + dx, campY + dy, step, step);
        }
      }

      // Drifting ash & warm embers
      for (const e of embers) {
        if (!reducedMotion) {
          e.y = (e.y - e.speed + 1) % 1;
          e.x = (e.x + e.drift + 1) % 1;
        }
        ctx.fillStyle = e.warm ? "rgba(232, 178, 102, 0.35)" : "rgba(204, 214, 208, 0.16)";
        ctx.fillRect(e.x * w, e.y * h, e.size, e.size);
      }
    }
    if (!reducedMotion) raf = requestAnimationFrame(draw);
  }

  if (!reducedMotion) raf = requestAnimationFrame(draw);
  else draw(0);

  return () => {
    running = false;
    if (raf) cancelAnimationFrame(raf);
  };
}

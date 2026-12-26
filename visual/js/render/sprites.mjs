/**
 * Loads local pixel-art spritesheets from /assets/manifest.json.
 * Zero remote requests.
 */

let cachePromise = null;

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.decoding = "async";
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(`No se pudo cargar el asset ${url}`));
    img.src = url;
  });
}

export function loadSprites() {
  if (cachePromise) return cachePromise;
  cachePromise = (async () => {
    const res = await fetch("/assets/manifest.json", { cache: "no-store" });
    if (!res.ok) throw new Error("No se encontró /assets/manifest.json");
    const manifest = await res.json();
    const sheets = {};
    await Promise.all(
      Object.entries(manifest.sheets).map(async ([key, meta]) => {
        sheets[key] = { ...meta, image: await loadImage(meta.url) };
      })
    );
    const frameIndex = {};
    manifest.sheets.survivors.frames.forEach((name, idx) => {
      frameIndex[name] = idx;
    });
    return { manifest, sheets, frameIndex, tileSize: manifest.tileSize || 32 };
  })();
  return cachePromise;
}

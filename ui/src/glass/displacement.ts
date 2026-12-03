/**
 * Refraction map for a rounded-rectangle slab of glass.
 *
 * The slab is flat in the middle and curves down to the edge over a bezel. Light
 * arriving straight down bends at the curved surface (Snell's law, n = 1.5), so a
 * pixel on the bezel shows what lies further in. The map stores that offset per
 * pixel in the red (x) and green (y) channels, centred on 128, for
 * feDisplacementMap. A second map holds the rim highlight.
 */

export type GlassShape = {
  width: number;
  height: number;
  radius: number;
  bezel: number;
  /** Refractive index of the glass. */
  ior?: number;
};

export type GlassMaps = {
  displacement: string;
  specular: string;
  /** feDisplacementMap scale, in px, for a full-strength offset. */
  scale: number;
};

const SAMPLES = 128;

/** Squircle profile: height of the surface at x in [0, 1] across the bezel. */
const surface = (x: number) => Math.pow(1 - Math.pow(1 - x, 4), 1 / 4);

/** Lateral offset across the bezel, 0 at the flat top, largest at the rim. Normalised to 1. */
function refractionProfile(ior: number): Float32Array {
  const profile = new Float32Array(SAMPLES);
  const h = 1e-3;
  let max = 0;
  for (let i = 0; i < SAMPLES; i += 1) {
    const x = Math.min(Math.max(i / (SAMPLES - 1), h), 1 - h);
    const slope = (surface(x + h) - surface(x - h)) / (2 * h);
    const incidence = Math.atan(slope);
    const refracted = Math.asin(Math.sin(incidence) / ior);
    const deviation = Math.tan(incidence - refracted) * surface(x);
    profile[i] = deviation;
    max = Math.max(max, deviation);
  }
  for (let i = 0; i < SAMPLES; i += 1) profile[i] /= max || 1;
  return profile;
}

/** Signed distance to a rounded rectangle centred at the origin, negative inside. */
function roundedRectSdf(px: number, py: number, hw: number, hh: number, r: number) {
  const qx = Math.abs(px) - (hw - r);
  const qy = Math.abs(py) - (hh - r);
  const outside = Math.hypot(Math.max(qx, 0), Math.max(qy, 0));
  return outside + Math.min(Math.max(qx, qy), 0) - r;
}

const cache = new Map<string, GlassMaps>();

export function glassMaps(shape: GlassShape): GlassMaps {
  const width = Math.max(2, Math.round(shape.width));
  const height = Math.max(2, Math.round(shape.height));
  const radius = Math.min(shape.radius, width / 2, height / 2);
  const bezel = Math.max(1, Math.min(shape.bezel, radius, width / 2, height / 2));
  const ior = shape.ior ?? 1.5;
  const key = `${width}x${height}r${radius}b${bezel}n${ior}`;
  const cached = cache.get(key);
  if (cached) return cached;

  const profile = refractionProfile(ior);
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  const specCanvas = document.createElement("canvas");
  specCanvas.width = width;
  specCanvas.height = height;
  const specContext = specCanvas.getContext("2d");
  if (!context || !specContext) return { displacement: "", specular: "", scale: 0 };

  const map = context.createImageData(width, height);
  const spec = specContext.createImageData(width, height);
  const hw = width / 2;
  const hh = height / 2;
  // Light from the upper left, as on Apple's materials.
  const lx = -0.6;
  const ly = -0.8;

  for (let y = 0; y < height; y += 1) {
    for (let x = 0; x < width; x += 1) {
      const px = x + 0.5 - hw;
      const py = y + 0.5 - hh;
      const d = -roundedRectSdf(px, py, hw, hh, radius);
      const i = (y * width + x) * 4;
      map.data[i + 3] = 255;
      if (d <= 0 || d >= bezel) {
        map.data[i] = 128;
        map.data[i + 1] = 128;
        continue;
      }
      // Outward normal from the SDF gradient.
      const e = 0.5;
      const gx = roundedRectSdf(px + e, py, hw, hh, radius) - roundedRectSdf(px - e, py, hw, hh, radius);
      const gy = roundedRectSdf(px, py + e, hw, hh, radius) - roundedRectSdf(px, py - e, hw, hh, radius);
      const length = Math.hypot(gx, gy) || 1;
      const nx = gx / length;
      const ny = gy / length;
      const t = d / bezel;
      const magnitude = profile[Math.min(SAMPLES - 1, Math.round(t * (SAMPLES - 1)))];
      // Sample inward: the rim shows content from further inside, stretched.
      map.data[i] = Math.round(128 - nx * magnitude * 127);
      map.data[i + 1] = Math.round(128 - ny * magnitude * 127);

      // Rim light: strongest on the thin outer edge facing the light, and its opposite.
      const facing = Math.abs(nx * lx + ny * ly);
      const rim = Math.pow(1 - t, 6) * (0.35 + 0.65 * facing);
      const alpha = Math.min(1, rim * 1.1);
      spec.data[i] = 255;
      spec.data[i + 1] = 255;
      spec.data[i + 2] = 255;
      spec.data[i + 3] = Math.round(alpha * 255);
    }
  }
  context.putImageData(map, 0, 0);
  specContext.putImageData(spec, 0, 0);
  const result = {
    displacement: canvas.toDataURL("image/png"),
    specular: specCanvas.toDataURL("image/png"),
    scale: bezel * 1.15,
  };
  cache.set(key, result);
  return result;
}

/** Refraction through backdrop-filter: url() only renders in Chromium. */
export function supportsRefraction(): boolean {
  if (typeof window === "undefined") return false;
  if (window.matchMedia?.("(prefers-reduced-transparency: reduce)").matches) return false;
  const brands = (navigator as Navigator & { userAgentData?: { brands: { brand: string }[] } }).userAgentData
    ?.brands;
  if (brands) return brands.some((b) => /Chromium|Google Chrome|Microsoft Edge/.test(b.brand));
  return /Chrome\//.test(navigator.userAgent) && !/Edg\/|OPR\//.test(navigator.userAgent);
}

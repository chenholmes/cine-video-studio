#!/usr/bin/env python3
"""Zero-credit Three.js (WebGL) cinematic 1080x1920 30fps 3D FX renderer via Playwright (Bloom glow sprites, particle streams, dynamic rings)."""

import argparse
import json
import os
import subprocess
import tempfile

W, H = 1080, 1920
FPS = 30

THREE_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #0a0f14; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
<script src="https://unpkg.com/three@0.160.0/build/three.min.js"></script>
</head>
<body>
<script>
const CFG = __CFG_JSON__;
const W = 1080, H = 1920;

function rgbHex(arr, fallback) {
  if (!Array.isArray(arr) || arr.length < 3) return fallback;
  return (arr[0] << 16) | (arr[1] << 8) | arr[2];
}
function easeInOut(p) {
  p = Math.max(0, Math.min(1, p));
  return 0.5 - 0.5 * Math.cos(Math.PI * p);
}
function makeGlowTexture(hexColor) {
  const c = document.createElement('canvas');
  c.width = 128; c.height = 128;
  const ctx = c.getContext('2d');
  const col = new THREE.Color(hexColor);
  const r = Math.round(col.r * 255), g = Math.round(col.g * 255), b = Math.round(col.b * 255);
  const grad = ctx.createRadialGradient(64, 64, 2, 64, 64, 64);
  grad.addColorStop(0.0, `rgba(255,250,235,1.0)`);
  grad.addColorStop(0.22, `rgba(${r},${g},${b},0.85)`);
  grad.addColorStop(0.55, `rgba(${r},${g},${b},0.22)`);
  grad.addColorStop(1.0, `rgba(${r},${g},${b},0.0)`);
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

const bgHex = rgbHex(CFG.palette.bg, 0x0b1218);
const fgHex = rgbHex(CFG.palette.fg, 0xf2ece0);
const accentHex = rgbHex(CFG.palette.accent, 0xe2ad58);
const mutedHex = rgbHex(CFG.palette.muted, 0x4b6a7c);

let renderer, scene, camera;
const state = {};

function initThree() {
  if (typeof THREE === 'undefined') {
    window.__FALLBACK_2D = true;
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    document.body.appendChild(c);
    state.ctx = c.getContext('2d');
    window.__READY = true;
    return;
  }

  renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(W, H, false);
  renderer.setPixelRatio(1);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.28;
  document.body.appendChild(renderer.domElement);

  scene = new THREE.Scene();
  scene.background = new THREE.Color(bgHex);
  scene.fog = new THREE.FogExp2(bgHex, 0.036);

  camera = new THREE.PerspectiveCamera(44, W / H, 0.1, 140);
  camera.position.set(0, 3.0, 11.2);

  scene.add(new THREE.AmbientLight(fgHex, 0.35));
  const key = new THREE.DirectionalLight(accentHex, 2.8);
  key.position.set(6, 11, 8);
  scene.add(key);
  const rim = new THREE.PointLight(0x66c4dc, 2.4, 35);
  rim.position.set(-7, 5, -6);
  scene.add(rim);
  const coreLight = new THREE.PointLight(accentHex, 3.6, 20);
  scene.add(coreLight);
  state.coreLight = coreLight;

  const glowTexGold = makeGlowTexture(accentHex);
  const glowTexCyan = makeGlowTexture(0x68cce0);
  const preset = CFG.preset || 'coordinate_3d';

  let seed = CFG.seed || 42;
  const rand = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

  // Ambient stardust field for all presets
  const starN = 1200;
  const starPos = new Float32Array(starN * 3);
  for (let i = 0; i < starN; i++) {
    starPos[i*3] = (rand() - 0.5) * 24;
    starPos[i*3+1] = (rand() - 0.5) * 22 + 2;
    starPos[i*3+2] = (rand() - 0.5) * 24;
  }
  const starGeo = new THREE.BufferGeometry();
  starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3));
  const starMat = new THREE.PointsMaterial({
    size: 0.18, map: glowTexCyan, transparent: true, opacity: 0.65,
    blending: THREE.AdditiveBlending, depthWrite: false
  });
  state.stars = new THREE.Points(starGeo, starMat);
  scene.add(state.stars);

  if (preset === 'coordinate_3d') {
    // Dynamic undulating wireframe grid plane (more cinematic than flat GridHelper)
    const planeGeo = new THREE.PlaneGeometry(20, 20, 32, 32);
    planeGeo.rotateX(-Math.PI / 2);
    const planeMat = new THREE.MeshBasicMaterial({
      color: 0x4ca6be, wireframe: true, transparent: true, opacity: 0.36
    });
    state.grid = new THREE.Mesh(planeGeo, planeMat);
    scene.add(state.grid);

    // Trapped opposing glowing cubes + tension laser line
    const boxGeo = new THREE.OctahedronGeometry(0.46, 0);
    const matA = new THREE.MeshStandardMaterial({ color: 0x489eb8, emissive: 0x26657a, emissiveIntensity: 0.9, roughness: 0.2, metalness: 0.7 });
    const matB = new THREE.MeshStandardMaterial({ color: 0xc2544a, emissive: 0x7c2620, emissiveIntensity: 0.9, roughness: 0.2, metalness: 0.7 });
    state.dotA = new THREE.Mesh(boxGeo, matA);
    state.dotB = new THREE.Mesh(boxGeo, matB);
    scene.add(state.dotA, state.dotB);

    const haloA = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexCyan, blending: THREE.AdditiveBlending, transparent: true, opacity: 0.7 }));
    haloA.scale.set(2.0, 2.0, 1);
    state.dotA.add(haloA);

    // Ascending luminous faceted crystal core + outer wireframe + additive bloom halo
    const orbGroup = new THREE.Group();
    const innerCore = new THREE.Mesh(
      new THREE.IcosahedronGeometry(0.62, 1),
      new THREE.MeshStandardMaterial({ color: accentHex, emissive: accentHex, emissiveIntensity: 1.35, roughness: 0.12, metalness: 0.85, flatShading: true })
    );
    const outerCage = new THREE.Mesh(
      new THREE.IcosahedronGeometry(0.92, 1),
      new THREE.MeshBasicMaterial({ color: fgHex, wireframe: true, transparent: true, opacity: 0.55 })
    );
    const bloomSprite = new THREE.Sprite(
      new THREE.SpriteMaterial({ map: glowTexGold, blending: THREE.AdditiveBlending, transparent: true, opacity: 0.92, depthWrite: false })
    );
    bloomSprite.scale.set(4.8, 4.8, 1);
    orbGroup.add(innerCore, outerCage, bloomSprite);
    scene.add(orbGroup);
    state.orb = orbGroup;
    state.outerCage = outerCage;
    state.bloomSprite = bloomSprite;

    // 3 multi-axis holographic orbital rings
    state.rings = [];
    const ringSpecs = [
      { r: 1.95, tube: 0.028, col: accentHex, tiltX: Math.PI / 2, tiltZ: 0.15 },
      { r: 2.75, tube: 0.020, col: 0x72d0e6, tiltX: Math.PI / 2.4, tiltZ: -0.35 },
      { r: 3.55, tube: 0.015, col: fgHex, tiltX: Math.PI / 1.75, tiltZ: 0.52 },
    ];
    for (const sp of ringSpecs) {
      const m = new THREE.Mesh(
        new THREE.TorusGeometry(sp.r, sp.tube, 16, 160),
        new THREE.MeshBasicMaterial({ color: sp.col, transparent: true, opacity: 0.0, blending: THREE.AdditiveBlending })
      );
      m.rotation.set(sp.tiltX, 0, sp.tiltZ);
      scene.add(m);
      state.rings.push(m);
    }

    // Vertical energy pillar beam + ascending spiral particle stream
    const beam = new THREE.Mesh(
      new THREE.CylinderGeometry(0.06, 0.24, 1, 24, 1, true),
      new THREE.MeshBasicMaterial({ color: accentHex, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, depthWrite: false })
    );
    scene.add(beam);
    state.beam = beam;

    const pN = 700;
    const pPos = new Float32Array(pN * 3);
    const pMeta = [];
    for (let i = 0; i < pN; i++) {
      const ang = rand() * Math.PI * 2;
      const rad = 0.4 + rand() * 3.2;
      const h0 = rand();
      pMeta.push({ ang, rad, h0, spd: 0.4 + rand() * 1.1 });
      pPos[i*3] = Math.cos(ang) * rad;
      pPos[i*3+1] = h0 * 5;
      pPos[i*3+2] = Math.sin(ang) * rad;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute('position', new THREE.BufferAttribute(pPos, 3));
    const pMat = new THREE.PointsMaterial({
      size: 0.22, map: glowTexGold, transparent: true, opacity: 0.85,
      blending: THREE.AdditiveBlending, depthWrite: false
    });
    state.stream = new THREE.Points(pGeo, pMat);
    state.pMeta = pMeta;
    scene.add(state.stream);

  } else if (preset === 'particle_cosmos') {
    const N = 3200;
    const pos = new Float32Array(N * 3);
    const startPos = new Float32Array(N * 3);
    const targetPos = new Float32Array(N * 3);
    for (let i = 0; i < N; i++) {
      const sx = (rand() - 0.5) * 14, sy = (rand() - 0.5) * 15, sz = (rand() - 0.5) * 12;
      startPos[i*3] = sx; startPos[i*3+1] = sy; startPos[i*3+2] = sz;
      pos[i*3] = sx; pos[i*3+1] = sy; pos[i*3+2] = sz;
      const ang = rand() * Math.PI * 2;
      const rad = 2.1 + (rand() - 0.5) * 0.95;
      targetPos[i*3] = Math.cos(ang) * rad;
      targetPos[i*3+1] = (rand() - 0.5) * 0.4 + 0.6;
      targetPos[i*3+2] = Math.sin(ang) * rad;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    state.points = new THREE.Points(geo, new THREE.PointsMaterial({
      size: 0.22, map: glowTexGold, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false
    }));
    state.startPos = startPos;
    state.targetPos = targetPos;
    scene.add(state.points);

  } else {
    const mono = new THREE.Mesh(
      new THREE.OctahedronGeometry(1.45, 0),
      new THREE.MeshStandardMaterial({ color: mutedHex, emissive: accentHex, emissiveIntensity: 0.25, roughness: 0.18, metalness: 0.82, flatShading: true })
    );
    mono.position.set(0, 1.4, 0);
    scene.add(mono);
    state.mono = mono;
    const planeGeo = new THREE.PlaneGeometry(20, 20, 48, 48);
    planeGeo.rotateX(-Math.PI / 2);
    state.wave = new THREE.Mesh(planeGeo, new THREE.MeshBasicMaterial({ color: accentHex, wireframe: true, transparent: true, opacity: 0.34, blending: THREE.AdditiveBlending }));
    state.wave.position.y = -1.6;
    scene.add(state.wave);
  }

  window.__READY = true;
}

window.renderAtProgress = function(p, tSec) {
  const e = easeInOut(p);
  if (window.__FALLBACK_2D) return;

  state.stars.rotation.y = tSec * 0.04;

  const preset = CFG.preset || 'coordinate_3d';
  if (preset === 'coordinate_3d') {
    // Dynamic sweeping cinematic camera: low angle rising into grand orbital reveal
    const angle = -0.55 + 1.35 * e;
    const rad = 11.4 - 2.1 * e;
    const camY = 1.8 + 3.6 * e;
    camera.position.set(Math.sin(angle) * rad, camY, Math.cos(angle) * rad);
    camera.lookAt(0, 0.6 + 2.2 * e, 0);

    // Undulating grid energy wave
    const gpos = state.grid.geometry.attributes.position;
    for (let i = 0; i < gpos.count; i++) {
      const gx = gpos.getX(i), gz = gpos.getZ(i);
      const d = Math.sqrt(gx*gx + gz*gz);
      gpos.setY(i, Math.sin(d * 0.75 - tSec * 2.1) * 0.22 * (1 - 0.35 * e));
    }
    gpos.needsUpdate = true;
    state.grid.rotation.y = 0.25 * e;

    const osc = Math.sin(tSec * 3.1) * 0.95 * (1 - 0.45 * e);
    state.dotA.position.set(-2.2 + osc, 0.45, 0);
    state.dotB.position.set(2.2 - osc, 0.45, 0);
    state.dotA.rotation.y = tSec * 1.4;
    state.dotB.rotation.y = -tSec * 1.4;

    const asc = easeInOut(Math.max(0, (p - 0.12) / 0.88));
    const orbY = 0.55 + 3.65 * asc;
    state.orb.position.set(0, orbY, 0);
    state.orb.rotation.y = tSec * 0.65;
    state.outerCage.rotation.x = -tSec * 0.45;
    const pulse = 4.6 + 0.75 * Math.sin(tSec * 3.2);
    state.bloomSprite.scale.set(pulse, pulse, 1);
    state.coreLight.position.set(0, orbY, 0);

    state.rings.forEach((rg, i) => {
      rg.position.y = orbY;
      rg.material.opacity = (0.78 - i * 0.16) * asc;
      rg.scale.setScalar(0.45 + 0.55 * asc);
      rg.rotation.z = tSec * (0.42 - i * 0.28) * (i % 2 === 0 ? 1 : -1);
      rg.rotation.y = tSec * 0.18 * (i + 1);
    });

    state.beam.scale.set(1, Math.max(0.05, orbY), 1);
    state.beam.position.y = orbY * 0.5;
    state.beam.material.opacity = 0.42 * asc;

    // Spiral ascending energy particles
    const spos = state.stream.geometry.attributes.position.array;
    for (let i = 0; i < state.pMeta.length; i++) {
      const m = state.pMeta[i];
      const hNorm = (m.h0 + tSec * 0.16 * m.spd) % 1.0;
      const curR = m.rad * (1.0 - 0.62 * hNorm) + 0.35;
      const curA = m.ang + tSec * m.spd * 0.9 + hNorm * 3.0;
      spos[i*3] = Math.cos(curA) * curR;
      spos[i*3+1] = hNorm * (orbY + 1.8);
      spos[i*3+2] = Math.sin(curA) * curR;
    }
    state.stream.geometry.attributes.position.needsUpdate = true;

  } else if (preset === 'particle_cosmos') {
    const pos = state.points.geometry.attributes.position.array;
    const s = state.startPos, t = state.targetPos;
    const N = pos.length / 3;
    for (let i = 0; i < N; i++) {
      const idx = i * 3;
      const swirl = (1 - e) * 0.65 * Math.sin(tSec * 1.8 + i * 0.05);
      pos[idx] = s[idx] * (1 - e) + t[idx] * e + swirl;
      pos[idx+1] = s[idx+1] * (1 - e) + t[idx+1] * e;
      pos[idx+2] = s[idx+2] * (1 - e) + t[idx+2] * e - swirl;
    }
    state.points.geometry.attributes.position.needsUpdate = true;
    state.points.rotation.y = tSec * 0.24;
    const ang = -0.35 + 0.95 * e;
    camera.position.set(Math.sin(ang) * 9.5, 2.2 + 2.0 * e, Math.cos(ang) * 9.5);
    camera.lookAt(0, 0.5, 0);
  } else {
    state.mono.rotation.y = tSec * 0.42;
    state.mono.position.y = 1.45 + Math.sin(tSec * 1.4) * 0.28;
    const wpos = state.wave.geometry.attributes.position;
    for (let i = 0; i < wpos.count; i++) {
      const x = wpos.getX(i), z = wpos.getZ(i);
      wpos.setY(i, Math.sin(Math.sqrt(x*x + z*z) * 1.1 - tSec * 2.5) * 0.38);
    }
    wpos.needsUpdate = true;
    camera.position.set(Math.sin(e * 0.85) * 8.4, 2.5 - 0.4 * e, Math.cos(e * 0.85) * 8.4);
    camera.lookAt(0, 0.8, 0);
  }

  renderer.render(scene, camera);
};

initThree();
</script>
</body>
</html>
"""


def find_browser_executable() -> str | None:
    for path in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if os.path.isfile(path):
            return path
    return None


def render_threejs_video(
    preset: str,
    duration: float,
    palette: dict,
    out_mp4: str,
    seed: int = 42,
):
    from playwright.sync_api import sync_playwright

    cfg = {"preset": preset, "palette": palette or {}, "seed": seed}
    html = THREE_HTML_TEMPLATE.replace("__CFG_JSON__", json.dumps(cfg, ensure_ascii=False))

    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html)
        html_path = tf.name

    n_frames = max(1, int(round(duration * FPS)))
    exe = find_browser_executable()

    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-f", "image2pipe", "-vcodec", "mjpeg",
            "-framerate", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            out_mp4,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        with sync_playwright() as p:
            launch_kwargs = {
                "headless": True,
                "args": [
                    "--use-gl=angle",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ],
            }
            if exe:
                launch_kwargs["executable_path"] = exe
            browser = p.chromium.launch(**launch_kwargs)
            page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            page.goto("file:///" + html_path.replace("\\", "/"), wait_until="networkidle", timeout=20000)
            page.wait_for_function("window.__READY === true", timeout=15000)

            for idx in range(n_frames):
                prog = idx / max(1, n_frames - 1)
                t_sec = idx / FPS
                page.evaluate("([pr, ts]) => window.renderAtProgress(pr, ts)", [prog, t_sec])
                jpg = page.screenshot(type="jpeg", quality=92)
                proc.stdin.write(jpg)

            browser.close()
    finally:
        if os.path.isfile(html_path):
            os.remove(html_path)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"Three.js ffmpeg encode failed: {out_mp4}")


def main():
    parser = argparse.ArgumentParser(description="Render a 1080x1920 30fps Three.js 3D cinematic FX clip")
    parser.add_argument("--preset", default="coordinate_3d", choices=["coordinate_3d", "particle_cosmos", "monolith_ripple"])
    parser.add_argument("--duration", type=float, default=12.0)
    parser.add_argument("--palette-json", default="{}")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    palette = json.loads(args.palette_json) if args.palette_json else {}
    render_threejs_video(args.preset, args.duration, palette, os.path.abspath(args.out), seed=args.seed)
    print(json.dumps({"ok": True, "engine": "threejs_3d", "preset": args.preset, "out": os.path.abspath(args.out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()

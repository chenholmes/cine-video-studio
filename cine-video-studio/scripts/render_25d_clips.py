#!/usr/bin/env python3
"""Zero-credit Level-3 smart local video renderer (Auto-routes across Blender 3D, Three.js 3D, 2.5D Keyframe Cinema, and 2D Procedural fallback)."""

import argparse
import importlib.util
import json
import math
import os
import random
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_blender_clip import find_blender_executable, render_blender_video
from render_threejs_clip import find_browser_executable, render_threejs_video

W, H = 1080, 1920
FPS = 30

DEFAULT_MOTIONS = ["zoom_in", "pan_right", "zoom_out", "drift_up", "pan_left", "breathe"]

BLENDER_KEYWORDS = (
    "体积光", "光柱", "丁达尔", "雕塑", "石碑", "拱门", "走廊",
    "镜面", "水面", "天平", "平衡", "失衡", "权衡", "圣殿", "装置", "大理石", "青铜",
)
THREEJS_KEYWORDS = (
    "坐标系", "维度", "升维", "跳出", "粒子", "混沌", "澄明", "沉淀",
    "熵", "矩阵", "几何", "莫比乌斯", "势能", "涟漪", "波纹", "赛博", "脉冲",
)
FIGURATIVE_KEYWORDS = (
    "背影", "侧影", "人物", "主角", "男子", "女子", "茶杯", "街道", "桥", "书房", "窗前", "人影",
)


def detect_local_3d_env() -> dict:
    blender_exe = find_blender_executable()
    has_playwright = bool(importlib.util.find_spec("playwright"))
    browser_exe = find_browser_executable()
    return {
        "blender_available": bool(blender_exe),
        "blender_path": blender_exe,
        "threejs_available": bool(has_playwright and browser_exe),
        "playwright_installed": has_playwright,
        "browser_path": browser_exe,
        "local_25d_available": True,
        "procedural_2d_available": True,
    }


def pick_blender_preset(text: str) -> str:
    if any(k in text for k in ("拱门", "走廊", "水面", "镜面", "深渊", "境界")):
        return "water_mirror_arch"
    if any(k in text for k in ("天平", "平衡", "失衡", "权衡", "博弈", "因果")):
        return "balance_scale_zen"
    return "volumetric_light_pillar"


def pick_threejs_preset(text: str) -> str:
    if any(k in text for k in ("粒子", "混沌", "澄明", "沉淀", "熵", "星云")):
        return "particle_cosmos"
    if any(k in text for k in ("涟漪", "波纹", "势能", "悬浮", "赛博", "脉冲")):
        return "monolith_ripple"
    return "coordinate_3d"


def choose_local_engine(seg: dict, style_lock: dict, has_keyframe: bool, env: dict) -> dict:
    """Auto-select the optimal zero-credit engine based on genre, style, shot need, and local environment."""
    req_mode = (seg.get("render_mode") or "auto").strip().lower()
    style_id = style_lock.get("style_id", "neo_ink")
    text = " ".join(
        str(seg.get(k, "") or "")
        for k in ("visual_need", "title", "motion_prompt", "narration", "concept_effect")
    )

    # 1. Explicit override requested in episode.json
    if req_mode == "blender_3d":
        if env["blender_available"]:
            preset = seg.get("blender_preset") or pick_blender_preset(text)
            return {"engine": "blender_3d", "preset": preset, "reason": "镜头显式指定 Blender 3D 物理光影渲染"}
        if env["threejs_available"]:
            return {"engine": "threejs_3d", "preset": pick_threejs_preset(text), "reason": "未检测到 Blender，自动降级为 Three.js 3D"}
    elif req_mode == "threejs_3d":
        if env["threejs_available"]:
            preset = seg.get("threejs_preset") or pick_threejs_preset(text)
            return {"engine": "threejs_3d", "preset": preset, "reason": "镜头显式指定 Three.js 3D 抽象动效"}
    elif req_mode == "local_25d" and has_keyframe:
        return {"engine": "local_25d", "preset": seg.get("camera_motion") or "auto", "reason": "镜头显式指定 2.5D 关键帧电影运镜"}
    elif req_mode == "procedural_concept":
        if env["threejs_available"]:
            return {"engine": "threejs_3d", "preset": pick_threejs_preset(text), "reason": "概念镜头自动升级至 Three.js 3D 渲染"}
        return {"engine": "procedural_concept", "preset": seg.get("concept_effect") or "coordinate_shift", "reason": "纯 Python 2D 概念动效兜底"}

    # 2. Automatic smart routing (尊重画风统一，防止古典/水墨/油画题材误切科幻风纯3D几何)
    has_figurative = any(k in text for k in FIGURATIVE_KEYWORDS)
    is_classical_art = style_id in ("neo_ink", "oil_chiaroscuro")

    if has_keyframe and (has_figurative or is_classical_art):
        return {"engine": "local_25d", "preset": seg.get("camera_motion") or "auto", "reason": "古典画风/具象叙事镜头，优先采用 2.5D 关键帧多层光效以保持全片画风与内容 100% 一致"}

    wants_blender = any(k in text for k in BLENDER_KEYWORDS) and not is_classical_art
    wants_threejs = any(k in text for k in THREEJS_KEYWORDS) and not is_classical_art

    if wants_blender and env["blender_available"]:
        preset = seg.get("blender_preset") or pick_blender_preset(text)
        return {"engine": "blender_3d", "preset": preset, "reason": "重材质/体积光/空间装置需求，自动选用 Blender EEVEE 电影级 3D 渲染"}

    if wants_threejs and env["threejs_available"]:
        preset = seg.get("threejs_preset") or pick_threejs_preset(text)
        return {"engine": "threejs_3d", "preset": preset, "reason": "抽象坐标系/粒子/势能几何机制，自动选用 Three.js WebGL 实时 3D"}

    if has_keyframe:
        return {"engine": "local_25d", "preset": seg.get("camera_motion") or "auto", "reason": "已有自定义风格关键帧，采用 2.5D 非线性缓动运镜 + 氛围动态层"}

    if env["threejs_available"]:
        return {"engine": "threejs_3d", "preset": pick_threejs_preset(text), "reason": "无关键帧原画，自动调用 Three.js 3D 生成抽象哲学镜头"}
    if env["blender_available"]:
        return {"engine": "blender_3d", "preset": pick_blender_preset(text), "reason": "无关键帧原画，自动调用 Blender 3D 生成光影装置镜头"}

    return {"engine": "procedural_concept", "preset": seg.get("concept_effect") or "coordinate_shift", "reason": "最终零依赖 2D 哲学动效兜底"}


def ease_in_out(p: float) -> float:
    p = max(0.0, min(1.0, p))
    return 0.5 - 0.5 * math.cos(math.pi * p)


def load_cover_image(path: str, scale_factor: float = 1.18) -> Image.Image:
    img = Image.open(path).convert("RGB")
    tw, th = int(round(W * scale_factor)), int(round(H * scale_factor))
    src_ratio = img.width / max(img.height, 1)
    dst_ratio = tw / th
    if src_ratio > dst_ratio:
        nh = th
        nw = int(round(nh * src_ratio))
    else:
        nw = tw
        nh = int(round(nw / src_ratio))
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - tw) // 2
    y0 = (nh - th) // 2
    return img.crop((x0, y0, x0 + tw, y0 + th))


def sample_camera_frame(canvas: Image.Image, progress: float, motion: str) -> Image.Image:
    cw, ch = canvas.size
    e = ease_in_out(progress)

    if motion == "zoom_in":
        zoom = 1.00 + 0.11 * e
        cx, cy = cw * 0.5, ch * (0.50 - 0.015 * e)
    elif motion == "zoom_out":
        zoom = 1.12 - 0.11 * e
        cx, cy = cw * 0.5, ch * (0.485 + 0.015 * e)
    elif motion == "pan_right":
        zoom = 1.07
        cx, cy = cw * (0.455 + 0.09 * e), ch * 0.50
    elif motion == "pan_left":
        zoom = 1.07
        cx, cy = cw * (0.545 - 0.09 * e), ch * 0.50
    elif motion == "drift_up":
        zoom = 1.07 + 0.03 * e
        cx, cy = cw * 0.50, ch * (0.545 - 0.09 * e)
    else:  # breathe
        zoom = 1.03 + 0.045 * math.sin(math.pi * progress)
        cx, cy = cw * 0.50, ch * (0.50 - 0.012 * math.sin(math.pi * progress))

    view_w = W / zoom
    view_h = H / zoom
    x0 = max(0.0, min(cw - view_w, cx - view_w * 0.5))
    y0 = max(0.0, min(ch - view_h, cy - view_h * 0.5))
    sx = view_w / W
    sy = view_h / H
    return canvas.transform(
        (W, H),
        Image.Transform.AFFINE,
        (sx, 0.0, x0, 0.0, sy, y0),
        resample=Image.Resampling.BILINEAR,
    )


def make_vignette_mask() -> np.ndarray:
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.5)
    ny = (yy - H * 0.5) / (H * 0.5)
    dist = np.sqrt(nx * nx * 0.85 + ny * ny * 0.85)
    vig = np.clip(1.0 - 0.28 * np.maximum(0.0, dist - 0.55) ** 1.6, 0.72, 1.0)
    return vig[:, :, None]


def build_particles(effect: str, seed: int = 42):
    rng = random.Random(seed)
    items = {"rain": [], "bokeh": [], "mist": []}
    if effect in ("rain_mist", "neon_rain"):
        for _ in range(95):
            items["rain"].append({
                "x": rng.uniform(0, W), "y": rng.uniform(0, H),
                "vx": rng.uniform(-75, -35), "vy": rng.uniform(650, 1080),
                "len": rng.uniform(28, 62), "alpha": rng.randint(36, 92),
                "w": 2 if rng.random() < 0.28 else 1,
            })
        for _ in range(36):
            items["bokeh"].append({
                "x": rng.uniform(0, W), "y": rng.uniform(0, H),
                "vx": rng.uniform(-18, 22), "vy": rng.uniform(-34, -10),
                "r": rng.uniform(3.0, 11.5), "phase": rng.uniform(0, 2 * math.pi),
                "alpha": rng.randint(24, 68),
            })
        for _ in range(7):
            items["mist"].append({
                "x": rng.uniform(-200, W + 200), "y": rng.uniform(H * 0.52, H * 0.92),
                "vx": rng.uniform(18, 42) * (1 if rng.random() < 0.5 else -1),
                "rx": rng.uniform(260, 480), "ry": rng.uniform(70, 130),
                "alpha": rng.randint(14, 28),
            })
    elif effect in ("warm_dust", "film_grain_dust", "soft_glow"):
        for _ in range(75):
            items["bokeh"].append({
                "x": rng.uniform(0, W), "y": rng.uniform(0, H),
                "vx": rng.uniform(-18, 24), "vy": rng.uniform(-32, -8),
                "r": rng.uniform(2.2, 12.0), "phase": rng.uniform(0, 2 * math.pi),
                "alpha": rng.randint(26, 86),
            })
    return items


def apply_overlay_effect(frame: Image.Image, effect: str, t_sec: float, particles: dict, vig: np.ndarray) -> Image.Image:
    if effect == "none":
        return frame
    arr = np.asarray(frame, dtype=np.float32)
    breath = 1.0 + 0.024 * math.sin(t_sec * 1.05)
    arr = np.clip(arr * (vig * breath), 0, 255).astype(np.uint8)
    out = Image.fromarray(arr, mode="RGB").convert("RGBA")
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)

    # 1. Sweeping cinematic volumetric Tyndall light rays from upper-left
    ray_col = (242, 206, 140) if effect != "neon_rain" else (110, 224, 248)
    for r_i in range(3):
        shift = 95 * math.sin(t_sec * 0.35 + r_i * 1.9)
        x_top = 120 + r_i * 290 + shift
        x_bot = x_top + 420
        r_alpha = int((14 + 10 * math.sin(t_sec * 0.8 + r_i * 2.1)))
        if r_alpha > 2:
            od.polygon(
                [(x_top - 45, 0), (x_top + 65, 0), (x_bot + 160, H * 0.85), (x_bot - 90, H * 0.85)],
                fill=(*ray_col, r_alpha),
            )

    # 2. Drifting layered mist bands near valley/ground
    for m in particles.get("mist", []):
        mx = ((m["x"] + m["vx"] * t_sec + 400) % (W + 800)) - 400
        my = m["y"] + 16 * math.sin(t_sec * 0.45 + m["rx"])
        od.ellipse(
            [mx - m["rx"], my - m["ry"], mx + m["rx"], my + m["ry"]],
            fill=(186, 204, 212, m["alpha"]),
        )

    # 3. Foreground/background glowing bokeh motes (depth parallax)
    bokeh_col = (246, 214, 152) if effect in ("rain_mist", "warm_dust") else (150, 232, 248)
    for p in particles.get("bokeh", []):
        px = (p["x"] + p["vx"] * t_sec + 18 * math.sin(t_sec * 0.7 + p["phase"])) % W
        py = (p["y"] + p["vy"] * t_sec) % H
        twinkle = 0.45 + 0.55 * math.sin(t_sec * 1.8 + p["phase"])
        a = int(p["alpha"] * twinkle)
        r = p["r"]
        # Soft outer glow + bright inner core
        od.ellipse([px - r * 1.8, py - r * 1.8, px + r * 1.8, py + r * 1.8], fill=(*bokeh_col, max(4, a // 3)))
        od.ellipse([px - r, py - r, px + r, py + r], fill=(255, 244, 218, a))

    # 4. Crisp diagonal rain streaks
    if effect in ("rain_mist", "neon_rain"):
        col_base = (212, 228, 236) if effect == "rain_mist" else (115, 228, 248)
        for p in particles.get("rain", []):
            px = (p["x"] + p["vx"] * t_sec) % W
            py = (p["y"] + p["vy"] * t_sec) % H
            od.line([(px, py), (px + p["vx"] * 0.04, py + p["len"])], fill=(*col_base, p["alpha"]), width=p["w"])

    return Image.alpha_composite(out, ov).convert("RGB")


def render_plan_a_clip(
    first_img_path: str,
    last_img_path: str | None,
    duration: float,
    motion: str,
    effect: str,
    out_mp4: str,
    seed: int,
):
    c1 = load_cover_image(first_img_path, scale_factor=1.18)
    c2 = load_cover_image(last_img_path, scale_factor=1.18) if (last_img_path and os.path.isfile(last_img_path)) else None
    vig = make_vignette_mask()
    particles = build_particles(effect, seed=seed)
    n_frames = max(1, int(round(duration * FPS)))

    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
            "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", out_mp4,
        ],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for idx in range(n_frames):
        p = idx / max(1, n_frames - 1)
        t_sec = idx / FPS
        f1 = sample_camera_frame(c1, p, motion)
        if c2 is not None and p > 0.42:
            blend = ease_in_out((p - 0.42) / 0.36)
            frame = sample_camera_frame(c2, p, motion) if blend >= 0.999 else Image.blend(f1, sample_camera_frame(c2, p, motion), blend)
        else:
            frame = f1
        proc.stdin.write(apply_overlay_effect(frame, effect, t_sec, particles, vig).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"2.5D render failed: {out_mp4}")


def render_2d_fallback_clip(concept: str, duration: float, palette: dict, out_mp4: str, seed: int):
    rng = random.Random(seed)
    bg = tuple(palette.get("bg", [15, 19, 24]))
    fg = tuple(palette.get("fg", [235, 229, 216]))
    accent = tuple(palette.get("accent", [204, 158, 92]))
    muted = tuple(palette.get("muted", [82, 96, 110]))
    n_frames = max(1, int(round(duration * FPS)))
    cx, cy = W // 2, int(H * 0.46)

    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
            "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", out_mp4,
        ],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    for idx in range(n_frames):
        p = idx / max(1, n_frames - 1)
        e = ease_in_out(p)
        im = Image.new("RGBA", (W, H), (*bg, 255))
        dr = ImageDraw.Draw(im)
        r = 80 + 220 * e
        dr.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*accent, int(190 * (1 - 0.3 * e))), width=3)
        dr.ellipse([cx - 12, cy - 12 - 220 * e, cx + 12, cy + 12 - 220 * e], fill=(*fg, 235))
        proc.stdin.write(im.convert("RGB").tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"2D concept fallback failed: {out_mp4}")


def main():
    parser = argparse.ArgumentParser(description="Level-3 Smart Zero-Credit Local Video Renderer (Blender + Three.js + 2.5D)")
    parser.add_argument("--episode", default="", help="Path to episode.json")
    parser.add_argument("--only", default="", help="Comma-separated segment keys to render (e.g. V04,V05)")
    parser.add_argument("--plan-only", action="store_true", help="Only print auto engine selection plan without rendering")
    parser.add_argument("--check-env", action="store_true", help="Check local Blender / Three.js / Playwright capabilities")
    parser.add_argument("--force", action="store_true", help="Re-render even if assets_local/VIDEO_Vxx.mp4 already exists")
    args = parser.parse_args()

    env = detect_local_3d_env()
    if args.check_env:
        print(json.dumps({"ok": True, "env": env}, ensure_ascii=False, indent=2))
        return

    if not args.episode:
        raise ValueError("--episode is required unless --check-env is passed.")

    ep_path = os.path.abspath(args.episode)
    ep_dir = os.path.dirname(ep_path)
    with open(ep_path, "r", encoding="utf-8") as f:
        ep_data = json.load(f)

    global W, H
    ratio = ep_data.get("routing", {}).get("ratio", "9:16")
    W, H = (1920, 1080) if ratio == "16:9" else (1080, 1920)

    sl_rel = ep_data.get("style_lock_path", "style_lock.json")
    sl_path = sl_rel if os.path.isabs(sl_rel) else os.path.join(ep_dir, sl_rel)
    style_lock = {}
    if os.path.isfile(sl_path):
        with open(sl_path, "r", encoding="utf-8") as f:
            style_lock = json.load(f)

    default_overlay = style_lock.get("overlay_effect", "warm_dust")
    concept_palette = style_lock.get("concept_palette", {})
    out_dir = os.path.join(ep_dir, "assets_local")
    os.makedirs(out_dir, exist_ok=True)
    only_set = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else set()

    plan_rows = []
    for idx, seg in enumerate(ep_data["segments"]):
        k = seg["key"]
        if only_set and k not in only_set:
            continue
        f1 = os.path.join(ep_dir, "frames", seg.get("first_frame", "")) if seg.get("first_frame") else ""
        has_kf = bool(f1 and os.path.isfile(f1))
        choice = choose_local_engine(seg, style_lock, has_kf, env)
        plan_rows.append({"idx": idx, "seg": seg, "first_frame": f1, "choice": choice})

    if args.plan_only:
        print(
            json.dumps(
                {
                    "ok": True,
                    "env": env,
                    "plan": [
                        {
                            "key": r["seg"]["key"],
                            "title": r["seg"].get("title", ""),
                            "engine": r["choice"]["engine"],
                            "preset": r["choice"]["preset"],
                            "reason": r["choice"]["reason"],
                        }
                        for r in plan_rows
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    rendered = []
    for row in plan_rows:
        idx = row["idx"]
        seg = row["seg"]
        k = seg["key"]
        choice = row["choice"]
        engine = choice["engine"]
        preset = choice["preset"]
        out_mp4 = os.path.join(out_dir, f"VIDEO_{k}.mp4")

        if os.path.isfile(out_mp4) and not args.force:
            print(f"[SKIP] {k} already exists: {out_mp4}", flush=True)
            continue

        dur = float(seg.get("duration", 12))
        print(f"[{engine.upper()}] Rendering {k} (preset={preset}, {dur:.1f}s) — {choice['reason']}", flush=True)

        if engine == "blender_3d":
            render_blender_video(preset, dur, concept_palette, out_mp4)
        elif engine == "threejs_3d":
            render_threejs_video(preset, dur, concept_palette, out_mp4, seed=300 + idx)
        elif engine == "local_25d":
            f1 = row["first_frame"]
            f2 = os.path.join(ep_dir, "frames", seg["last_frame"]) if seg.get("last_frame") else None
            motion = preset if preset != "auto" else DEFAULT_MOTIONS[idx % len(DEFAULT_MOTIONS)]
            effect = seg.get("overlay_effect") or default_overlay
            render_plan_a_clip(f1, f2, dur, motion, effect, out_mp4, seed=200 + idx)
        else:
            render_2d_fallback_clip(preset, dur, concept_palette, out_mp4, seed=400 + idx)

        rendered.append({"key": k, "engine": engine, "preset": preset, "reason": choice["reason"], "path": out_mp4})

    print(json.dumps({"ok": True, "env": env, "rendered_count": len(rendered), "items": rendered}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

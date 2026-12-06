#!/usr/bin/env python3
"""Initialize a Photo FX & Transitions Cinema Video project (supports local folder or explicit photo paths, 9:16 or 16:9, music-only or narrated)."""

import argparse
import copy
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from init_episode import STYLE_PRESETS

VALID_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
MOTIONS = ["zoom_in", "pan_right", "zoom_out", "drift_up", "pan_left", "breathe"]

TRANSITION_PACKS = {
    "cinematic": ["smoothup", "circleopen", "zoomin", "dissolve", "smoothleft", "fadewhite"],
    "dynamic": ["zoomin", "wipeleft", "circleopen", "radial", "smoothright", "slidedown"],
    "gentle": ["dissolve", "fade", "smoothup", "smoothright", "fadewhite"],
}


def collect_photos(photos_arg: list[str]) -> list[str]:
    found = []
    for item in photos_arg:
        item = item.strip()
        if not item:
            continue
        if os.path.isdir(item):
            for name in sorted(os.listdir(item)):
                p = os.path.join(item, name)
                if os.path.isfile(p) and name.lower().endswith(VALID_EXTS):
                    found.append(os.path.abspath(p))
        elif os.path.isfile(item) and item.lower().endswith(VALID_EXTS):
            found.append(os.path.abspath(item))
    return found


def main():
    parser = argparse.ArgumentParser(description="Initialize a Photo FX & Transitions Video workspace")
    parser.add_argument("--photos", nargs="+", required=True, help="照片文件夹路径，或多个照片文件路径")
    parser.add_argument("--out-dir", required=True, help="项目输出目录")
    parser.add_argument("--title", default="", help="视频开场或片尾标题（可选）")
    parser.add_argument("--subtitle", default="", help="片尾副标题/日期/地点（可选）")
    parser.add_argument("--ratio", default="9:16", choices=["9:16", "16:9"], help="成片画幅比例")
    parser.add_argument("--clip-dur", type=float, default=4.5, help="每张照片展示时长（秒，默认 4.5s）")
    parser.add_argument(
        "--style",
        default="film_noir",
        choices=["film_noir", "neo_ink", "oil_chiaroscuro", "minimal_editorial", "cyber_dusk"],
        help="视觉色彩与排版氛围预设",
    )
    parser.add_argument(
        "--overlay",
        default="",
        choices=["", "warm_dust", "rain_mist", "film_grain_dust", "soft_glow", "neon_rain", "none"],
        help="覆盖画面动态特效层",
    )
    parser.add_argument(
        "--transitions",
        default="cinematic",
        choices=["cinematic", "dynamic", "gentle"],
        help="转场风格包",
    )
    parser.add_argument("--bgm", default="", help="可选：指定本地背景音乐路径（mp3/wav）")
    parser.add_argument("--outro-dur", type=float, default=3.6, help="片尾落版时长（设 0 可禁用片尾卡）")
    args = parser.parse_args()

    photos = collect_photos(args.photos)
    if not photos:
        print(json.dumps({"ok": False, "error": "NO_PHOTOS_FOUND", "input": args.photos}, ensure_ascii=False))
        sys.exit(1)

    out_dir = os.path.abspath(args.out_dir)
    frames_dir = os.path.join(out_dir, "frames")
    local_dir = os.path.join(out_dir, "assets_local")
    build_dir = os.path.join(out_dir, "build")
    for d in (frames_dir, local_dir, build_dir):
        os.makedirs(d, exist_ok=True)

    sl = copy.deepcopy(STYLE_PRESETS[args.style])
    sl["series_name"] = args.title or "照片电影特效短片"
    if args.overlay:
        sl["overlay_effect"] = args.overlay

    sl_path = os.path.join(out_dir, "style_lock.json")
    with open(sl_path, "w", encoding="utf-8") as f:
        json.dump(sl, f, ensure_ascii=False, indent=2)

    if args.bgm and os.path.isfile(args.bgm):
        ext = os.path.splitext(args.bgm)[1].lower() or ".mp3"
        shutil.copy2(args.bgm, os.path.join(local_dir, f"BGM{ext}"))

    segments = []
    for idx, src_p in enumerate(photos, start=1):
        ext = os.path.splitext(src_p)[1].lower() or ".jpg"
        dst_name = f"P{idx:02d}{ext}"
        shutil.copy2(src_p, os.path.join(frames_dir, dst_name))
        segments.append(
            {
                "key": f"V{idx:02d}",
                "title": f"Photo_{idx:02d}",
                "first_frame": dst_name,
                "last_frame": None,
                "duration": args.clip_dur,
                "continuous_with_prev": False,
                "render_mode": "local_25d",
                "camera_motion": MOTIONS[(idx - 1) % len(MOTIONS)],
                "narration": "",
                "subtitles": [],
                "quote": args.title if (idx == 1 and args.title) else None,
                "quote_window": [0.4, max(1.5, args.clip_dur - 0.6)] if (idx == 1 and args.title) else None,
            }
        )

    outro_cfg = {}
    if args.outro_dur > 0:
        outro_cfg = {
            "image": segments[-1]["first_frame"],
            "duration": args.outro_dur,
            "quote": args.title,
            "subtitle": args.subtitle,
            "cta_text": "",
        }

    proj = {
        "mode": "photo_fx",
        "title": args.title or "照片特效转场短片",
        "style_lock_path": "style_lock.json",
        "voice_enabled": False,
        "transition_pack": args.transitions,
        "transitions": TRANSITION_PACKS[args.transitions],
        "routing": {
            "primary": "local_zero_credit",
            "local_fallback": "render_25d_clips.py",
            "ratio": args.ratio,
        },
        "segments": segments,
        "outro": outro_cfg,
    }

    proj_path = os.path.join(out_dir, "episode.json")
    with open(proj_path, "w", encoding="utf-8") as f:
        json.dump(proj, f, ensure_ascii=False, indent=2)

    print(
        json.dumps(
            {
                "ok": True,
                "mode": "photo_fx",
                "photo_count": len(photos),
                "ratio": args.ratio,
                "style": args.style,
                "overlay_effect": sl["overlay_effect"],
                "transition_pack": args.transitions,
                "out_dir": out_dir,
                "episode_json": proj_path,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

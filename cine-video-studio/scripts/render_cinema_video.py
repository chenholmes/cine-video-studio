#!/usr/bin/env python3
"""Universal cinema video renderer (supports photo_fx music-only, book_share, concept_3d, story_visual; 9:16 & 16:9; xfade transitions; styled typography)."""

import argparse
import json
import os
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 30

TRANSITION_PACKS = {
    "cinematic": ["smoothup", "circleopen", "zoomin", "dissolve", "smoothleft", "fadewhite"],
    "dynamic": ["zoomin", "wipeleft", "circleopen", "radial", "smoothright", "slidedown"],
    "gentle": ["dissolve", "fade", "smoothup", "smoothright", "fadewhite"],
}


def load_font_safe(preferred_path: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        preferred_path,
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simsun.ttc",
        r"C:\Windows\Fonts\simkai.ttf",
        r"C:\Windows\Fonts\simfang.ttf",
    ]
    for p in candidates:
        if p and os.path.isfile(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def get_duration(path: str) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", path,
        ],
        text=True,
    ).strip()
    return float(out)


def has_audio_stream(path: str) -> bool:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=codec_type",
            "-of", "default=noprint_wrappers=1:nokey=1", path,
        ],
        text=True,
    ).strip()
    return bool(out)


def synth_fallback_bgm(total_dur: float, out_wav: str, mood: str = "guqin"):
    sr = 44100
    n = int((total_dur + 1.5) * sr)
    t = np.arange(n) / sr
    if mood == "piano_drone":
        left = 0.048 * np.sin(2 * np.pi * 65.41 * t) + 0.025 * np.sin(2 * np.pi * 130.81 * t)
        right = 0.048 * np.sin(2 * np.pi * 65.41 * t + 0.35) + 0.025 * np.sin(2 * np.pi * 98.00 * t)
        scale = [261.63, 293.66, 311.13, 392.00, 440.00, 523.25]
        decay = 0.85
    else:
        left = 0.042 * np.sin(2 * np.pi * 73.42 * t) + 0.026 * np.sin(2 * np.pi * 146.83 * t)
        right = 0.042 * np.sin(2 * np.pi * 73.42 * t + 0.4) + 0.026 * np.sin(2 * np.pi * 110.0 * t)
        scale = [293.66, 329.63, 369.99, 440.00, 493.88, 587.33]
        decay = 1.15

    sec = 0.6
    idx = 0
    while sec < total_dur - 1.5:
        f = scale[(idx * 2 + 3) % len(scale)]
        dur = 4.2
        pn = int(dur * sr)
        tt = np.arange(pn) / sr
        pluck = (
            np.sin(2 * np.pi * f * tt) * np.exp(-tt * decay)
            + 0.32 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * (decay * 2.0))
        ) * 0.14
        pos = int(sec * sr)
        end = min(n, pos + pn)
        left[pos:end] += pluck[: end - pos] * 0.92
        right[pos:end] += pluck[: end - pos] * 1.0
        sec += 4.8
        idx += 1

    stereo = np.stack([left, right], axis=1)
    fi, fo = min(n // 3, int(1.8 * sr)), min(n // 3, int(3.0 * sr))
    if fi > 1:
        stereo[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 1:
        stereo[-fo:] *= np.linspace(1.0, 0.0, fo)[:, None]
    stereo = stereo / max(np.max(np.abs(stereo)), 1e-6) * 0.55
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def wrap_quote_lines(quote: str, max_chars: int = 12) -> list[str]:
    for sep in ("，", "。", "；", "、", "\n"):
        if sep in quote:
            parts = [p.strip() for p in quote.split(sep) if p.strip()]
            if len(parts) >= 2 and all(len(p) <= max_chars + 4 for p in parts):
                return parts
    if len(quote) <= max_chars:
        return [quote]
    mid = (len(quote) + 1) // 2
    return [quote[:mid], quote[mid:]]


def draw_styled_quote(od, W: int, H: int, quote: str, font_quote, font_sub, t_sec: float, dur: float, typo_cfg: dict, subtitle_line: str = "", is_ending: bool = False):
    if not quote:
        return
    alpha_f = max(0.0, min(1.0, (t_sec - 0.25) / 0.85))
    if t_sec > dur - 0.7 and not is_ending:
        alpha_f *= max(0.0, (dur - t_sec) / 0.7)
    alpha = int(238 * alpha_f)
    if alpha <= 4:
        return

    mode = typo_cfg.get("mode", "modern_clean")
    accent = tuple(typo_cfg.get("accent_color", [218, 184, 126]))
    seal_char = typo_cfg.get("seal_char", "")

    if mode == "vertical_seal" and H >= W:
        chars = list(quote)
        if is_ending:
            x_center, y_start, step = W // 2, 420, 96
            ink_col, shadow_col = (42, 46, 52), (255, 255, 255)
        else:
            x_center, y_start, step = W - 150, 240, 88
            ink_col, shadow_col = (248, 244, 234), (20, 24, 28)

        line_h = len(chars) * step + 20
        line_prog = max(0.0, min(1.0, t_sec / 0.85))
        if line_prog > 0.02:
            od.line([(x_center + 54, y_start - 10), (x_center + 54, y_start - 10 + int(line_h * line_prog))], fill=(*accent, int(alpha * 0.78)), width=3)

        visible_idx = 0
        for idx, ch in enumerate(chars):
            if ch == " ":
                continue
            ch_delay = 0.15 + visible_idx * 0.11
            visible_idx += 1
            ch_prog = max(0.0, min(1.0, (t_sec - ch_delay) / 0.42))
            if ch_prog <= 0.01:
                continue
            ch_alpha = int(alpha * ch_prog)
            yy = y_start + idx * step + int((1.0 - ch_prog) * 16)
            bbox = od.textbbox((0, 0), ch, font=font_quote)
            xx = x_center - (bbox[2] - bbox[0]) // 2
            od.text((xx + 2, yy + 3), ch, font=font_quote, fill=(*shadow_col, int(ch_alpha * 0.65)))
            od.text((xx, yy), ch, font=font_quote, fill=(*ink_col, ch_alpha))

        bottom_y = y_start + len(chars) * step + 22
        seal_delay = 0.25 + visible_idx * 0.11
        seal_prog = max(0.0, min(1.0, (t_sec - seal_delay) / 0.35))
        if seal_char and seal_prog > 0.02:
            scale_s = 1.32 - 0.32 * seal_prog
            seal_sz = int(round(40 * scale_s))
            od.rectangle([x_center - seal_sz // 2, bottom_y, x_center + seal_sz // 2, bottom_y + seal_sz], fill=(*accent, int(alpha * 0.90 * seal_prog)))
            seal_font = load_font_safe(getattr(font_quote, "path", ""), max(18, int(round(26 * scale_s))))
            sb = od.textbbox((0, 0), seal_char, font=seal_font)
            od.text((x_center - (sb[2] - sb[0]) // 2, bottom_y + max(2, (seal_sz - (sb[3] - sb[1])) // 2 - 2)), seal_char, font=seal_font, fill=(248, 242, 232, int(alpha * seal_prog)))
            bottom_y += 78
        elif seal_char:
            bottom_y += 78

        if is_ending and subtitle_line and seal_prog > 0.2:
            sb2 = od.textbbox((0, 0), subtitle_line, font=font_sub)
            od.text((W // 2 - (sb2[2] - sb2[0]) // 2, bottom_y), subtitle_line, font=font_sub, fill=(75, 82, 88, int(alpha * seal_prog)))
        return

    lines = wrap_quote_lines(quote, max_chars=14 if W > H else 12)
    q_font = load_font_safe(getattr(font_quote, "path", ""), 64 if is_ending else 56)
    line_step = 88 if is_ending else 76
    total_h = len(lines) * line_step
    y_start = (H // 2 - total_h // 2 - 40) if is_ending else int(H * 0.14)
    ink_col = (246, 242, 234, alpha)
    shadow_col = (10, 12, 16, int(alpha * 0.72))

    if mode == "editorial_serif":
        rule_w = int(W * 0.22)
        od.line([(W // 2 - rule_w, y_start - 30), (W // 2 + rule_w, y_start - 30)], fill=(*accent, int(alpha * 0.78)), width=2)
        for idx, ln in enumerate(lines):
            bb = od.textbbox((0, 0), ln, font=q_font)
            x = (W - (bb[2] - bb[0])) // 2
            y = y_start + idx * line_step
            od.text((x + 2, y + 3), ln, font=q_font, fill=shadow_col)
            od.text((x, y), ln, font=q_font, fill=ink_col)
        end_y = y_start + total_h + 16
        od.line([(W // 2 - rule_w, end_y), (W // 2 + rule_w, end_y)], fill=(*accent, int(alpha * 0.78)), width=2)
        if is_ending and subtitle_line:
            sb2 = od.textbbox((0, 0), subtitle_line, font=font_sub)
            od.text((W // 2 - (sb2[2] - sb2[0]) // 2, end_y + 34), subtitle_line, font=font_sub, fill=(224, 218, 206, alpha))
    else:
        x_left = int(W * 0.11)
        od.rectangle([x_left - 26, y_start + 6, x_left - 20, y_start + total_h - 14], fill=(*accent, int(alpha * 0.92)))
        for idx, ln in enumerate(lines):
            y = y_start + idx * line_step
            od.text((x_left + 2, y + 2), ln, font=q_font, fill=shadow_col)
            od.text((x_left, y), ln, font=q_font, fill=ink_col)
        if is_ending and subtitle_line:
            od.text((x_left, y_start + total_h + 28), subtitle_line, font=font_sub, fill=(216, 220, 226, alpha))


def draw_multi_subtitles(od, W: int, H: int, lines, font_sub, t_sec: float, speech_start: float, speech_dur: float, is_ending: bool = False, timed_lines=None):
    if timed_lines:
        for item in timed_lines:
            s0 = speech_start + float(item["start"])
            s1 = speech_start + float(item["end"])
            ln = item["text"]
            if s0 - 0.08 <= t_sec <= s1 + 0.16:
                fi = min(1.0, max(0.0, (t_sec - (s0 - 0.08)) / 0.16))
                fo = min(1.0, max(0.0, ((s1 + 0.16) - t_sec) / 0.18))
                alpha = int(246 * min(fi, fo))
                if alpha <= 4:
                    return
                bbox = od.textbbox((0, 0), ln, font=font_sub)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                x = (W - tw) // 2
                y = int(H * 0.84) if H >= W else int(H * 0.86)
                pad_x, pad_y = 28, 14
                bg = (40, 44, 48, int(alpha * 0.58)) if is_ending else (14, 18, 22, int(alpha * 0.52))
                od.rounded_rectangle([x - pad_x, y - pad_y, x + tw + pad_x, y + th + pad_y + 4], radius=16, fill=bg)
                od.text((x + 2, y + 2), ln, font=font_sub, fill=(0, 0, 0, int(alpha * 0.6)))
                od.text((x, y), ln, font=font_sub, fill=(248, 245, 238, alpha))
                return
        return

    if not lines or speech_dur <= 0:
        return
    weights = [max(4, len(ln)) for ln in lines]
    tot_w = sum(weights)
    cur = speech_start
    for ln, w in zip(lines, weights):
        seg_d = speech_dur * (w / tot_w)
        s0, s1 = cur, cur + seg_d
        cur = s1
        if s0 - 0.10 <= t_sec <= s1 + 0.14:
            fi = min(1.0, max(0.0, (t_sec - (s0 - 0.10)) / 0.20))
            fo = min(1.0, max(0.0, ((s1 + 0.14) - t_sec) / 0.20))
            alpha = int(245 * min(fi, fo))
            if alpha <= 4:
                return
            bbox = od.textbbox((0, 0), ln, font=font_sub)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            x = (W - tw) // 2
            y = int(H * 0.84) if H >= W else int(H * 0.86)
            pad_x, pad_y = 30, 15
            bg = (40, 44, 48, int(alpha * 0.58)) if is_ending else (14, 18, 22, int(alpha * 0.48))
            od.rounded_rectangle([x - pad_x, y - pad_y, x + tw + pad_x, y + th + pad_y + 4], radius=16, fill=bg)
            od.text((x + 2, y + 2), ln, font=font_sub, fill=(0, 0, 0, int(alpha * 0.6)))
            od.text((x, y), ln, font=font_sub, fill=(248, 245, 238, alpha))
            return


def render_overlay_mov(W: int, H: int, seg: dict, dur: float, speech_start: float, speech_dur: float, out_mov: str, font_sub, font_quote, typo_cfg: dict, is_ending: bool = False, outro_sub: str = "", timed_lines=None):
    n_frames = max(1, int(round(dur * FPS)))
    proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgba", "-r", str(FPS),
            "-i", "-", "-c:v", "png", "-pix_fmt", "rgba", out_mov,
        ],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    qw = seg.get("quote_window")
    for f_idx in range(n_frames):
        t_sec = f_idx / FPS
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        if seg.get("quote"):
            if qw and qw[0] <= t_sec <= qw[1]:
                draw_styled_quote(od, W, H, seg["quote"], font_quote, font_sub, t_sec - qw[0], qw[1] - qw[0], typo_cfg, outro_sub, is_ending=is_ending)
            elif is_ending:
                draw_styled_quote(od, W, H, seg["quote"], font_quote, font_sub, t_sec, dur, typo_cfg, outro_sub, is_ending=True)
        if timed_lines or seg.get("subtitles"):
            draw_multi_subtitles(od, W, H, seg.get("subtitles", []), font_sub, t_sec, speech_start, speech_dur, is_ending=is_ending, timed_lines=timed_lines)
        proc.stdin.write(ov.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"Overlay render failed for {seg.get('key', 'outro')}")


def resolve_media_paths(ep_dir: str, ep_data: dict) -> tuple[list[dict], str | None, bool]:
    state_path = os.path.join(ep_dir, "job_state.json")
    st = {}
    if os.path.isfile(state_path):
        with open(state_path, "r", encoding="utf-8") as f:
            st = json.load(f)

    voice_enabled = ep_data.get("voice_enabled", True)
    any_voice_found = False
    resolved = []
    for seg in ep_data["segments"]:
        k = seg["key"]
        vid = (
            st.get("dreamina", {}).get("videos", {}).get(k, {}).get("localPath")
            or st.get("libtv", {}).get("videos", {}).get(k, {}).get("localPath")
        )
        if not vid or not os.path.isfile(vid):
            for cand in (
                os.path.join(ep_dir, "assets_dreamina", f"VIDEO_{k}.mp4"),
                os.path.join(ep_dir, "assets_libtv", f"VIDEO_{k}.mp4"),
                os.path.join(ep_dir, "assets_local", f"VIDEO_{k}.mp4"),
            ):
                if os.path.isfile(cand):
                    vid = cand
                    break

        vo = None
        if voice_enabled:
            vo = st.get("dreamina", {}).get("voices", {}).get(k, {}).get("localPath")
            if not vo or not os.path.isfile(vo):
                for cand_v in (
                    os.path.join(ep_dir, "assets_dreamina", f"VOICE_{k}.mp3"),
                    os.path.join(ep_dir, "assets_libtv", f"VOICE_{k}.mp3"),
                    os.path.join(ep_dir, "assets_local", f"VOICE_{k}.mp3"),
                    os.path.join(ep_dir, "assets_local", f"VOICE_{k}.wav"),
                ):
                    if os.path.isfile(cand_v):
                        vo = cand_v
                        break
        if vo and os.path.isfile(vo):
            any_voice_found = True

        if not vid or not os.path.isfile(vid):
            raise FileNotFoundError(f"缺少 {k} 视频文件（请先运行 render_25d_clips.py 或 provider_router.py）")
        resolved.append({"seg": seg, "video": vid, "voice": vo})

    bgm = st.get("dreamina", {}).get("music", {}).get("localPath")
    if not bgm or not os.path.isfile(bgm):
        for cand_m in (
            os.path.join(ep_dir, "assets_dreamina", "BGM.mp3"),
            os.path.join(ep_dir, "assets_local", "BGM.mp3"),
            os.path.join(ep_dir, "assets_local", "BGM.wav"),
        ):
            if os.path.isfile(cand_m):
                bgm = cand_m
                break
        else:
            bgm = None
    return resolved, bgm, any_voice_found


def main():
    parser = argparse.ArgumentParser(description="Universal Cinema Video Renderer (Photo FX / Book Share / 3D / Story)")
    parser.add_argument("--episode", required=True, help="Path to episode.json / project.json")
    parser.add_argument("--out", default="", help="Output MP4 path (default: <ep_dir>/output_final.mp4)")
    args = parser.parse_args()

    ep_path = os.path.abspath(args.episode)
    ep_dir = os.path.dirname(ep_path)
    with open(ep_path, "r", encoding="utf-8") as f:
        ep_data = json.load(f)

    ratio = ep_data.get("routing", {}).get("ratio", "9:16")
    W, H = (1920, 1080) if ratio == "16:9" else (1080, 1920)

    sl_rel = ep_data.get("style_lock_path", "style_lock.json")
    sl_path = sl_rel if os.path.isabs(sl_rel) else os.path.join(ep_dir, sl_rel)
    style_lock = {}
    if os.path.isfile(sl_path):
        with open(sl_path, "r", encoding="utf-8") as f:
            style_lock = json.load(f)

    typo = style_lock.get("typography", {})
    font_sub = load_font_safe(typo.get("subtitle_font", r"C:\Windows\Fonts\msyh.ttc"), 42)
    font_quote = load_font_safe(typo.get("quote_font", r"C:\Windows\Fonts\simkai.ttf"), 74)
    cg = style_lock.get("color_grade", {})
    eq_contrast = float(cg.get("contrast", 1.02))
    eq_sat = float(cg.get("saturation", 0.96))

    work = os.path.join(ep_dir, "build")
    os.makedirs(work, exist_ok=True)
    items, bgm_path, has_any_voice = resolve_media_paths(ep_dir, ep_data)

    rendered_clips = []
    padded_voices = []

    for idx_it, it in enumerate(items):
        seg = it["seg"]
        k = seg["key"]
        vid_path = it["video"]
        vo_path = it["voice"]

        vid_dur = get_duration(vid_path)
        if vo_path and os.path.isfile(vo_path):
            vo_dur = get_duration(vo_path)
            target_dur = max(vid_dur, vo_dur + 1.45)
            speech_start = min(0.95, max(0.55, (target_dur - vo_dur) * 0.44))
        else:
            vo_dur = max(0.0, vid_dur - 1.0)
            target_dur = vid_dur
            speech_start = 0.5

        pts_factor = target_dur / max(vid_dur, 0.1)
        out_clip = os.path.join(work, f"{k}_norm.mp4")
        out_v = os.path.join(work, f"{k}_voice.wav")
        rendered_clips.append(out_clip)
        padded_voices.append(out_v)

        timed_lines = None
        if vo_path and os.path.isfile(vo_path):
            ts_cand = os.path.splitext(vo_path)[0] + ".json"
            if os.path.isfile(ts_cand):
                with open(ts_cand, "r", encoding="utf-8") as tf:
                    timed_lines = json.load(tf).get("lines")

        needs_overlay = bool(seg.get("quote") or seg.get("subtitles") or timed_lines)
        fade_in_str = ",fade=t=in:st=0:d=0.55" if idx_it == 0 else ""

        if needs_overlay:
            ov_mov = os.path.join(work, f"{k}_ov.mov")
            render_overlay_mov(W, H, seg, target_dur, speech_start, vo_dur, ov_mov, font_sub, font_quote, typo, is_ending=False, timed_lines=timed_lines)
            vid_filter = (
                f"[0:v]setpts={pts_factor:.5f}*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{H},fps={FPS},setsar=1,eq=contrast={eq_contrast:.2f}:saturation={eq_sat:.2f}[bg];"
                f"[bg][1:v]overlay=0:0:shortest=1{fade_in_str}[vout]"
            )
            extra_in = ["-i", ov_mov]
            null_idx = "2:a:0"
        else:
            ov_mov = None
            vid_filter = (
                f"[0:v]setpts={pts_factor:.5f}*PTS,scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{H},fps={FPS},setsar=1,eq=contrast={eq_contrast:.2f}:saturation={eq_sat:.2f}{fade_in_str}[vout]"
            )
            extra_in = []
            null_idx = "1:a:0"

        if has_audio_stream(vid_path):
            atempo = max(0.5, min(2.0, 1.0 / pts_factor))
            fc = vid_filter + f";[0:a]atempo={atempo:.5f}[aout]"
            cmd = [
                "ffmpeg", "-y", "-i", vid_path, *extra_in,
                "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]",
                "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", out_clip,
            ]
        else:
            cmd = [
                "ffmpeg", "-y", "-i", vid_path, *extra_in,
                "-f", "lavfi", "-t", f"{target_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
                "-filter_complex", vid_filter, "-map", "[vout]", "-map", null_idx,
                "-t", f"{target_dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", out_clip,
            ]

        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if ov_mov and os.path.isfile(ov_mov):
            os.remove(ov_mov)

        if vo_path and os.path.isfile(vo_path):
            delay_ms = int(round(speech_start * 1000))
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", vo_path,
                    "-af", f"adelay={delay_ms}|{delay_ms},apad=whole_dur={target_dur:.3f}",
                    "-t", f"{target_dur:.3f}", "-ar", "44100", "-ac", "2", out_v,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.run(
                ["ffmpeg", "-y", "-f", "lavfi", "-t", f"{target_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo", "-ar", "44100", "-ac", "2", out_v],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        print(f"[CLIP] {k}: target={target_dur:.2f}s (voice={'yes' if vo_path else 'none'})", flush=True)

    # Optional outro card
    outro = ep_data.get("outro") or {}
    outro_img = os.path.join(ep_dir, "frames", outro.get("image", "")) if outro.get("image") else ""
    has_outro = bool(outro and float(outro.get("duration", 0)) > 0 and outro_img and os.path.isfile(outro_img))
    if has_outro:
        outro_dur = float(outro.get("duration", 4.5))
        cta_txt = outro.get("cta_text", "").strip()
        outro_seg = {"key": "OUTRO", "quote": outro.get("quote", ""), "subtitles": [cta_txt] if cta_txt else []}
        ov_mov = os.path.join(work, "OUTRO_ov.mov")
        render_overlay_mov(W, H, outro_seg, outro_dur, 0.4, max(0.0, outro_dur - 0.8), ov_mov, font_sub, font_quote, typo, is_ending=True, outro_sub=outro.get("subtitle", ""))
        out_clip = os.path.join(work, "OUTRO_norm.mp4")
        out_v = os.path.join(work, "OUTRO_voice.wav")
        rendered_clips.append(out_clip)
        padded_voices.append(out_v)
        n_fr = int(round(outro_dur * FPS))
        fo_st = max(0.0, outro_dur - 1.0)
        fc = (
            f"[0:v]scale={int(W*1.10)}:{int(H*1.10)}:force_original_aspect_ratio=increase,"
            f"crop={int(W*1.10)}:{int(H*1.10)},"
            f"zoompan=z='1+0.04*on/{n_fr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n_fr}:s={W}x{H}:fps={FPS}[bg];"
            f"[bg][1:v]overlay=0:0:shortest=1,fade=t=out:st={fo_st:.3f}:d=1.00[vout]"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-t", f"{outro_dur:.3f}", "-i", outro_img,
                "-i", ov_mov, "-f", "lavfi", "-t", f"{outro_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo",
                "-filter_complex", fc, "-map", "[vout]", "-map", "2:a:0",
                "-t", f"{outro_dur:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", out_clip,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        os.remove(ov_mov)
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-t", f"{outro_dur:.3f}", "-i", "anullsrc=r=44100:cl=stereo", "-ar", "44100", "-ac", "2", out_v],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    # Cinematic xfade transition chain
    merged_vid = os.path.join(work, "merged_vid.mp4")
    merged_vo = os.path.join(work, "merged_vo.wav")
    td = float(ep_data.get("transition_duration", 0.80))
    transitions = ep_data.get("transitions") or TRANSITION_PACKS.get(ep_data.get("transition_pack", "cinematic"), TRANSITION_PACKS["cinematic"])

    if len(rendered_clips) == 1:
        subprocess.run(["ffmpeg", "-y", "-i", rendered_clips[0], "-c", "copy", merged_vid], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["ffmpeg", "-y", "-i", padded_voices[0], "-c", "copy", merged_vo], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        v_inputs, a_inputs = [], []
        for p_v, p_a in zip(rendered_clips, padded_voices):
            v_inputs.extend(["-i", p_v])
            a_inputs.extend(["-i", p_a])

        v_fc, va_fc, vo_fc = [], [], []
        cum_dur = get_duration(rendered_clips[0])
        cur_v, cur_va, cur_vo = "[0:v]", "[0:a]", "[0:a]"

        for i in range(1, len(rendered_clips)):
            is_last_outro = (i == len(rendered_clips) - 1 and has_outro)
            tr = "fadewhite" if is_last_outro else transitions[(i - 1) % len(transitions)]
            offset = max(0.05, cum_dur - td)
            nv, nva, nvo = f"[vx{i}]", f"[vax{i}]", f"[vox{i}]"
            v_fc.append(f"{cur_v}[{i}:v]xfade=transition={tr}:duration={td:.2f}:offset={offset:.3f}{nv}")
            va_fc.append(f"{cur_va}[{i}:a]acrossfade=d={td:.2f}:c1=tri:c2=tri{nva}")
            vo_fc.append(f"{cur_vo}[{i}:a]acrossfade=d={td:.2f}:c1=tri:c2=tri{nvo}")
            cum_dur = offset + get_duration(rendered_clips[i])
            cur_v, cur_va, cur_vo = nv, nva, nvo

        subprocess.run(
            [
                "ffmpeg", "-y", *v_inputs,
                "-filter_complex", ";".join(v_fc + va_fc),
                "-map", cur_v, "-map", cur_va,
                "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "160k", merged_vid,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", *a_inputs,
                "-filter_complex", ";".join(vo_fc),
                "-map", cur_vo, "-ar", "44100", "-ac", "2", merged_vo,
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    total_len = get_duration(merged_vid)
    if not bgm_path:
        bgm_path = os.path.join(work, "bgm_fallback.wav")
        fb_mood = style_lock.get("music", {}).get("fallback_mood", "piano_drone")
        synth_fallback_bgm(total_len, bgm_path, mood=fb_mood)

    final_mp4 = os.path.abspath(args.out) if args.out else os.path.join(ep_dir, "output_final.mp4")
    bgm_fo = max(0.0, total_len - min(3.5, total_len * 0.2))
    bgm_vol = 0.28 if has_any_voice else 0.80
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", merged_vid, "-i", merged_vo, "-stream_loop", "-1", "-i", bgm_path,
            "-filter_complex",
            f"[1:a]volume=1.22,highpass=f=75,alimiter=limit=0.92[vo];"
            f"[2:a]atrim=0:{total_len:.3f},volume={bgm_vol:.2f},afade=t=in:st=0:d=1.6,afade=t=out:st={bgm_fo:.2f}:d=3.0[bgm];"
            f"[0:a]volume=0.22[amb];"
            f"[vo][bgm][amb]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[aout]",
            "-map", "0:v:0", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", final_mp4,
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"FINAL CINEMA VIDEO READY: {final_mp4} ({total_len:.2f}s, {W}x{H})", flush=True)


if __name__ == "__main__":
    main()

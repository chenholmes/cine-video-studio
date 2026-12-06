#!/usr/bin/env python3
"""Zero-credit edge-tts per-segment narrator with exact WordBoundary millisecond subtitle timestamps."""

import argparse
import asyncio
import json
import os
import re
import edge_tts


def strip_punct(s: str) -> str:
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", s)


def auto_split_narration(text: str, max_chars: int = 19) -> list[str]:
    """Split narration into clean verbatim subtitle lines without dropping a single character."""
    parts = [p.strip() for p in re.split(r"(?<=[。！？；：，])", text) if p.strip()]
    lines = []
    buf = ""
    for p in parts:
        if buf and len(strip_punct(buf + p)) > max_chars:
            lines.append(buf)
            buf = p
        else:
            buf += p
    if buf:
        lines.append(buf)
    return lines


async def synth_episode(ep_path: str, voice: str, rate: str, pitch: str):
    ep_path = os.path.abspath(ep_path)
    ep_dir = os.path.dirname(ep_path)
    out_dir = os.path.join(ep_dir, "assets_local")
    os.makedirs(out_dir, exist_ok=True)

    with open(ep_path, "r", encoding="utf-8") as f:
        ep = json.load(f)

    for seg in ep["segments"]:
        k = seg["key"]
        text = (seg.get("narration") or "").strip()
        if not text:
            continue

        # Ensure subtitles match narration 100% verbatim; auto-resplit if mismatch detected
        cur_subs = seg.get("subtitles") or []
        if strip_punct("".join(cur_subs)) != strip_punct(text):
            cur_subs = auto_split_narration(text, max_chars=19)
            seg["subtitles"] = cur_subs

        mp3_path = os.path.join(out_dir, f"VOICE_{k}.mp3")
        ts_path = os.path.join(out_dir, f"VOICE_{k}.json")

        comm = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, boundary="WordBoundary")
        words = []
        with open(mp3_path, "wb") as af:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    af.write(chunk["data"])
                elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                    words.append(
                        {
                            "text": chunk["text"],
                            "clean": strip_punct(chunk["text"]),
                            "start": chunk["offset"] / 1e7,
                            "end": (chunk["offset"] + chunk["duration"]) / 1e7,
                        }
                    )

        char_times = []
        for w in words:
            c = w["clean"]
            if not c:
                continue
            dur = max(0.01, w["end"] - w["start"])
            for idx_c, ch in enumerate(c):
                t0 = w["start"] + dur * (idx_c / len(c))
                t1 = w["start"] + dur * ((idx_c + 1) / len(c))
                char_times.append((ch, t0, t1))

        timed_lines = []
        cursor = 0
        for ln in cur_subs:
            cln = strip_punct(ln)
            n = len(cln)
            if cursor < len(char_times) and n > 0:
                s_idx = cursor
                e_idx = min(len(char_times) - 1, cursor + n - 1)
                t0 = char_times[s_idx][1]
                t1 = char_times[e_idx][2]
                cursor += n
            else:
                prev_end = timed_lines[-1]["end"] if timed_lines else 0.0
                t0, t1 = prev_end, prev_end + 1.5
            display_txt = ln.strip().rstrip("，。；：、")
            timed_lines.append({"text": display_txt, "start": round(t0, 3), "end": round(t1, 3)})

        with open(ts_path, "w", encoding="utf-8") as tf:
            json.dump({"key": k, "word_count": len(words), "lines": timed_lines}, tf, ensure_ascii=False, indent=2)
        print(
            f"[SYNC-TTS] {k}: words={len(words)}, lines={len(timed_lines)}, "
            f"span={timed_lines[0]['start']}s..{timed_lines[-1]['end']}s",
            flush=True,
        )

    with open(ep_path, "w", encoding="utf-8") as f:
        json.dump(ep, f, ensure_ascii=False, indent=2)


def main():
    parser = argparse.ArgumentParser(description="Synthesize verbatim synced edge-tts audio + millisecond timestamps")
    parser.add_argument("--episode", required=True)
    parser.add_argument("--voice", default="zh-CN-YunjianNeural")
    parser.add_argument("--rate", default="-8%")
    parser.add_argument("--pitch", default="-3Hz")
    args = parser.parse_args()
    asyncio.run(synth_episode(args.episode, args.voice, args.rate, args.pitch))


if __name__ == "__main__":
    main()

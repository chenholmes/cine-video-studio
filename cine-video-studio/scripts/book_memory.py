#!/usr/bin/env python3
"""Global book-sharing memory registry to track covered chapters, quotes, and metaphors."""

import argparse
import datetime
import json
import os
import re
import sys

DEFAULT_MEMORY_PATH = r"C:\Users\HP\.gemini\antigravity\scratch\_book_share_memory\books_registry.json"


def get_memory_path() -> str:
    env_p = os.environ.get("BOOK_SHARE_MEMORY_PATH", "").strip()
    return os.path.abspath(env_p) if env_p else DEFAULT_MEMORY_PATH


def normalize_book_name(name: str) -> str:
    cleaned = re.sub(r"[《》<>\"'“”‘’\s]+", "", (name or "").strip())
    return cleaned


def normalize_text(text: str) -> str:
    return re.sub(r"[《》<>\"'“”‘’：:，,。！？!?\.\-·/\\|\s]+", "", (text or "").strip()).lower()


def _extract_chapter_tokens(chapter: str) -> set[str]:
    """Split compound chapters like '第十五章 / 第十六章' into normalized tokens."""
    if not chapter:
        return set()
    parts = re.split(r"[/、,，|；;]+", chapter)
    tokens = set()
    for p in parts:
        nt = normalize_text(p)
        if nt:
            tokens.add(nt)
    return tokens


def load_registry(path: str | None = None) -> dict:
    mem_path = path or get_memory_path()
    if os.path.isfile(mem_path):
        with open(mem_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and "books" in data:
                return data
    return {"version": 1, "books": {}}


def save_registry(reg: dict, path: str | None = None):
    mem_path = path or get_memory_path()
    os.makedirs(os.path.dirname(os.path.abspath(mem_path)), exist_ok=True)
    with open(mem_path, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)


def get_book_history(book: str, path: str | None = None) -> dict:
    reg = load_registry(path)
    key = normalize_book_name(book)
    entry = reg["books"].get(key, {"book_name": key or book, "episodes": []})
    episodes = sorted(entry.get("episodes", []), key=lambda x: int(x.get("episode", 0)))
    max_ep = max((int(e.get("episode", 0)) for e in episodes), default=0)
    latest_style = ""
    for e in reversed(episodes):
        sp = e.get("style_lock_path", "")
        if sp and os.path.isfile(sp):
            latest_style = sp
            break
    return {
        "book": entry.get("book_name", key),
        "episode_count": len(episodes),
        "next_episode": max_ep + 1,
        "latest_style_lock_path": latest_style,
        "episodes": episodes,
    }


def check_book_conflicts(
    book: str,
    chapter: str = "",
    quotes: list[str] | None = None,
    metaphors: list[str] | None = None,
    ignore_episode: int | None = None,
    path: str | None = None,
) -> dict:
    hist = get_book_history(book, path)
    quotes = [q for q in (quotes or []) if q and q.strip()]
    metaphors = [m for m in (metaphors or []) if m and m.strip()]
    cand_ch_tokens = _extract_chapter_tokens(chapter)
    cand_ch_full = normalize_text(chapter)

    conflicts = []
    for ep in hist["episodes"]:
        ep_num = int(ep.get("episode", 0))
        if ignore_episode is not None and ep_num == ignore_episode:
            continue

        # 1. Chapter overlap check
        ep_ch = ep.get("chapter", "")
        ep_ch_tokens = _extract_chapter_tokens(ep_ch)
        ep_ch_full = normalize_text(ep_ch)
        ch_hit = False
        if cand_ch_full and ep_ch_full:
            if cand_ch_full == ep_ch_full:
                ch_hit = True
            else:
                for ct in cand_ch_tokens:
                    for et in ep_ch_tokens:
                        if ct == et or (len(ct) >= 3 and ct in et) or (len(et) >= 3 and et in ct):
                            ch_hit = True
                            break
                    if ch_hit:
                        break
        if ch_hit:
            conflicts.append({
                "type": "chapter",
                "episode": ep_num,
                "candidate": chapter,
                "existing": ep_ch,
                "reason": f"第 {ep_num} 期已解读过章节「{ep_ch}」",
            })

        # 2. Core quotes overlap check
        for q in quotes:
            nq = normalize_text(q)
            if len(nq) < 4:
                continue
            for eq in ep.get("quotes", []):
                neq = normalize_text(eq)
                if len(neq) < 4:
                    continue
                if nq == neq or nq in neq or neq in nq:
                    conflicts.append({
                        "type": "quote",
                        "episode": ep_num,
                        "candidate": q,
                        "existing": eq,
                        "reason": f"第 {ep_num} 期已使用过原著金句「{eq}」",
                    })

        # 3. Visual metaphors overlap check
        for m in metaphors:
            nm = normalize_text(m)
            if len(nm) < 4:
                continue
            for em in ep.get("metaphors", []):
                nem = normalize_text(em)
                if len(nem) < 4:
                    continue
                if nm == nem or nm in nem or nem in nm:
                    conflicts.append({
                        "type": "metaphor",
                        "episode": ep_num,
                        "candidate": m,
                        "existing": em,
                        "reason": f"第 {ep_num} 期已使用过核心视觉意象「{em}」",
                    })

    covered_chapters = [e.get("chapter", "") for e in hist["episodes"] if e.get("chapter")]
    covered_quotes = [q for e in hist["episodes"] for q in e.get("quotes", [])]
    covered_metaphors = [m for e in hist["episodes"] for m in e.get("metaphors", [])]

    return {
        "book": hist["book"],
        "conflict": len(conflicts) > 0,
        "conflicts": conflicts,
        "next_episode": hist["next_episode"],
        "latest_style_lock_path": hist["latest_style_lock_path"],
        "covered_chapters": covered_chapters,
        "covered_quotes": covered_quotes,
        "covered_metaphors": covered_metaphors,
    }


def record_episode(record: dict, path: str | None = None) -> dict:
    mem_path = path or get_memory_path()
    reg = load_registry(mem_path)
    key = normalize_book_name(record["book"])
    if not key:
        raise ValueError("书名不能为空")

    book_entry = reg["books"].setdefault(key, {"book_name": key, "episodes": []})
    ep_num = int(record["episode"])
    now_iso = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds")

    clean_rec = {
        "episode": ep_num,
        "title": record.get("title", f"《{key}》第{ep_num}期"),
        "chapter": record.get("chapter", ""),
        "pain_point": record.get("pain_point", ""),
        "quotes": [q for q in record.get("quotes", []) if q],
        "metaphors": [m for m in record.get("metaphors", []) if m],
        "out_dir": record.get("out_dir", ""),
        "output_mp4": record.get("output_mp4", ""),
        "style_lock_path": record.get("style_lock_path", ""),
        "providers": [p for p in record.get("providers", []) if p],
        "canvas_urls": [u for u in record.get("canvas_urls", []) if u],
        "created_at": record.get("created_at") or now_iso,
    }

    episodes = book_entry.get("episodes", [])
    replaced = False
    for idx, old in enumerate(episodes):
        if int(old.get("episode", 0)) == ep_num:
            clean_rec["created_at"] = old.get("created_at", clean_rec["created_at"])
            clean_rec["updated_at"] = now_iso
            episodes[idx] = clean_rec
            replaced = True
            break
    if not replaced:
        episodes.append(clean_rec)
    book_entry["episodes"] = sorted(episodes, key=lambda x: int(x.get("episode", 0)))
    save_registry(reg, mem_path)
    return {"ok": True, "memory_path": mem_path, "book": key, "record": clean_rec}


def main():
    parser = argparse.ArgumentParser(description="Manage book-share anti-duplication memory registry")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list", help="List all recorded books")

    p_show = sub.add_parser("show", help="Show history for one book")
    p_show.add_argument("--book", required=True, help="书名")

    p_check = sub.add_parser("check", help="Check for chapter/quote/metaphor conflicts")
    p_check.add_argument("--book", required=True, help="书名")
    p_check.add_argument("--chapter", default="", help="拟做章节")
    p_check.add_argument("--quotes", nargs="*", default=[], help="拟用核心原文金句列表")
    p_check.add_argument("--metaphors", nargs="*", default=[], help="拟用核心视觉意象列表")
    p_check.add_argument("--ignore-episode", type=int, default=None, help="忽略指定期号")

    p_rec = sub.add_parser("record", help="Record an episode into the memory registry")
    p_rec.add_argument("--episode", default="", help="episode.json 文件路径")
    p_rec.add_argument("--book", default="", help="书名（无 episode.json 时必填）")
    p_rec.add_argument("--episode-num", type=int, default=0, help="期号（无 episode.json 时必填）")
    p_rec.add_argument("--title", default="", help="视频标题")
    p_rec.add_argument("--chapter", default="", help="章节")
    p_rec.add_argument("--pain-point", default="", help="现代情绪/生活痛点切入点")
    p_rec.add_argument("--quotes", nargs="*", default=[], help="核心原文金句")
    p_rec.add_argument("--metaphors", nargs="*", default=[], help="核心视觉意象")
    p_rec.add_argument("--out-dir", default="", help="工程目录")
    p_rec.add_argument("--output", default="", help="成片 MP4 路径")
    p_rec.add_argument("--style-lock", default="", help="style_lock.json 路径")
    p_rec.add_argument("--providers", default="", help="使用的平台，逗号分隔，如 dreamina,libtv")
    p_rec.add_argument("--canvas-url", action="append", default=[], help="画布链接，可传多次")

    args = parser.parse_args()

    if args.cmd == "list":
        reg = load_registry()
        summary = []
        for k, v in reg.get("books", {}).items():
            eps = v.get("episodes", [])
            summary.append({
                "book": k,
                "episode_count": len(eps),
                "chapters": [e.get("chapter", "") for e in eps if e.get("chapter")],
                "latest_episode": max((int(e.get("episode", 0)) for e in eps), default=0),
            })
        print(json.dumps({"memory_path": get_memory_path(), "books": summary}, ensure_ascii=False, indent=2))
        return

    if args.cmd == "show":
        print(json.dumps(get_book_history(args.book), ensure_ascii=False, indent=2))
        return

    if args.cmd == "check":
        rep = check_book_conflicts(
            book=args.book,
            chapter=args.chapter,
            quotes=args.quotes,
            metaphors=args.metaphors,
            ignore_episode=args.ignore_episode,
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        if rep["conflict"]:
            sys.exit(2)
        return

    if args.cmd == "record":
        if args.episode:
            ep_path = os.path.abspath(args.episode)
            ep_dir = os.path.dirname(ep_path)
            with open(ep_path, "r", encoding="utf-8") as f:
                ep = json.load(f)

            quotes = list(args.quotes) if args.quotes else list(ep.get("core_quotes", []))
            if not quotes:
                for seg in ep.get("segments", []):
                    if seg.get("quote"):
                        quotes.append(seg["quote"])
                if ep.get("outro", {}).get("quote"):
                    quotes.append(ep["outro"]["quote"])
            # deduplicate keeping order
            quotes = list(dict.fromkeys(quotes))

            metaphors = list(args.metaphors) if args.metaphors else list(ep.get("core_metaphors", []))
            sl_rel = ep.get("style_lock_path", "style_lock.json")
            sl_abs = args.style_lock or (sl_rel if os.path.isabs(sl_rel) else os.path.join(ep_dir, sl_rel))
            if not os.path.isfile(sl_abs):
                sl_abs = ""

            provs = [p.strip() for p in args.providers.split(",") if p.strip()] if args.providers else []
            canvas_urls = list(args.canvas_url)
            st_path = os.path.join(ep_dir, "job_state.json")
            if os.path.isfile(st_path):
                with open(st_path, "r", encoding="utf-8") as f:
                    st = json.load(f)
                if not provs:
                    if st.get("dreamina", {}).get("videos") or st.get("dreamina", {}).get("voices"):
                        provs.append("dreamina")
                    if st.get("libtv", {}).get("videos"):
                        provs.append("libtv")
                if not canvas_urls:
                    for u in (st.get("dreamina", {}).get("webUrl"), st.get("libtv", {}).get("projectUrl")):
                        if u:
                            canvas_urls.append(u)

            rec_payload = {
                "book": args.book or ep["book"],
                "episode": args.episode_num or int(ep["episode"]),
                "title": args.title or ep.get("title", ""),
                "chapter": args.chapter or ep.get("chapter", ""),
                "pain_point": args.pain_point or ep.get("pain_point", ""),
                "quotes": quotes,
                "metaphors": metaphors,
                "out_dir": args.out_dir or ep_dir,
                "output_mp4": args.output or os.path.join(ep_dir, "output_final.mp4"),
                "style_lock_path": sl_abs,
                "providers": provs,
                "canvas_urls": canvas_urls,
            }
        else:
            if not args.book or not args.episode_num:
                raise SystemExit("未传 --episode 时，必须提供 --book 和 --episode-num")
            provs = [p.strip() for p in args.providers.split(",") if p.strip()]
            rec_payload = {
                "book": args.book,
                "episode": args.episode_num,
                "title": args.title or f"《{normalize_book_name(args.book)}》第{args.episode_num}期",
                "chapter": args.chapter,
                "pain_point": args.pain_point,
                "quotes": args.quotes,
                "metaphors": args.metaphors,
                "out_dir": args.out_dir,
                "output_mp4": args.output,
                "style_lock_path": args.style_lock,
                "providers": provs,
                "canvas_urls": args.canvas_url,
            }

        res = record_episode(rec_payload)
        print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

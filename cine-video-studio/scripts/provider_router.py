#!/usr/bin/env python3
"""Dual-provider (Dreamina CLI + LibTV Remote MCP) credit router and job executor."""

import argparse
import concurrent.futures
import json
import os
import subprocess
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from libtv_adapter import (
    build_libtv_mcp_handoff,
    check_libtv_ready,
    extract_tail_frame,
)

DREAMINA_CLI = os.environ.get("DREAMINA_CLI_PATH", r"C:\Users\HP\bin\dreamina-canvas.exe")

# Verified per-second rates on Dreamina (720p)
DREAMINA_RATES = {
    "seedance_2.5": 20,
    "seedance_2.5_flash": 15,
    "seedance_2.0_vip": 20,
    "seedance_2.0_fast_vip": 15,
}


def run_dreamina(args: list[str]) -> dict:
    if not os.path.isfile(DREAMINA_CLI):
        return {"ok": False, "error": {"message": f"dreamina-canvas.exe not found at {DREAMINA_CLI}"}}
    cmd = [DREAMINA_CLI] + args + ["--format", "json"]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = res.stdout.strip()
    if not out:
        return {"ok": False, "error": {"message": f"Empty output (code={res.returncode}): {res.stderr.strip()}"}}
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return {"ok": False, "error": {"message": f"Invalid JSON (code={res.returncode}): {out[:300]}"}}


def get_dreamina_credits() -> tuple[int | None, dict]:
    res = run_dreamina(["auth", "account"])
    if not res.get("ok"):
        return None, res
    avail = res.get("data", {}).get("availableCredits")
    try:
        return int(avail), res
    except (TypeError, ValueError):
        return None, res


def extract_dreamina_resource_id(wait_res: dict) -> str | None:
    data = wait_res.get("data", {})
    for key in ("resources", "items", "outputs"):
        arr = data.get(key)
        if isinstance(arr, list):
            for it in arr:
                if isinstance(it, dict) and it.get("resourceId"):
                    return it["resourceId"]

    def _walk(obj):
        if isinstance(obj, dict):
            if isinstance(obj.get("resourceId"), str) and obj["resourceId"]:
                return obj["resourceId"]
            for v in obj.values():
                r = _walk(v)
                if r:
                    return r
        elif isinstance(obj, list):
            for v in obj:
                r = _walk(v)
                if r:
                    return r
        return None

    return _walk(data)


def build_routing_plan(
    ep_data: dict,
    style_lock: dict,
    ep_dir: str,
    strategy: str,
    dreamina_model: str,
    libtv_model: str,
) -> dict:
    segments = ep_data["segments"]
    credits, _ = get_dreamina_credits()
    libtv_status = check_libtv_ready(ep_dir)

    rate = DREAMINA_RATES.get(dreamina_model, 20)
    voice_cost = len(segments) * 2
    music_cost = 6
    audio_total = voice_cost + music_cost
    video_costs = {s["key"]: int(s.get("duration", 12)) * rate for s in segments}
    total_video_cost = sum(video_costs.values())
    total_dreamina_needed = audio_total + total_video_cost

    # Decide audio routing (Lock 5: single consistent voice across whole episode)
    avail = credits if credits is not None else 0
    if avail >= voice_cost:
        voice_provider = "dreamina"
        music_provider = "dreamina" if avail >= audio_total else "local_guqin"
        rem_after_audio = avail - (voice_cost + (music_cost if music_provider == "dreamina" else 0))
    else:
        voice_provider = "libtv_mcp_tts" if libtv_status["ready"] else "dreamina_needs_credits"
        music_provider = "local_guqin"
        rem_after_audio = 0

    # Decide video routing
    segment_routes = []
    dreamina_video_cost = 0
    switched_to_libtv = False

    if credits is not None and credits >= total_dreamina_needed:
        for s in segments:
            segment_routes.append({
                "key": s["key"],
                "duration": s.get("duration", 12),
                "provider": "dreamina",
                "model": dreamina_model,
                "estimated_dreamina_credits": video_costs[s["key"]],
                "handoff_tail_from": None,
            })
        dreamina_video_cost = total_video_cost
        route_reason = f"即梦可用积分 ({avail}) 充足，全集由即梦 {dreamina_model} 一致性直出。"
    elif strategy == "segment_relay" and rem_after_audio >= min(video_costs.values()):
        rem = rem_after_audio
        prev_provider = None
        prev_key = None
        for s in segments:
            k = s["key"]
            c = video_costs[k]
            if not switched_to_libtv and rem >= c:
                rem -= c
                dreamina_video_cost += c
                prov = "dreamina"
                mdl = dreamina_model
                est = c
                handoff = None
            else:
                switched_to_libtv = True
                prov = "libtv"
                mdl = libtv_model
                est = 0
                handoff = prev_key if (prev_provider == "dreamina" and s.get("continuous_with_prev")) else None
            segment_routes.append({
                "key": k,
                "duration": s.get("duration", 12),
                "provider": prov,
                "model": mdl,
                "estimated_dreamina_credits": est,
                "handoff_tail_from": handoff,
            })
            prev_provider = prov
            prev_key = k
        route_reason = (
            f"即梦当前剩余 {avail} 积分不足全套 ({total_dreamina_needed})，已启用【分段接力】：前段消耗即梦剩余积分，后续由 LibTV Plugin Remote MCP（{libtv_model}）+ 五重一致性锁接力。"
        )
    else:
        for s in segments:
            segment_routes.append({
                "key": s["key"],
                "duration": s.get("duration", 12),
                "provider": "libtv",
                "model": libtv_model,
                "estimated_dreamina_credits": 0,
                "handoff_tail_from": None,
            })
        route_reason = (
            f"即梦当前积分 ({avail if credits is not None else '未登录/不可用'}) 不足整集视频 ({total_video_cost})，"
            f"已启用【整集切 LibTV Plugin Remote MCP】（{libtv_model}），音频保留同一声线并全套开启五重一致性锁。"
        )

    dreamina_est_total = (
        (voice_cost if voice_provider == "dreamina" else 0)
        + (music_cost if music_provider == "dreamina" else 0)
        + dreamina_video_cost
    )

    return {
        "strategy": strategy,
        "dreamina_available_credits": credits,
        "dreamina_auth_ok": credits is not None,
        "libtv_ready": libtv_status["ready"],
        "libtv_mode": libtv_status["mode"],
        "libtv_status": libtv_status,
        "route_reason": route_reason,
        "audio": {
            "voice_provider": voice_provider,
            "voice_model": style_lock.get("voice", {}).get("model", "seedtts3"),
            "voice_estimated_credits": voice_cost if voice_provider == "dreamina" else 0,
            "music_provider": music_provider,
            "music_estimated_credits": music_cost if music_provider == "dreamina" else 0,
        },
        "segments": segment_routes,
        "dreamina_estimated_total_credits": dreamina_est_total,
    }


def _load_or_init_state(state_path: str) -> dict:
    if os.path.isfile(state_path):
        with open(state_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "dreamina": {"projectId": "", "frames": {}, "voices": {}, "music": {}, "videos": {}},
        "libtv": {"mode": "remote_mcp", "projectId": "", "videos": {}},
    }


def _save_state(state_path: str, st: dict):
    with open(state_path, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=2)


def write_libtv_handoff_file(ep_dir: str, ep_data: dict, style_lock: dict, plan: dict, l_model: str, tail_frames: dict[str, str] | None = None) -> str | None:
    l_routes = [s for s in plan["segments"] if s["provider"] == "libtv"]
    if not l_routes:
        return None
    seg_map = {s["key"]: s for s in ep_data["segments"]}
    handoff = build_libtv_mcp_handoff(
        libtv_routes=l_routes,
        seg_map=seg_map,
        style_lock=style_lock,
        frames_dir=os.path.join(ep_dir, "frames"),
        out_dir=os.path.join(ep_dir, "assets_libtv"),
        build_dir=os.path.join(ep_dir, "build"),
        libtv_model=l_model,
        tail_frames=tail_frames,
    )
    h_path = os.path.join(ep_dir, "libtv_mcp_handoff.json")
    with open(h_path, "w", encoding="utf-8") as f:
        json.dump(handoff, f, ensure_ascii=False, indent=2)
    return h_path


def execute_plan(ep_path: str, ep_data: dict, style_lock: dict, plan: dict, l_model: str, credit_ceiling: int | None):
    ep_dir = os.path.dirname(os.path.abspath(ep_path))
    frames_dir = os.path.join(ep_dir, "frames")
    d_dir = os.path.join(ep_dir, "assets_dreamina")
    l_dir = os.path.join(ep_dir, "assets_libtv")
    b_dir = os.path.join(ep_dir, "build")
    os.makedirs(d_dir, exist_ok=True)
    os.makedirs(l_dir, exist_ok=True)
    os.makedirs(b_dir, exist_ok=True)

    state_path = os.path.join(ep_dir, "job_state.json")
    st = _load_or_init_state(state_path)

    need_dreamina = plan["dreamina_estimated_total_credits"] > 0
    l_routes = [s for s in plan["segments"] if s["provider"] == "libtv"]
    need_libtv = len(l_routes) > 0

    if need_libtv and not plan["libtv_ready"]:
        raise SystemExit(f"路由包含 LibTV 镜头，但 LibTV Plugin 未就绪：{plan['libtv_status']['reason']}")

    if plan["audio"]["voice_provider"] == "dreamina_needs_credits":
        raise SystemExit("即梦余额不足以支付旁白，且 LibTV Remote MCP 未就绪，请检查配置。")

    if need_dreamina:
        if credit_ceiling is None:
            raise SystemExit(
                f"本次执行需消耗即梦约 {plan['dreamina_estimated_total_credits']} 积分。"
                f"请先向用户确认，再显式传入 --credit-ceiling <批准上限> 执行。"
            )
        if credit_ceiling < plan["dreamina_estimated_total_credits"]:
            raise SystemExit(
                f"批准上限 ({credit_ceiling}) 低于预计消耗 ({plan['dreamina_estimated_total_credits']})，已安全中止。"
            )

    seg_map = {s["key"]: s for s in ep_data["segments"]}
    d_routes = [s for s in plan["segments"] if s["provider"] == "dreamina"]

    # ---- Phase 1: Dreamina CLI tasks ----
    if need_dreamina:
        pid = st["dreamina"].get("projectId") or ep_data.get("dreamina_project_id", "")
        if not pid:
            c_res = run_dreamina(["canvas", "create", ep_data.get("title", "读书分享"), "--use", "--non-interactive"])
            if not c_res.get("ok"):
                raise RuntimeError(f"Dreamina canvas create failed: {c_res}")
            pid = c_res["data"]["project"]["projectId"]
            st["dreamina"]["projectId"] = pid
            st["dreamina"]["webUrl"] = c_res["data"]["project"].get("webUrl", "")
            _save_state(state_path, st)

        needed_frames = set()
        for r in d_routes:
            sp = seg_map[r["key"]]
            if sp.get("first_frame"):
                needed_frames.add(sp["first_frame"])
            if sp.get("last_frame"):
                needed_frames.add(sp["last_frame"])

        for fname in sorted(needed_frames):
            if fname in st["dreamina"]["frames"]:
                continue
            fpath = os.path.join(frames_dir, fname)
            if not os.path.isfile(fpath):
                raise FileNotFoundError(f"缺少关键帧原画: {fpath}")
            up = run_dreamina(["resource", "upload", "--project-id", pid, "--file", fpath, "--name", fname])
            if not up.get("ok"):
                raise RuntimeError(f"Upload failed for {fname}: {up}")
            rid = up["data"]["resourceId"]
            nd = run_dreamina([
                "node", "create", "image", "--project-id", pid, "--title", f"原画_{fname}",
                "--resource-id", rid, "--import-kind", "local_upload", "--non-interactive",
            ])
            if not nd.get("ok"):
                raise RuntimeError(f"Create image node failed for {fname}: {nd}")
            st["dreamina"]["frames"][fname] = {"resourceId": rid, "nodeId": nd["data"]["node"]["nodeId"]}
            _save_state(state_path, st)

        pending_nodes = []
        v_cfg = style_lock.get("voice", {})
        if plan["audio"]["voice_provider"] == "dreamina":
            for s in ep_data["segments"]:
                k = s["key"]
                rec = st["dreamina"]["voices"].setdefault(k, {})
                if rec.get("status") == "succeeded" and os.path.isfile(rec.get("localPath", "")):
                    continue
                if not rec.get("nodeId"):
                    nd = run_dreamina([
                        "node", "create", "audio", "--project-id", pid, "--title", f"旁白_{k}",
                        "--mode", "tts", "--model", v_cfg.get("model", "seedtts3"),
                        "--voice-id", v_cfg.get("voice_id", "7595864320450236969"),
                        "--prompt", s["narration"], "--non-interactive",
                    ])
                    if not nd.get("ok"):
                        raise RuntimeError(f"Create voice draft {k} failed: {nd}")
                    rec["nodeId"] = nd["data"]["node"]["nodeId"]
                    rec["submitId"] = str(uuid.uuid4())
                    _save_state(state_path, st)
                pending_nodes.append(("voice", k, rec, os.path.join(d_dir, f"VOICE_{k}.mp3")))

        if plan["audio"]["music_provider"] == "dreamina":
            m_cfg = style_lock.get("music", {})
            rec = st["dreamina"]["music"]
            if not (rec.get("status") == "succeeded" and os.path.isfile(rec.get("localPath", ""))):
                if not rec.get("nodeId"):
                    nd = run_dreamina([
                        "node", "create", "audio", "--project-id", pid, "--title", "配乐_禅意纯音乐",
                        "--mode", "music", "--model", m_cfg.get("model", "seed_music_1.0"),
                        "--duration", str(m_cfg.get("duration", 130)),
                        "--prompt", m_cfg.get("prompt", "极简古琴纯音乐"), "--non-interactive",
                    ])
                    if not nd.get("ok"):
                        raise RuntimeError(f"Create music draft failed: {nd}")
                    rec["nodeId"] = nd["data"]["node"]["nodeId"]
                    rec["submitId"] = str(uuid.uuid4())
                    _save_state(state_path, st)
                pending_nodes.append(("music", "BGM", rec, os.path.join(d_dir, "BGM.mp3")))

        ratio = ep_data.get("routing", {}).get("ratio", "9:16")
        res_str = ep_data.get("routing", {}).get("resolution", "720p")
        m_pref = style_lock.get("motion_style_prefix", "")
        for r in d_routes:
            k = r["key"]
            sp = seg_map[k]
            rec = st["dreamina"]["videos"].setdefault(k, {})
            if rec.get("status") == "succeeded" and os.path.isfile(rec.get("localPath", "")):
                continue
            if not rec.get("nodeId"):
                args = [
                    "node", "create", "video", "--project-id", pid, "--title", sp.get("title", k),
                    "--mode", "first_last_frame", "--model", r["model"],
                    "--ratio", ratio, "--resolution", res_str,
                    "--duration", str(sp.get("duration", 12)), "--count", "1",
                    "--prompt", f"{m_pref}，{sp['motion_prompt']}",
                    "--ref", f"node:{st['dreamina']['frames'][sp['first_frame']]['nodeId']}",
                ]
                if sp.get("last_frame"):
                    args += ["--ref", f"node:{st['dreamina']['frames'][sp['last_frame']]['nodeId']}"]
                args.append("--non-interactive")
                nd = run_dreamina(args)
                if not nd.get("ok"):
                    raise RuntimeError(f"Create video draft {k} failed: {nd}")
                rec["nodeId"] = nd["data"]["node"]["nodeId"]
                rec["submitId"] = str(uuid.uuid4())
                _save_state(state_path, st)
            pending_nodes.append(("video", k, rec, os.path.join(d_dir, f"VIDEO_{k}.mp4")))

        to_submit = [item for item in pending_nodes if not item[2].get("submitted")]
        if to_submit:
            conf_args = ["node", "confirm", "--project-id", pid, "--credit-ceiling", str(credit_ceiling), "--non-interactive"]
            for _, _, rec, _ in to_submit:
                conf_args += ["--node-id", rec["nodeId"]]
            conf = run_dreamina(conf_args)
            if not conf.get("ok"):
                raise RuntimeError(f"Dreamina node confirm failed: {conf}")
            token = conf["data"].get("creditConfirmationToken") or conf["data"].get("token")
            if not token:
                raise RuntimeError("Missing credit confirmation token")

            run_args = ["node", "run", "--project-id", pid, "--credit-token", token, "--non-interactive"]
            for _, _, rec, _ in to_submit:
                run_args += ["--node-id", rec["nodeId"], "--submit-id", rec["submitId"]]
            run_res = run_dreamina(run_args)
            if not run_res.get("ok"):
                raise RuntimeError(f"Dreamina node run failed: {run_res}")
            for _, _, rec, _ in to_submit:
                rec["submitted"] = True
            _save_state(state_path, st)

        def _wait_dl(item):
            kind, k, rec, out_p = item
            w = run_dreamina(["operation", "wait", rec["submitId"], "--project-id", pid, "--timeout", "18m"])
            if not w.get("ok"):
                return kind, k, False, None, w
            rid = extract_dreamina_resource_id(w)
            if not rid:
                return kind, k, False, None, "missing resourceId"
            dl = run_dreamina(["resource", "download", rid, "--project-id", pid, "--output", out_p])
            if not dl.get("ok"):
                return kind, k, False, rid, dl
            return kind, k, True, rid, out_p

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            for kind, k, ok, rid, payload in ex.map(_wait_dl, pending_nodes):
                if kind == "voice":
                    rec = st["dreamina"]["voices"][k]
                elif kind == "music":
                    rec = st["dreamina"]["music"]
                else:
                    rec = st["dreamina"]["videos"][k]
                if ok:
                    rec["selectedResourceId"] = rid
                    rec["localPath"] = payload
                    rec["status"] = "succeeded"
                    print(f"[DREAMINA OK] {kind}:{k} -> {payload}", flush=True)
                else:
                    rec["status"] = "failed"
                    print(f"[DREAMINA ERR] {kind}:{k} -> {payload}", flush=True)
                _save_state(state_path, st)

    # ---- Phase 2: LibTV Remote MCP Handoff (Lock 2 tail-frame extraction) ----
    if need_libtv:
        tail_frames = {}
        missing_libtv = []
        for r in l_routes:
            k = r["key"]
            target_mp4 = os.path.join(l_dir, f"VIDEO_{k}.mp4")
            if r.get("handoff_tail_from"):
                prev_k = r["handoff_tail_from"]
                prev_vid = st["dreamina"]["videos"].get(prev_k, {}).get("localPath")
                if prev_vid and os.path.isfile(prev_vid):
                    tail_jpg = extract_tail_frame(prev_vid, os.path.join(b_dir, f"tail_{prev_k}.jpg"))
                    tail_frames[k] = tail_jpg
                    print(f"[LOCK-2 HANDOFF] Extracted {prev_k} tail frame -> {tail_jpg}", flush=True)
            if not (os.path.isfile(target_mp4) and os.path.getsize(target_mp4) > 20_000):
                missing_libtv.append(k)

        h_path = write_libtv_handoff_file(ep_dir, ep_data, style_lock, plan, l_model, tail_frames)
        if missing_libtv:
            print(
                f"\n[LIBTV REMOTE MCP HANDOFF] 待通过 LibTV Remote MCP 生成的镜头: {missing_libtv}\n"
                f"蓝图已写入: {h_path}\n"
                f"请 Agent 按蓝图调用 LibTV MCP 工具链: doctor -> target_project -> upload_media -> "
                f"generate_video(startFrameNode/endFrameNode) -> 下载至各镜头 target_local_mp4，随后执行 render_book_video.py。",
                flush=True,
            )
            return

    print(f"All planned media assets ready. State saved to {state_path}")


def main():
    parser = argparse.ArgumentParser(description="Dual-provider router for Dreamina CLI & LibTV Remote MCP")
    parser.add_argument("--episode", required=True, help="episode.json path")
    parser.add_argument("--mode", choices=["plan", "execute"], default="plan")
    parser.add_argument("--strategy", choices=["episode_fallback", "segment_relay"], default="")
    parser.add_argument("--dreamina-model", default="")
    parser.add_argument("--libtv-model", default="")
    parser.add_argument("--credit-ceiling", type=int, default=None)
    args = parser.parse_args()

    ep_path = os.path.abspath(args.episode)
    ep_dir = os.path.dirname(ep_path)
    with open(ep_path, "r", encoding="utf-8") as f:
        ep_data = json.load(f)

    sl_rel = ep_data.get("style_lock_path", "style_lock.json")
    sl_path = sl_rel if os.path.isabs(sl_rel) else os.path.join(ep_dir, sl_rel)
    with open(sl_path, "r", encoding="utf-8") as f:
        style_lock = json.load(f)

    routing_cfg = ep_data.get("routing", {})
    strategy = args.strategy or routing_cfg.get("strategy", "episode_fallback")
    d_model = args.dreamina_model or routing_cfg.get("dreamina_video_model", "seedance_2.5")
    l_model = args.libtv_model or routing_cfg.get("libtv_video_model", "Seedance 2.5")

    plan = build_routing_plan(ep_data, style_lock, ep_dir, strategy, d_model, l_model)
    handoff_path = write_libtv_handoff_file(ep_dir, ep_data, style_lock, plan, l_model)
    if handoff_path:
        plan["libtv_mcp_handoff_path"] = handoff_path

    plan_path = os.path.join(ep_dir, "routing_plan.json")
    with open(plan_path, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=2)

    print(json.dumps(plan, ensure_ascii=False, indent=2))
    if args.mode == "execute":
        execute_plan(ep_path, ep_data, style_lock, plan, l_model, args.credit_ceiling)


if __name__ == "__main__":
    main()

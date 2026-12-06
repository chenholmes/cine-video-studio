#!/usr/bin/env python3
"""Adapter for official LibTV Plugin (Remote MCP) and cross-platform consistency handoff."""

import json
import os
import subprocess

DEFAULT_MCP_CONFIG = r"C:\Users\HP\.gemini\config\mcp_config.json"
DEFAULT_LIBTV_USE_SKILL = r"C:\Users\HP\.agents\skills\libtv-use\SKILL.md"


class LibTVError(RuntimeError):
    """Raised when LibTV Remote MCP preparation or tail-frame extraction fails."""


def resolve_mcp_config_path() -> str:
    env_p = os.environ.get("ANTIGRAVITY_MCP_CONFIG", "").strip()
    return os.path.abspath(env_p) if env_p else DEFAULT_MCP_CONFIG


def check_libtv_ready(env_dir: str | None = None) -> dict:
    """Check whether LibTV Remote MCP (mcp_config.json) and libtv-use skill are configured."""
    mcp_path = resolve_mcp_config_path()
    mcp_url = ""
    mcp_configured = False
    if os.path.isfile(mcp_path):
        try:
            with open(mcp_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            libtv_srv = cfg.get("mcpServers", {}).get("libtv", {})
            mcp_url = (libtv_srv.get("url") or libtv_srv.get("serverUrl") or "").strip()
            mcp_configured = bool(mcp_url)
        except Exception:
            mcp_configured = False

    skill_installed = os.path.isfile(DEFAULT_LIBTV_USE_SKILL)
    ready = mcp_configured and skill_installed

    if not mcp_configured:
        reason = f"未在 {mcp_path} 中检测到 mcpServers.libtv.url"
    elif not skill_installed:
        reason = f"未安装官方 libtv-use Skill ({DEFAULT_LIBTV_USE_SKILL})"
    else:
        reason = "ready (Remote MCP + OAuth, 首次使用请在 MCP Servers 菜单完成 LibTV 账户授权)"

    return {
        "ready": ready,
        "mode": "remote_mcp",
        "mcp_config_path": mcp_path,
        "mcp_url": mcp_url,
        "skill_installed": skill_installed,
        "reason": reason,
    }


def extract_tail_frame(video_path: str, out_jpg: str) -> str:
    """Extract the final clear frame of a clip via ffmpeg for seamless cross-platform handoff."""
    os.makedirs(os.path.dirname(os.path.abspath(out_jpg)), exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-sseof", "-0.12", "-i", video_path,
            "-frames:v", "1", "-q:v", "2", out_jpg,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if not os.path.isfile(out_jpg) or os.path.getsize(out_jpg) < 1000:
        raise LibTVError(f"Failed to extract tail frame from {video_path}")
    return out_jpg


def build_libtv_mcp_handoff(
    libtv_routes: list[dict],
    seg_map: dict,
    style_lock: dict,
    frames_dir: str,
    out_dir: str,
    build_dir: str,
    libtv_model: str = "Seedance 2.5",
    tail_frames: dict[str, str] | None = None,
) -> dict:
    """Build an actionable Remote MCP execution blueprint for all segments routed to LibTV."""
    status = check_libtv_ready()
    tail_frames = tail_frames or {}
    motion_prefix = style_lock.get("motion_style_prefix", "")
    protagonist = style_lock.get("protagonist_anchor", "")

    items = []
    for r in libtv_routes:
        k = r["key"]
        sp = seg_map[k]
        first_fname = sp.get("first_frame")
        last_fname = sp.get("last_frame")
        first_local = os.path.join(frames_dir, first_fname) if first_fname else ""
        last_local = os.path.join(frames_dir, last_fname) if last_fname else ""

        handoff_from = r.get("handoff_tail_from")
        actual_tail = tail_frames.get(k, "")
        planned_tail = actual_tail or (
            os.path.join(build_dir, f"tail_{handoff_from}.jpg") if handoff_from else ""
        )
        effective_start = actual_tail if (actual_tail and os.path.isfile(actual_tail)) else first_local
        target_mp4 = os.path.join(out_dir, f"VIDEO_{k}.mp4")

        items.append({
            "key": k,
            "title": sp.get("title", k),
            "duration": int(sp.get("duration", 12)),
            "ratio": "9:16",
            "resolution": "720p",
            "model_preference": [r.get("model") or libtv_model, "Seedance 2.0", "Kling 3.0", "Wan 2.6"],
            "first_frame_local": effective_start,
            "last_frame_local": last_local,
            "handoff_tail_from": handoff_from,
            "handoff_tail_frame_local": planned_tail or None,
            "handoff_tail_ready": bool(actual_tail and os.path.isfile(actual_tail)),
            "target_local_mp4": target_mp4,
            "already_downloaded": os.path.isfile(target_mp4) and os.path.getsize(target_mp4) > 20_000,
            "prompt": f"{motion_prefix}，{protagonist}。{sp.get('motion_prompt', '')}",
            "mcp_call_hint": {
                "step_1_upload": "upload_ticket -> upload bytes -> upload_complete -> upload_media",
                "step_2_model": f"search_models / get_model('{r.get('model') or libtv_model}')",
                "step_3_generate": "generate_video(intent='first_last_frame', startFrameNode=<startNode>, endFrameNode=<endNode_if_any>)",
                "step_4_verify_download": f"inspect_media -> prepare_project_delivery -> save to {target_mp4}",
            },
        })

    return {
        "mode": "remote_mcp",
        "mcp_url": status.get("mcp_url", "https://mcp.liblib.tv/mcp"),
        "libtv_ready": status["ready"],
        "workflow": [
            "doctor",
            "list_projects / target_project / create_project",
            "list_characters / save_character (optional Lock 1 anchor)",
            "upload_ticket -> upload bytes -> upload_complete -> upload_media",
            "search_models / get_model",
            "generate_video (with startFrameNode & endFrameNode)",
            "inspect_media -> prepare_project_delivery",
        ],
        "character_lock": {
            "protagonist_anchor": protagonist,
            "recommended_tools": ["list_characters", "save_character"],
        },
        "segments": items,
    }

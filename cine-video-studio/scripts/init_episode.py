#!/usr/bin/env python3
"""Initialize a new book-sharing video episode workspace with custom style presets, anti-duplication & depth constraints."""

import argparse
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from book_memory import check_book_conflicts, get_book_history

STYLE_PRESETS = {
    "neo_ink": {
        "style_id": "neo_ink",
        "style_name": "新中式水墨留白",
        "art_style_prefix": (
            "新中式水墨动画风格，现代治愈绘本感，9:16竖屏，宣纸肌理质感，"
            "低饱和青灰与墨黑色调，点缀一抹暖金色微光，电影级光影构图，高级留白，无文字水印"
        ),
        "protagonist_anchor": (
            "穿宽松深青色现代卫衣的年轻男子背影或侧影，极简国风动画线条，全程不露正脸"
        ),
        "motion_style_prefix": "新中式水墨动画电影质感，流体笔触自然连贯，动作舒缓克制",
        "overlay_effect": "rain_mist",
        "color_grade": {"contrast": 1.02, "saturation": 0.96},
        "concept_palette": {"bg": [16, 22, 26], "fg": [242, 237, 226], "accent": [198, 152, 84], "muted": [86, 102, 112]},
        "music": {
            "model": "seed_music_1.0",
            "duration": 130,
            "fallback_mood": "guqin",
            "prompt": (
                "极简中国传统古琴与柔和竹萧纯音乐，无任何歌声人声，空灵舒缓、低沉克制、"
                "带有深夜静谧与思想沉淀的禅意氛围，留白感强，适合国学哲学旁白背景音乐。"
            ),
        },
        "typography": {
            "mode": "vertical_seal",
            "subtitle_font": r"C:\Windows\Fonts\simfang.ttf",
            "quote_font": r"C:\Windows\Fonts\simkai.ttf",
            "seal_char": "道",
            "accent_color": [188, 56, 48],
        },
    },
    "oil_chiaroscuro": {
        "style_id": "oil_chiaroscuro",
        "style_name": "古典明暗油画",
        "art_style_prefix": (
            "古典厚涂油画风格，伦勃朗明暗对照光影（Chiaroscuro），9:16竖屏，亚麻画布笔触肌理，"
            "深棕琥珀与暖烛光冷暖对比，电影级深邃纵深构图，顶部留白适合排版，无文字水印"
        ),
        "protagonist_anchor": (
            "身穿深色羊毛大衣的思想者背影或半侧影，古典油画厚涂笔触，全程不露正脸"
        ),
        "motion_style_prefix": "古典油画光影缓慢流转，烛光微颤与空气浮尘，镜头极度沉稳克制",
        "overlay_effect": "warm_dust",
        "color_grade": {"contrast": 1.04, "saturation": 0.94},
        "concept_palette": {"bg": [22, 18, 15], "fg": [240, 232, 214], "accent": [212, 162, 86], "muted": [108, 92, 76]},
        "music": {
            "model": "seed_music_1.0",
            "duration": 130,
            "fallback_mood": "piano_drone",
            "prompt": (
                "极简深沉的大提琴独奏与低音柔和钢琴纯音乐，无人声，带有西方古典哲学思辨与深夜书房的沉静张力，"
                "克制留白，适合深度思想解读旁白。"
            ),
        },
        "typography": {
            "mode": "editorial_serif",
            "subtitle_font": r"C:\Windows\Fonts\simsun.ttc",
            "quote_font": r"C:\Windows\Fonts\simsun.ttc",
            "seal_char": "",
            "accent_color": [212, 168, 96],
        },
    },
    "film_noir": {
        "style_id": "film_noir",
        "style_name": "低饱和电影胶片",
        "art_style_prefix": (
            "35mm电影胶片纪实摄影感，低饱和冷灰青与暖灯微光对比，9:16竖屏，浅景深电影镜头，"
            "细腻胶片颗粒与雨夜空气湿度，极简克制构图，留足画面呼吸空间，无文字水印"
        ),
        "protagonist_anchor": (
            "穿深灰风衣的现代独行者背影或剪影，电影级背光轮廓，全程不露正脸"
        ),
        "motion_style_prefix": "真实35mm电影长镜头缓慢推拉，空气微光与自然景深变化，冷静克制",
        "overlay_effect": "film_grain_dust",
        "color_grade": {"contrast": 1.03, "saturation": 0.90},
        "concept_palette": {"bg": [16, 18, 22], "fg": [238, 238, 235], "accent": [196, 164, 114], "muted": [94, 102, 112]},
        "music": {
            "model": "seed_music_1.0",
            "duration": 130,
            "fallback_mood": "piano_drone",
            "prompt": (
                "现代电影氛围配乐，极简弱音钢琴与温暖低频合成器铺底，无人声，冷静、深邃、理性克制，"
                "适合心理学与现代哲学深度解读旁白。"
            ),
        },
        "typography": {
            "mode": "modern_clean",
            "subtitle_font": r"C:\Windows\Fonts\msyh.ttc",
            "quote_font": r"C:\Windows\Fonts\msyh.ttc",
            "seal_char": "",
            "accent_color": [218, 184, 126],
        },
    },
    "minimal_editorial": {
        "style_id": "minimal_editorial",
        "style_name": "极简杂志插画",
        "art_style_prefix": (
            "极简现代编辑插画风格（纽约客杂志高级插画感），9:16竖屏，莫兰迪哑光纸感色块，"
            "克制建筑几何光影构图，大面积干净呼吸留白，智性高级感，无文字水印"
        ),
        "protagonist_anchor": (
            "极简几何剪影般的现代人物背影，克制色块线条，全程不露正脸"
        ),
        "motion_style_prefix": "极简绘本插画柔和光影位移，平缓呼吸感运镜，干净克制",
        "overlay_effect": "soft_glow",
        "color_grade": {"contrast": 1.01, "saturation": 0.95},
        "concept_palette": {"bg": [28, 31, 36], "fg": [244, 240, 232], "accent": [216, 146, 108], "muted": [112, 118, 128]},
        "music": {
            "model": "seed_music_1.0",
            "duration": 130,
            "fallback_mood": "piano_drone",
            "prompt": (
                "极简现代 Ambient 氛围电子与轻柔电钢琴纯音乐，无人声，理性、通透、富有思考节奏感，"
                "适合认知科学与反常识思维深度解读旁白。"
            ),
        },
        "typography": {
            "mode": "modern_clean",
            "subtitle_font": r"C:\Windows\Fonts\msyh.ttc",
            "quote_font": r"C:\Windows\Fonts\msyh.ttc",
            "seal_char": "",
            "accent_color": [216, 146, 108],
        },
    },
    "cyber_dusk": {
        "style_id": "cyber_dusk",
        "style_name": "赛博雨夜孤影",
        "art_style_prefix": (
            "克制赛博雨夜电影动画风格，9:16竖屏，深靛蓝与湿润柏油路面冷青暖琥珀倒影，"
            "雨雾弥漫的高空城市建筑构图，孤独冷峻的未来哲学氛围，无文字水印"
        ),
        "protagonist_anchor": (
            "穿黑色机能长外套站在雨夜天台的独行者背影，霓虹轮廓背光，全程不露正脸"
        ),
        "motion_style_prefix": "赛博雨夜电影慢镜头，细雨飘落与远处城市微光倒影晃动，冷峻克制",
        "overlay_effect": "neon_rain",
        "color_grade": {"contrast": 1.05, "saturation": 0.96},
        "concept_palette": {"bg": [11, 16, 28], "fg": [230, 240, 248], "accent": [94, 208, 226], "muted": [72, 92, 124]},
        "music": {
            "model": "seed_music_1.0",
            "duration": 130,
            "fallback_mood": "piano_drone",
            "prompt": (
                "深空氛围电子与极简低频脉冲合成器纯音乐，无人声，带有雨夜未来城市与理性审视的冷峻质感，"
                "适合科技哲学与现代人性解读旁白。"
            ),
        },
        "typography": {
            "mode": "modern_clean",
            "subtitle_font": r"C:\Windows\Fonts\msyh.ttc",
            "quote_font": r"C:\Windows\Fonts\msyh.ttc",
            "seal_char": "",
            "accent_color": [94, 208, 226],
        },
    },
}

DEFAULT_VOICE = {
    "provider": "dreamina",
    "model": "seedtts3",
    "voice_id": "7595864320450236969",
    "voice_name": "沉稳解说Pro",
}


def build_style_lock(
    series: str,
    style_key: str,
    custom_style: str,
    typography_override: str,
    overlay_override: str,
    seal_char: str,
    inherit_src: str,
) -> tuple[dict, str | None]:
    used_inherit = None
    # Explicit --style or --custom-style overrides inherited book style
    if style_key or custom_style:
        base_key = style_key if style_key in STYLE_PRESETS else "film_noir"
        sl = copy.deepcopy(STYLE_PRESETS[base_key])
        if custom_style:
            sl["style_id"] = "custom"
            sl["style_name"] = "自定义视觉风格"
            sl["art_style_prefix"] = f"{custom_style.strip()}，9:16竖屏，电影级构图与光影层次，高级留白，无文字水印"
            sl["motion_style_prefix"] = f"{custom_style.strip()}，镜头运动缓慢克制，光影自然连贯"
            sl["protagonist_anchor"] = "画面中不露正脸的观察者背影或侧影，自然融入当前视觉风格"
    elif inherit_src and os.path.isfile(inherit_src):
        with open(inherit_src, "r", encoding="utf-8") as f:
            sl = json.load(f)
        used_inherit = inherit_src
    else:
        sl = copy.deepcopy(STYLE_PRESETS["neo_ink"])

    sl["series_name"] = series
    sl.setdefault("voice", copy.deepcopy(DEFAULT_VOICE))
    sl.setdefault("overlay_effect", "warm_dust")
    sl.setdefault("color_grade", {"contrast": 1.02, "saturation": 0.96})
    sl.setdefault("typography", copy.deepcopy(STYLE_PRESETS["neo_ink"]["typography"]))

    if typography_override:
        sl["typography"]["mode"] = typography_override
        if typography_override == "editorial_serif":
            sl["typography"]["subtitle_font"] = r"C:\Windows\Fonts\simsun.ttc"
            sl["typography"]["quote_font"] = r"C:\Windows\Fonts\simsun.ttc"
        elif typography_override == "modern_clean":
            sl["typography"]["subtitle_font"] = r"C:\Windows\Fonts\msyh.ttc"
            sl["typography"]["quote_font"] = r"C:\Windows\Fonts\msyh.ttc"
        elif typography_override == "vertical_seal":
            sl["typography"]["subtitle_font"] = r"C:\Windows\Fonts\simfang.ttf"
            sl["typography"]["quote_font"] = r"C:\Windows\Fonts\simkai.ttf"

    if overlay_override:
        sl["overlay_effect"] = overlay_override
    if seal_char:
        sl["typography"]["seal_char"] = seal_char[:1]

    return sl, used_inherit


def build_template_segments(book: str, chapter: str, quotes: list[str], metaphors: list[str]):
    """Create a 6-segment depth-oriented starter template following the 5-step philosophical rubric."""
    q_main = quotes[0] if quotes else "【填写原著核心深层句】"
    q_sub = quotes[1] if len(quotes) > 1 else q_main
    m_hint = metaphors[0] if metaphors else "精准可视化抽象哲学因果的物理/自然意象"
    return [
        {
            "key": "V01",
            "title": "V01_反常识破题",
            "first_frame": "S01.jpg",
            "last_frame": "S02.jpg",
            "duration": 14,
            "continuous_with_prev": False,
            "render_mode": "ai_video",
            "camera_motion": "zoom_in",
            "motion_prompt": "冷峻克制氛围中紧绷、失衡或对抗感强烈的开场意象，镜头缓推。",
            "narration": f"【第1步·破题】戳破大众对《{book}》{chapter}最常见、最浅薄的流俗误读，制造认知反差。",
            "subtitles": [
                f"【第1步·破题】戳破大众对《{book}》{chapter}的常见误读",
            ],
            "quote": None,
            "quote_window": None,
        },
        {
            "key": "V02",
            "title": "V02_原著深层语境",
            "first_frame": "S03.jpg",
            "last_frame": "S04.jpg",
            "duration": 15,
            "continuous_with_prev": False,
            "render_mode": "ai_video",
            "camera_motion": "pan_right",
            "motion_prompt": f"{m_hint}，由冲突画面切入原著核心物理意象，上方留白纯净。",
            "narration": f"【第2步·溯源】引出《{book}》原文常被忽略的深层上下文，还原思想家的真正锐度。",
            "subtitles": [
                f"【第2步·溯源】还原《{book}》常被忽略的深层原文语境",
            ],
            "quote": q_main,
            "quote_window": [3.5, 13.5],
        },
        {
            "key": "V03",
            "title": "V03_解构人性陷阱",
            "first_frame": "S05.jpg",
            "last_frame": "S06.jpg",
            "duration": 15,
            "continuous_with_prev": True,
            "render_mode": "ai_video",
            "camera_motion": "zoom_out",
            "motion_prompt": "展示因果翻转与势能流向的具象动态演变，克制精准。",
            "narration": "【第3步·解构上】讲清为什么普通人的直觉做法会掉进反噬陷阱（底层因果或辩证悖论）。",
            "subtitles": [
                "【第3步·解构】拆解直觉做法为何导致反噬的底层因果",
            ],
            "quote": None,
            "quote_window": None,
        },
        {
            "key": "V04",
            "title": "V04_规律与势能反转",
            "first_frame": "S07.jpg",
            "last_frame": None,
            "duration": 12,
            "continuous_with_prev": True,
            "render_mode": "ai_video",
            "concept_effect": "coordinate_shift",
            "camera_motion": "drift_up",
            "motion_prompt": "高光意象延时演化，展现低位聚势、虚空致用或跳出旧坐标系的结构力量。",
            "narration": "【第3步·解构下】点明原著规律背后的真正力量来源，不喊口号，直击本质。",
            "subtitles": [
                "【第3步·解构】点明经典规律背后真正的结构性力量",
            ],
            "quote": None,
            "quote_window": None,
        },
        {
            "key": "V05",
            "title": "V05_现实维度升维",
            "first_frame": "S08.jpg",
            "last_frame": "S09.jpg",
            "duration": 14,
            "continuous_with_prev": False,
            "render_mode": "ai_video",
            "camera_motion": "pan_left",
            "motion_prompt": "观察者背影从闭塞境遇步入开阔明朗空间，动作笃定从容。",
            "narration": "【第4步·升维】落回现代人的评价体系、权力博弈或边界困境，给出跳出原坐标系的高维视角。",
            "subtitles": [
                "【第4步·升维】给出跳出他人评价坐标系的高维认知视角",
            ],
            "quote": q_sub,
            "quote_window": [3.0, 12.5],
        },
        {
            "key": "V06",
            "title": "V06_冷静哲学余韵",
            "first_frame": "S10.jpg",
            "last_frame": "S11.jpg",
            "duration": 12,
            "continuous_with_prev": True,
            "render_mode": "ai_video",
            "camera_motion": "breathe",
            "motion_prompt": "清晨或开阔远景，镜头平稳拉远，留足思考与余韵空间。",
            "narration": "【第5步·余韵】用一句冷静、克制、耐人寻味的清醒洞察收尾（严禁廉价鸡汤与求赞）。",
            "subtitles": [
                "【第5步·余韵】冷静克制的哲学洞察收束全篇",
            ],
            "quote": None,
            "quote_window": None,
        },
    ]


def main():
    parser = argparse.ArgumentParser(description="Initialize a book-share video episode workspace")
    parser.add_argument("--series", required=True, help="系列名称，如：经典深度解读")
    parser.add_argument("--episode", type=int, default=0, help="期数编号（省略或传 0 时按同书历史自动递增）")
    parser.add_argument("--book", required=True, help="书名，如：道德经")
    parser.add_argument("--chapter", default="", help="章节或副标题，如：第二十二章 · 曲则全")
    parser.add_argument("--pain-point", default="", help="现代情绪/生活痛点切入点")
    parser.add_argument("--misconception", default="", help="本期要戳破的大众浅层误读")
    parser.add_argument("--mechanism", default="", help="核心底层因果机制或哲学辩证逻辑")
    parser.add_argument("--quotes", nargs="*", default=[], help="核心原文金句列表（用于防重检查）")
    parser.add_argument("--metaphors", nargs="*", default=[], help="核心视觉意象列表（用于防重检查）")
    parser.add_argument("--out-dir", required=True, help="本期工程输出目录")
    parser.add_argument(
        "--style",
        default="",
        choices=["", "neo_ink", "oil_chiaroscuro", "film_noir", "minimal_editorial", "cyber_dusk", "custom"],
        help="视觉风格预设（留空则继承同书上一期或默认 neo_ink；传值可随时切换新风格）",
    )
    parser.add_argument("--custom-style", default="", help="自定义任意视觉风格描述（覆盖默认水墨风）")
    parser.add_argument(
        "--typography",
        default="",
        choices=["", "vertical_seal", "editorial_serif", "modern_clean"],
        help="可选覆盖金句排版模式",
    )
    parser.add_argument(
        "--overlay",
        default="",
        choices=["", "rain_mist", "warm_dust", "film_grain_dust", "soft_glow", "neon_rain", "none"],
        help="可选覆盖本地 2.5D 氛围动态层",
    )
    parser.add_argument("--inherit-style", default="", help="可选：显式继承已有 style_lock.json 路径")
    parser.add_argument("--seal-char", default="", help="可选：覆盖东方风格印章单字")
    parser.add_argument("--force", action="store_true", help="跳过同书历史防重拦截")
    args = parser.parse_args()

    conflict_rep = check_book_conflicts(
        book=args.book,
        chapter=args.chapter,
        quotes=args.quotes,
        metaphors=args.metaphors,
    )
    if conflict_rep["conflict"] and not args.force:
        print(json.dumps({"ok": False, "error": "DUPLICATE_BOOK_CONTENT", **conflict_rep}, ensure_ascii=False, indent=2))
        sys.exit(2)

    hist = get_book_history(args.book)
    ep_num = args.episode if args.episode > 0 else hist["next_episode"]

    out_dir = os.path.abspath(args.out_dir)
    for sub in ("frames", "assets_dreamina", "assets_libtv", "assets_local", "build"):
        os.makedirs(os.path.join(out_dir, sub), exist_ok=True)

    style_path = os.path.join(out_dir, "style_lock.json")
    inherit_src = args.inherit_style if (args.inherit_style and os.path.isfile(args.inherit_style)) else hist.get("latest_style_lock_path", "")
    style_lock, used_inherit = build_style_lock(
        series=args.series,
        style_key=args.style,
        custom_style=args.custom_style,
        typography_override=args.typography,
        overlay_override=args.overlay,
        seal_char=args.seal_char,
        inherit_src=inherit_src,
    )

    with open(style_path, "w", encoding="utf-8") as f:
        json.dump(style_lock, f, ensure_ascii=False, indent=2)

    q_outro = args.quotes[0] if args.quotes else "【填写落版原文金句】"
    ep_data = {
        "series": args.series,
        "episode": ep_num,
        "book": conflict_rep["book"],
        "chapter": args.chapter,
        "title": f"《{conflict_rep['book']}》{args.chapter}".strip(),
        "pain_point": args.pain_point,
        "misconception_to_break": args.misconception,
        "philosophical_mechanism": args.mechanism,
        "depth_check_passed": False,
        "core_quotes": args.quotes,
        "core_metaphors": args.metaphors,
        "style_lock_path": "style_lock.json",
        "routing": {
            "primary": "dreamina",
            "fallback": "libtv",
            "local_fallback": "render_25d_clips.py",
            "strategy": "episode_fallback",
            "dreamina_video_model": "seedance_2.5",
            "libtv_video_model": "Seedance 2.5",
            "resolution": "720p",
            "ratio": "9:16",
        },
        "segments": build_template_segments(conflict_rep["book"], args.chapter, args.quotes, args.metaphors),
        "outro": {
            "image": "S16.jpg",
            "duration": 5.2,
            "quote": q_outro,
            "subtitle": f"——《{conflict_rep['book']}》{(' · ' + args.chapter) if args.chapter else ''}",
            "cta_text": "",
        },
    }

    ep_path = os.path.join(out_dir, "episode.json")
    with open(ep_path, "w", encoding="utf-8") as f:
        json.dump(ep_data, f, ensure_ascii=False, indent=2)

    print(
        json.dumps(
            {
                "ok": True,
                "episode": ep_num,
                "style_id": style_lock.get("style_id", "neo_ink"),
                "typography_mode": style_lock.get("typography", {}).get("mode", "vertical_seal"),
                "overlay_effect": style_lock.get("overlay_effect", "rain_mist"),
                "inherited_style_from": used_inherit,
                "history_episodes_count": hist["episode_count"],
                "covered_chapters": conflict_rep["covered_chapters"],
                "out_dir": out_dir,
                "episode_json": ep_path,
                "style_lock_json": style_path,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

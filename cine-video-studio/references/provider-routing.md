# 三级积分自动路由与零积分本地保底策略（即梦 CLI → LibTV MCP → 本地 2.5D / 哲学动效）

本流程采用 **三级弹性路由架构**，确保无论哪个云端平台积分告急，都不会卡死出片：
- **Level 1（默认主平台）**：即梦 CLI（`dreamina-canvas`）
- **Level 2（云端备用平台）**：LibTV Plugin（Remote MCP `https://mcp.liblib.tv/mcp` + `libtv-use`）
- **Level 3（零积分本地保底 —— 方案 A 为主 + 方案 B 可选点缀）**：当即梦与 LibTV 积分均不足，或用户主动选择零积分模式时，自动降级至本地渲染引擎 `scripts/render_25d_clips.py`。

---

## 一、官方授权与前置检查（零 API Key 泄露风险）

1. **即梦凭据**：通过官方 OAuth 登录（`dreamina-canvas auth login`），使用 `dreamina-canvas auth account --format json` 实时读取精确可用积分（`data.availableCredits`）。
2. **LibTV Plugin（Remote MCP）凭据**：
   - 官方 Remote MCP 地址为 `https://mcp.liblib.tv/mcp`（配置于 `C:\Users\HP\.gemini\config\mcp_config.json`，配套 Skill 为 `libtv-use`）。
   - 采用官方 OAuth 网页授权，调用前由 Agent 执行 `doctor` 确认身份就绪。
   - **说明**：LibTV MCP 暂不提供只读余额查询接口，执行阶段通过 `generate_video` 真实返回判断积分是否充足；若报积分不足，立即无缝切入 **Level 3 零积分本地保底**。
3. **安全红线**：绝不将即梦 OAuth Token 或 `creditConfirmationToken` 写入 `job_state.json` 或任何日志文件中。

---

## 二、云端切换策略（Level 1 ↔ Level 2）

### 策略 A：`episode_fallback`（整集切换 —— 默认推荐，一致性最高）
1. **音频优先保留（极低成本）**：6–8 段独立旁白（约 12–16 积分）+ 原声配乐（约 6 积分），共约 **18–22 积分**；只要即梦余额足够，优先留在即梦锁定同一音色。
2. **视频整批切换**：当即梦扣完音频后余额不足整集视频时，将全部视频镜头整批路由至 LibTV Remote MCP，并生成 `libtv_mcp_handoff.json` 蓝图。

### 策略 B：`segment_relay`（分段接力 —— 榨干主平台零碎余额）
- 先为音频预留 ~18–22 积分，从 `V01` 起顺序分配给即梦，不足以下一镜时切往 LibTV，并自动抽尾帧写入 `libtv_mcp_handoff.json`。

---

## 三、Level 3：零积分本地保底方案（方案 A 为主 + 方案 B 可选点缀）

当即梦和 LibTV 积分都不足（或用户明确要求“零积分本地渲染”）时，**严禁让生图模型逐帧画 24fps 连续图硬拼**（会产生严重闪烁形变），而是采用：

### 1. 视频画面保底（`scripts/render_25d_clips.py` —— 四引擎智能自动选型）
按**题材、视觉风格、单镜视觉需求**与本机环境，自动为每一镜调度最擅长的零积分引擎（支持 `--plan-only` 预演选型结果）：

| 本地渲染引擎 | 核心长处（自动触发条件） | 对应脚本 / 预设 |
| :--- | :--- | :--- |
| **`local_25d`**（2.5D 关键帧电影运镜） | 带人物背影、强自定义画风（水墨/油画/胶片/绘本/动漫）叙事镜头，100% 保留原画笔触与人物一致性 | `render_25d_clips.py`（亚像素缓动运镜 + 风格氛围粒子 + 首尾帧叠化） |
| **`blender_3d`**（Blender EEVEE 电影级 3D） | **重材质、真实体积光/丁达尔效应、镜面水面、建筑拱门走廊、石碑雕塑、天平博弈装置**（如西方哲学/古典油画/严肃思辨空间镜头） | `render_blender_clip.py`（`volumetric_light_pillar` / `water_mirror_arch` / `balance_scale_zen`） |
| **`threejs_3d`**（Three.js WebGL 实时 3D） | **抽象哲学模型、3D 坐标系升维、数千粒子混沌归于澄明、势能涟漪与赛博/极简几何**（极速渲染，智性高级感强） | `render_threejs_clip.py`（`coordinate_3d` / `particle_cosmos` / `monolith_ripple`） |
| **`procedural_concept`**（纯 Python 2D） | 当本机既无 Blender 也无浏览器时的最终零依赖兜底 | `render_25d_clips.py` 内置 |

> 支持在 `episode.json` 单镜中通过 `render_mode: "auto" | "blender_3d" | "threejs_3d" | "local_25d"` 自由自动路由或强制指定某镜的引擎，也可以用 `--only V04,V05` 仅补齐云端积分不足的镜头。

### 2. 音频零积分保底（当即梦连 18 积分都没有时）
- **旁白保底**：若即梦和 LibTV 都无 TTS 积分，自动降级调用本地 `edge-tts`（中文沉稳男声 `zh-CN-YunxiNeural` 或 `zh-CN-YunjianNeural`，调低语速 `-8%`、音调 `-3Hz`）逐镜独立生成 `assets_local/VOICE_Vxx.mp3`。
- **配乐保底**：优先使用本地已有的无版权氛围 BGM；若无，`render_book_video.py` 会按风格自动调用本地合成的低沉氛围纯音乐（东方五声音阶古琴或极简低频钢琴铺底）。

---

## 四、即梦模型积分估算表（只读预演用）

| 模型 / 项目 | 官方费率参考 |
| :--- | :--- |
| `seedance_2.5` (720p) | **20 积分 / 秒** |
| `seedance_2.5_flash` (720p) | **15 积分 / 秒** |
| `seedtts3` / `minimax_speech_2.8_hd` | **2–5 积分 / 段** |
| `seed_music_1.0` | **6 积分 / 首** |

---

## 五、LibTV Remote MCP 标准接力调用链（参考 `libtv-use`）

1. `doctor` → `list_projects` / `target_project`（或 `create_project` 新建本期画布）。
2. `search_models`（首选 `Seedance 2.5`，次选 `Seedance 2.0` / `Kling 3.0` / `Wan 2.6`）→ `get_model` 获取精确参数契约。
3. 对每个待生成镜头的 `first_frame_local`（或接缝尾帧 `handoff_tail_frame_local`）和 `last_frame_local` 执行：`upload_ticket` → 上传字节 → `upload_complete` → `upload_media`。
4. 调用 `generate_video`（批量任务建议使用 `run=false` 创建节点后异步触发 `update_node(run=true)` + `task_status` 轮询，避免单次调用超时）。
5. 调用 `inspect_media` → `prepare_project_delivery` 下载保存至 `assets_libtv/VIDEO_Vxx.mp4`，随后运行 `render_book_video.py`。

# Cine Video Studio

通用全能电影级短视频制作 **Agent Skill**，将「照片特效转场、读书深度解读、3D 概念视效、主题叙事短视频」统一在同一套工业化渲染与混音流水线之上。

兼容 **Antigravity、OpenCode、Claude Code、Codex、dsh** 等支持标准 Agent Skills（`SKILL.md` + `scripts/` + `references/`）的 AI Harness 工具。

---

## 核心特性

### 1. 四大视频创作模式
| 模式 | 适用场景 | 核心能力 |
| :--- | :--- | :--- |
| **`photo_fx`**（照片特效转场大片） | 旅行风景、人像写真、产品图、作品集 | 最快 3 步出片；亚像素 2.5D 运镜 + 丁达尔体积光/景深光斑/雨雾特效 + `xfade` 电影级无缝转场 + 纯音乐或旁白混音 |
| **`book_share`**（读书分享深度解读） | 《道德经》《庄子》等东方古籍、西方哲学、心理学与认知科学 | 同书历史记忆防重（`books_registry.json`）+ 反常识五步哲学思辨与五问深度闸门 + 逐镜独立配音 + 极简无 CTA 落版 |
| **`concept_3d`**（3D 概念视效大片） | 抽象哲学、科普、商业机制可视化 | 自动调度 **Blender EEVEE 光追 3D**（体积光/镜面水面/建筑装置）与 **Three.js WebGL 3D**（粒子流/坐标系/辉光星环） |
| **`story_visual`**（通用主题叙事短视频） | 任意主题、文案、品牌故事与知识短片 | 自定义视觉风格包 → 统一关键帧 → 三级路由渲染 → 电影级转场合成 |

### 2. 自定义视觉风格包（全链路联动）
内置 5 套高阶视觉预设，并支持任意自然语言自定义（如「黑白木刻版画」「莫奈印象派」「王家卫胶片霓虹」），自动联动**画面提示词、字幕/金句排版、本地 2.5D 氛围特效与配乐氛围**：
- `neo_ink`（新中式水墨）：竖排楷体 + 朱砂印 + 细雨薄雾
- `oil_chiaroscuro`（古典明暗油画）：横排衬线体 + 丁达尔暖光浮尘
- `film_noir`（低饱和电影胶片）：极简无衬线 + 细微胶片颗粒
- `minimal_editorial`（极简杂志插画）：极简留白卡片 + 柔和光晕
- `cyber_dusk`（赛博雨夜孤影）：冰青标尺线 + 斜落雨丝霓虹光斑

### 3. 三级弹性积分路由（零积分也能出大片）
- **Level 1**：即梦画布 CLI（`dreamina-canvas`）
- **Level 2**：官方 LibTV Remote MCP（`https://mcp.liblib.tv/mcp`）
- **Level 3（本地零积分保底）**：自动按镜头内容选型 `Blender 3D` / `Three.js 3D` / `2.5D 多层光效`，旁白支持零积分 `edge-tts`

### 4. 电影级转场、混音与关键节点交互确认
- 支持 `9:16` 竖屏与 `16:9` 横屏双画幅，内置 `cinematic` / `dynamic` / `gentle` 三套 FFmpeg `xfade` 转场包与等长 `acrossfade` 音画同步。
- 关键节点（立项规格、脚本与分镜、渲染路由与扣费闸门、成片微调）优先通过 Harness 的 `question` / `ask_question` 交互选项向用户确认，避免盲目扣费或频繁碎打断。

---

## 仓库目录结构

```text
cine-video-studio/
├── README.md                           # 仓库说明文档
├── .gitignore
└── cine-video-studio/                  # 标准 Agent Skill 目录
    ├── SKILL.md                        # Skill 主入口、交互确认规范与三大路线 SOP
    ├── references/
    │   ├── video-modes.md              # 四大视频创作模式矩阵
    │   ├── style-presets.md            # 5 套视觉风格包与自定义全链路联动规范
    │   ├── provider-routing.md         # 即梦 → LibTV → 本地零积分三级路由策略
    │   ├── consistency-lock.md         # 跨平台五重上下文一致性锁
    │   ├── book-memory.md              # 同书创作历史记忆与防重复机制
    │   └── book-script-rubric.md       # 反常识深度哲学脚本准则与五问深度闸门
    └── scripts/
        ├── init_photo_video.py         # photo_fx 照片特效大片一键立项
        ├── init_episode.py             # book_share / concept_3d / story_visual 立项
        ├── book_memory.py              # 同书历史记忆查询与归档
        ├── provider_router.py          # 三级路由只读预演（--mode plan）与执行
        ├── libtv_adapter.py            # LibTV MCP 适配与交接文件生成
        ├── render_25d_clips.py         # 本地智能引擎调度（Blender / Three.js / 2.5D）与环境自检
        ├── render_blender_clip.py      # Blender EEVEE 3D 镜头渲染器
        ├── render_threejs_clip.py      # Three.js WebGL 3D 镜头渲染器
        ├── synth_synced_tts.py         # 逐镜同步旁白合成
        ├── render_cinema_video.py      # 通用电影级 xfade 转场与三轨混音成片合成器
        └── render_book_video.py        # 读书分享专用归一化排版与混音合成器
```

---

## 安装与跨 Harness 使用

### 方式一：通过 Skills CLI 安装（推荐）
```bash
npx skills add https://github.com/chenholmes/cine-video-studio
```

### 方式二：手动克隆并链接到标准 Agent Skills 目录
```bash
git clone https://github.com/chenholmes/cine-video-studio.git
# 将内层 cine-video-studio/ 目录复制或软链到 ~/.agents/skills/cine-video-studio
```

- **Antigravity / OpenCode**：原生扫描 `~/.agents/skills/`，放入后即可直接通过自然语言触发（如「把这几张照片做成电影感转场短视频」「用《道德经》做一期零积分读书分享视频」）。
- **dsh / Claude Code / Codex 等其他 Harness**：将内层 `cine-video-studio/` 软链或复制到目标工具的 skills 目录，或在提示词中直接指向 `cine-video-studio/SKILL.md` 即可。

### 跨 Harness 环境适配说明
- **本地零积分模式（`photo_fx` / `concept_3d` / Level 3 本地渲染）**：纯本地 Python + FFmpeg + Blender/Playwright 驱动，所有支持执行命令的 Harness 均可直接零改动运行。
- **关键帧生图**：在 Antigravity 中默认使用内置 `image-generator` 零积分出图；在 OpenCode / dsh 等无内置生图代理的环境中，可改用即梦 CLI（`dreamina-canvas`）或 LibTV MCP 生图。
- **LibTV Remote MCP（可选）**：如需使用 Level 2 云端路由，请在目标 Harness 的 MCP 配置中注册 `https://mcp.liblib.tv/mcp`。
- **同书历史记忆路径**：默认读取 `BOOK_SHARE_MEMORY_PATH` 环境变量，未设置时使用默认本地路径，可按需自定义：
  ```bash
  export BOOK_SHARE_MEMORY_PATH="/path/to/books_registry.json"
  ```

---

## 本地环境依赖与自检

**基础依赖（必需）**：
- Python 3.9+（`Pillow`、`numpy`）
- `ffmpeg` 与 `ffprobe`（已加入系统 `PATH`）

**可选增强依赖**：
- `edge-tts`（零积分本地旁白合成）
- `Blender`（用于 `blender_3d` 光追 3D 镜头）
- `Playwright` + Chrome/Chromium（用于 `threejs_3d` WebGL 3D 镜头）
- `dreamina-canvas` CLI（用于 Level 1 即梦云端生成）

在 `cine-video-studio/` 目录下运行以下命令，一键检测本地渲染环境就绪状态：
```bash
python scripts/render_25d_clips.py --check-env
```

---

## 快速开始示例

以下命令均在 `cine-video-studio/` 目录内执行：

### 示例 1：照片特效转场大片（`photo_fx`，零积分 3 步出片）
```bash
# 1. 立项
python scripts/init_photo_video.py \
  --photos "./my_photos" \
  --title "东京雨夜漫游" \
  --subtitle "2026 · Autumn" \
  --ratio 9:16 \
  --clip-dur 4.5 \
  --style film_noir \
  --overlay warm_dust \
  --transitions dynamic \
  --out-dir "./output/photo_fx_01"

# 2. 渲染单镜 2.5D 电影运镜与光影粒子特效
python scripts/render_25d_clips.py --episode "./output/photo_fx_01/episode.json"

# 3. 合成带 xfade 转场与混音的最终成片
python scripts/render_cinema_video.py \
  --episode "./output/photo_fx_01/episode.json" \
  --out "./output/photo_fx_01/photo_cinema_final.mp4"
```

### 示例 2：读书分享深度解读（`book_share`）
```bash
# 1. 查询同书历史记录，避免重复选题
python scripts/book_memory.py show --book "道德经"

# 2. 预览三级路由与本地引擎自动选型（0 积分消耗）
python scripts/render_25d_clips.py --episode "./output/ep01/episode.json" --plan-only

# 3. 渲染成片并归档记忆库
python scripts/render_cinema_video.py --episode "./output/ep01/episode.json" --out "./output/ep01/final.mp4"
python scripts/book_memory.py record --episode "./output/ep01/episode.json" --output "./output/ep01/final.mp4"
```

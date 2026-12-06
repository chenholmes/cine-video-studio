---
name: cine-video-studio
description: >-
  通用全能电影级短视频制作工作流（支持四大模式：1. 根据照片制作电影级特效/运镜/转场大片 photo_fx；2. 读书分享与经典深度解读 book_share；3. Three.js + Blender 3D 抽象科普/哲学装置大片 concept_3d；4. 通用主题叙事与品牌短视频 story_visual）。
  内置自定义视觉风格包（不限于水墨风，自动联动排版/特效/配乐）、三级积分自动路由（即梦 CLI → LibTV Plugin → 本地零积分 Blender 5.3 EEVEE / Three.js WebGL / 2.5D 多层光效自动选型）、FFmpeg xfade 电影级无缝转场、9:16 竖屏与 16:9 横屏双画幅、纯音乐或三轨混音成片全流程。
  当用户说“把这几张照片做成特效转场视频”“用照片做个电影感短视频”“做一期读书分享视频”“做个3D哲学/科普动画视频”“做一个短视频/卡点视频/相册大片”“零积分本地渲染视频”时使用。
---

# 通用电影级短视频制作工作流（Cine Video Studio）

本 Skill 是**全能型短视频制作总控流水线**，将“照片特效转场、读书深度解读、3D 概念视效、主题叙事短视频”统一在同一套工业化渲染底座之上：

1. **四大视频类型全覆盖**（详见[视频模式矩阵](references/video-modes.md)）：
   - **`photo_fx`（照片特效与转场大片）**：导入任意本地照片（文件夹或多图），无需配音即可一键生成带电影运镜、丁达尔光束/景深光斑/雨雾特效、炫酷 `xfade` 转场与音乐的高级成片；支持 `9:16` 竖屏与 `16:9` 横屏。
   - **`book_share`（读书分享 / 经典深度解读）**：保留同书防重记忆库（[book-memory.md](references/book-memory.md)）+ 反常识五步哲学思辨与五问深度闸门（[book-script-rubric.md](references/book-script-rubric.md)）。
   - **`concept_3d`（3D 视效与抽象概念大片）**：自动调度 **Blender 5.3 EEVEE 光追 3D** 与 **Three.js WebGL 粒子辉光 3D** 发挥各自长处。
   - **`story_visual`（通用主题叙事短视频）**：任意创意/文案 → 统一自定义画风关键帧 → 三级渲染合成。
2. **自定义视觉风格包**：内置 5 套预设（新中式水墨、古典明暗油画、电影胶片、极简杂志插画、赛博雨夜）+ 任意自然语言自定义（[style-presets.md](references/style-presets.md)），全链路联动排版、特效与配乐。
3. **三级弹性积分路由（零积分也能出大片）**：即梦 CLI（Level 1）→ 官方 LibTV Remote MCP（Level 2）→ 本地零积分智能四引擎（Level 3：`Blender 3D` + `Three.js 3D` + `2.5D 多层光效` + `2D 兜底`）（详见[三级路由策略](references/provider-routing.md)）。
4. **电影级转场与动效排版**：内置 FFmpeg `xfade` 无缝转场包（`cinematic` / `dynamic` / `gentle`）+ 等长 `acrossfade` 音画同步 + 逐字书法落印/极简编辑体排版 + 三轨院线混音。

---

## 关键节点交互确认规范（优先使用 Question 工具）

在视频制作的关键决策点，**优先调用当前 Harness 提供的交互式提问工具（如 `ask_question` / `question`）以选项卡片形式向用户确认**（若当前环境不支持交互提问工具，则回退为编号纯文本提问）。

**提问原则**：
- **合并提问，避免碎打断**：同一阶段的多个待定项合并在一次 `question` 调用中完成，推荐项放第一位。
- **已明确项不重复问**：用户已在首轮指令中明确指定的参数（如画幅、风格、零积分模式、书名章节等）直接采用，不再反问。

### 必经确认节点

1. **立项规格确认（开工前，仅针对未明确项合并提问 1 次）**
   - **画幅比例**：`9:16 竖屏（推荐，适合短视频平台）` / `16:9 横屏（适合 B 站/YouTube）`
   - **视觉风格包**：`新中式水墨` / `古典明暗油画` / `电影胶片` / `极简杂志插画` / `赛博雨夜`（或用户自定义）
   - **按模式补充项**：
     - `photo_fx`：转场风格（`cinematic` / `dynamic` / `gentle`）与氛围特效（`warm_dust` / `rain_mist` / `film_grain_dust` / `soft_glow` / `neon_rain`）
     - `book_share`：给出 2–3 个未讲过的章节/反常识选题候选供用户点选
2. **脚本与分镜确认（出图 / 渲染前）**
   - 先简要展示脚本核心（`book_share` 须列出**大众误读**、**底层哲学机制**与镜头结构；`concept_3d` / `story_visual` 列出分镜与引擎分配），再用 `question` 确认：`确认方案，开始生成素材` / `调整风格或节奏` / `修改脚本内容`。
3. **渲染路由与配音方案确认（扣费或正式渲染前 —— 强制闸门）**
   - 完成 `--mode plan` 或 `--plan-only` 预演后，用 `question` 让用户拍板：
     - **视频渲染路由**：`本地零积分渲染（Blender / Three.js / 2.5D 自动选型）` / `即梦 CLI（消耗积分）` / `LibTV MCP（消耗积分）` / `云端 + 本地混合补齐`
     - **音频 / 旁白方案**：`零积分 edge-tts 旁白 + 配乐` / `即梦 Seed TTS 3.0 旁白 + 配乐` / `纯音乐无旁白`
4. **成片验收微调（可选）**
   - 交付成片与抽帧预览后，若需二次迭代，可用 `question` 快速确认：`满意定稿并归档` / `更换转场或 BGM` / `微调字幕或重渲单个镜头`。

---

## 快速按类型路由 SOP

### 路线 A：照片特效与转场大片（`photo_fx` —— 最快 3 步出片）

1. **立项收集照片**：
   > 若用户未指定画幅、风格、氛围特效或转场包，先通过 `question` 合并确认一次，再执行立项：
   ```bash
   python scripts/init_photo_video.py \
     --photos "<照片目录或用空格分隔的多个照片路径>" \
     --title "东京雨夜漫游" \
     --subtitle "2026 · Autumn" \
     --ratio 9:16 \
     --clip-dur 4.5 \
     --style film_noir \
     --overlay warm_dust \
     --transitions dynamic \
     --bgm "<可选本地音乐路径>" \
     --out-dir "C:\Users\HP\.gemini\antigravity\scratch\photo_fx_01"
   ```
   > 确认照片顺序、画幅（`9:16` 还是 `16:9`）、氛围特效（`warm_dust` / `rain_mist` / `film_grain_dust` / `soft_glow` / `neon_rain`）和转场包（`cinematic` / `dynamic` / `gentle`）。
2. **零积分渲染每张照片的 2.5D 运镜与光影粒子特效**（也可对其中某些概念过场镜启用 `threejs_3d` / `blender_3d`）：
   ```bash
   python scripts/render_25d_clips.py --episode "<项目目录>/episode.json"
   ```
3. **电影级 `xfade` 转场与音乐混音合成成片**：
   ```bash
   python scripts/render_cinema_video.py \
     --episode "<项目目录>/episode.json" \
     --out "<项目目录>/photo_cinema_final.mp4"
   ```
   随后 `ffprobe` 核验规格并抽帧目视确认画面与转场效果即可交付。

---

### 路线 B：读书分享深度解读（`book_share`）
1. **同书防重与风格立项**：`book_memory.py show --book "<书名>"` → 若未指定章节/风格，用 `question` 让用户选择未讲过的章节候选与视觉风格 → `init_episode.py`（支持 `--style` 或 `--custom-style` 自定义任意风格）。
2. **反常识深度脚本与五问闸门**：严格遵循 [book-script-rubric.md](references/book-script-rubric.md)，先向用户展示要戳破的**大众误读**、**底层哲学机制**与选定风格，通过 `question` 确认后再进入出图/渲染。
3. **关键帧与三级渲染**：内置 `image-generator` 零积分出关键帧（非 Antigravity 环境可按需切即梦 CLI / LibTV 生图）；预演路由（`provider_router.py --mode plan` / `render_25d_clips.py --plan-only`）后，通过 `question` 确认渲染引擎（即梦 / LibTV / 本地零积分四引擎）与旁白方案（即梦 `Seed TTS 3.0` / 零积分 `edge-tts`），再正式执行。
4. **终渲染与记忆归档**：运行 `render_cinema_video.py` 输出带 `xfade` 转场与三轨混音的成片 → 抽帧验收 → `book_memory.py record` 归档。

---

### 路线 C：3D 视效大片 / 通用主题叙事（`concept_3d` / `story_visual`）
1. 先就未明确的画幅、风格、时长与配音方式用 `question` 合并确认，再用 `init_episode.py`（加 `--force` 跳过书名防重）或直接编写 `episode.json` 定义分镜；
2. 抽象坐标系/粒子/势能镜头自动走 `threejs_3d`（[render_threejs_clip.py](scripts/render_threejs_clip.py)），重体积光/水面反射/建筑雕塑装置自动走 `blender_3d`（[render_blender_clip.py](scripts/render_blender_clip.py)），具象叙事镜头走 `local_25d` 或云端视频模型；涉及云端扣费前通过 `question` 确认路由；
3. 运行 `render_cinema_video.py` 合成最终成片并抽帧验收。

---

## 本地环境自检命令
```bash
python scripts/render_25d_clips.py --check-env
```
自动检测本机 Blender、Playwright + Chrome（Three.js）及 2.5D 渲染环境就绪状态。

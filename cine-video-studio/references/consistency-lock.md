# 五重跨平台上下文一致性锁（Consistency Lock）

当同一集读书分享视频跨越 **即梦（Dreamina CLI）**、**LibTV Plugin（Remote MCP）** 与 **本地 2.5D / 哲学动效引擎（Level 3 零积分保底）** 协作生成时，必须严格执行以下五重锁，确保观众肉眼看不出割裂感，且整体视觉高度契合创作者选定的**自定义风格**。

---

## 锁 1：同源关键帧与自定义风格锚点锁定
- **铁律**：全集所有 6–8 段镜头所需的首尾帧原画（`frames/S01.jpg` ... `Sxx.jpg`），必须在开拍前由**同一套图像模型 + 同一份 `style_lock.json`**（包含本集预设或自定义 `art_style_prefix`、`color_script`、`protagonist_anchor`）一次性生成并目视确认。
- **LibTV 角色与资产锁定**：在 LibTV Remote MCP 中上传同一套本地关键帧；若本系列有固定主角形象，可调用 `save_character` 将主角背影/侧影锚点存入 LibTV 角色库。
- **禁止行为**：绝不允许同一集一半走水墨、一半突然跳成写实，也不允许即梦跑首尾帧、切到 LibTV 后改用纯文生视频（T2V）。

## 锁 2：跨平台尾帧接缝 Hand-off（Continuous Transition）
- 当第 $K$ 镜在平台 A 生成完毕，而第 $K+1$ 镜切换至平台 B（LibTV 或本地 2.5D 保底）继续拍摄：
  - 若 `segments[K+1].continuous_with_prev == true`，`provider_router.py` 会自动调用 `ffmpeg -sseof -0.12` 抽取第 $K$ 镜真实尾帧 `build/tail_Vxx.jpg`，作为下一镜的起始参考帧，实现跨平台视觉衔接。

## 锁 3：同源视频模型映射与本地保底风格对齐
跨平台切换时必须保持运动质感一致：

| Level 1（即梦 CLI） | Level 2（LibTV Remote MCP）第一优先 | Level 2 兜底备选 | Level 3（零积分本地保底） |
| :--- | :--- | :--- | :--- |
| `seedance_2.5` | **Seedance 2.5** | `Seedance 2.0` → `Kling 3.0` → `Wan 2.6` | `render_25d_clips.py`（方案 A 缓动 2.5D 运镜 + 风格氛围层；抽象哲理镜可选方案 B `procedural_concept`） |
| `seedance_2.5_flash` | **Seedance 2.0** | `Kling 3.0` → `Wan 2.6` | 同上 |

## 锁 4：后期色彩、帧率与响度归一化
来自即梦、LibTV 和本地 2.5D 渲染器的 MP4 在分辨率、帧率及音轨上可能存在差异。`render_book_video.py` 强制执行统一流水线：
- **空间与帧率**：全部统一为 `1080×1920`、`30 fps`、`yuv420p`。
- **色彩微统一**：按 `style_lock.json` 的 `color_grade` 参数（如柔和对比度与饱和度）统一微调，消除多平台温差。
- **音轨规范**：若片段无音频流（如 LibTV 部分模型或本地 2.5D 渲染片段），自动注入 `44100Hz` 立体声静音轨，片段边界统一加 `0.45s` 淡入淡出衔接。

## 锁 5：听觉与风格化排版全局锁（同一集绝不换声线与排版体系）
- **旁白音色锁定**：单集全篇所有旁白必须全部留在**同一个 TTS 模型与同一音色**（即梦 `seedtts3` → LibTV `synthesize_speech` → 本地 `edge-tts`），绝不半途换人声。
- **排版模式按风格包全局锁定**（由 `style_lock.json` 的 `typography.mode` 控制，不再写死水墨竖排）：
  - `vertical_seal`（东方古籍风）：竖排楷体金句 + 朱砂红细线 + 单字方印；
  - `editorial_serif`（西方哲学/油画/历史风）：横排优雅宋体金句 + 上下极细暗金线；
  - `modern_clean`（现代心理/极简插画/胶片/赛博风）：横排极简无衬线金句 + 左侧极细强调竖线。

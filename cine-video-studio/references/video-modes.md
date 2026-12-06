# 通用视频制作模式矩阵（Video Modes）

`cine-video-studio` 支持四大核心视频创作类型，均共享同一套**三级积分路由（即梦 → LibTV → 本地零积分 Blender/Three.js/2.5D）**、**自定义视觉风格包**与**电影级 `xfade` 转场合成引擎**：

---

## 模式 1：`photo_fx`（照片特效与转场大片 —— 零门槛一键出片）
- **适用场景**：用户提供一组照片（旅行风景、人像写真、产品图、建筑摄影、聚会/家庭纪念、宠物日常、作品集），要求做成“带动态运镜、光影粒子特效、高级转场与音乐的电影短视频”。
- **工作流**：
  1. 运行 `scripts/init_photo_video.py --photos <文件夹或照片路径> --ratio 9:16|16:9 --style <风格> --overlay <特效> --transitions cinematic|dynamic|gentle --out-dir <目录>`；
  2. 默认**纯音乐模式（`voice_enabled: false`）**，不强制配音（用户要求解说/旁白时可随时开启）；
  3. 运行 `scripts/render_25d_clips.py` 对每张照片生成亚像素电影运镜 + 丁达尔体积光束 + 景深光斑（Bokeh）+ 流动薄雾/细雨特效；
  4. 运行 `scripts/render_cinema_video.py` 以 `xfade` 电影级无缝转场（支持 `cinematic` / `dynamic` / `gentle` 三套转场包）+ BGM 混音压制成片。

## 模式 2：`book_share`（读书分享 / 经典深度解读）
- **适用场景**：《道德经》《庄子》《传习录》、西方哲学、心理学、商业与认知科学好书深度解构短视频。
- **专属能力**：
  - 自动检索[同书历史记忆库](book-memory.md)（`books_registry.json`），杜绝重复讲过的章节、金句与意象；
  - 强制执行[反常识深度哲学脚本准则](book-script-rubric.md)（破题→溯源→解构→升维→余韵，严禁浅层鸡汤，必须过五问深度闸门）；
  - 逐镜独立配音 + 多音字防翻车核校 + 逐字书法/编辑体金句动效 + 无 CTA 极简落版。

## 模式 3：`concept_3d`（抽象哲学 / 科普 / 商业机制 3D 大片）
- **适用场景**：需要可视化“坐标系升维、熵减与秩序、势能汇聚、博弈平衡、空间隐喻”的纯 3D 视效短片。
- **主力引擎**：
  - **Three.js WebGL 3D**（`render_threejs_clip.py`）：波浪网格、螺旋粒子流、Additive Bloom 辉光核心、多层旋转星环；
  - **Blender 5.3 EEVEE 3D**（`render_blender_clip.py`）：光追动态水波镜面倒影、体积光柱、古典拱门走廊、极简物理天平。

## 模式 4：`story_visual`（通用主题叙事 / 情感 / 品牌 / 知识短视频）
- **适用场景**：用户给出任意主题、文案或创意（不限于某本书），需要从零定制视觉风格、生成统一关键帧并制作成电影感短视频。
- **工作流**：选择或自定义视觉风格包（[style-presets.md](style-presets.md)）→ 生成统一关键帧 → 三级路由生成视频与音频 → `render_cinema_video.py` 合成成片。

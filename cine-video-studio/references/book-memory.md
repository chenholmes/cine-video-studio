# 同书创作记忆与防重复机制

制作系列读书分享账号（如《道德经》100 讲、心理学好书精读）时，**绝对不能对同一本书反复做重复章节、重复金句或撞车意象**。本系统通过全局书单记忆库实现跨对话、跨日期的永久记忆与自动拦截。

---

## 一、记忆库位置与结构

- **默认存储路径**：`C:\Users\HP\.gemini\antigravity\scratch\_book_share_memory\books_registry.json`（可通过环境变量 `BOOK_SHARE_MEMORY_PATH` 自定义）。
- 按规范化书名（去除 `《》` 与空格）归档，每本书下保存已完成的全部期数 `episodes[]`：
  - `episode`：期号
  - `chapter`：已解读章节或篇目
  - `pain_point`：切入的现代人情绪/生活痛点
  - `quotes`：已讲解过的核心原著金句列表
  - `metaphors`：已使用过的核心视觉隐喻/意象列表
  - `style_lock_path`：该期使用的视觉与声线锁路径（下期自动继承）
  - `output_mp4`、`providers`、`canvas_urls`：成片与画布追溯信息

---

## 二、标准防重三步法（每次做同本书必走）

### 1. 选题前：查历史已做清单
```bash
python scripts/book_memory.py show --book "道德经"
```
查看该书已讲过哪些章节、金句和视觉意象，只挑选**未覆盖的新章节与新隐喻**向用户提案。

### 2. 立项时：自动碰撞检测 + 自动递增期号 + 自动继承画风
```bash
python scripts/init_episode.py \
  --series "经典反内耗" \
  --book "道德经" \
  --chapter "第八章 · 上善若水" \
  --pain-point "职场上总想争输赢、被评价消耗" \
  --quotes "上善若水，水善利万物而不争" \
  --metaphors "山涧溪流绕石而过汇聚成海" \
  --out-dir "C:\Users\HP\.gemini\antigravity\scratch\daodejing_ep02"
```
- `--episode` 省略时自动递增为 `历史最大期号 + 1`。
- 若检测到 `--chapter`、`--quotes` 或 `--metaphors` 与历史期数重叠，脚本会报错退出（exit code `2`）并列出具体冲突项，强制阻断重复选题（除非显式加 `--force` 翻拍旧内容）。
- 若未指定 `--inherit-style`，会自动继承同书上一期的 `style_lock.json`。

### 3. 成片交付后：强制归档进记忆库
```bash
python scripts/book_memory.py record \
  --episode "<项目目录>/episode.json" \
  --output "<项目目录>/output_final.mp4"
```
自动提取本期 `job_state.json` 中的平台与画布链接并幂等写入 `books_registry.json`。

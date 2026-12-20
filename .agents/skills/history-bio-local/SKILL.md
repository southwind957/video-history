---
name: history-bio-local
description: >-
  Workspace-specific runbook for this history-bio-reel project on D:\project\ai\test.
  Use this skill whenever managing the uv Python environment, adding packages, authoring
  or rendering 1920x1080 Chinese historical biography videos, or running QA in this
  workspace. Strictly restricts all file activity, temp buffers, and uv/ffmpeg caches
  to D:\ without accessing or probing C:\.
---

# History Bio Local Workspace Skill (`history-bio-local`)

本项目的专属本地工作流规范。在本项目（`D:\project\ai\test`）中进行任何 Python 环境管理、依赖安装、传记脚本创作、视频渲染或质检时，**必须遵守本技能约束**。

## 1. 硬性边界规则（仅限 D 盘 · 不碰 C 盘）

1. **禁止访问或探测 C 盘**：
   - 严禁执行任何读取、列出、搜索或写入 `C:\`（如 `C:\Windows\Fonts`、`C:\Users\...`、默认 `C:\...\Temp`）的命令或工具调用。
   - 所有源码、脚本、临时帧缓冲、依赖缓存、配音缓存与视频输出必须严格限定在 `D:\project\ai\test` 目录下。
2. **强制重定向临时目录与缓存至 D 盘**：
   - 运行任何 `uv` 或渲染命令前，均需将环境变量指向本项目内的 D 盘目录（已封装在 [render_local.ps1](./scripts/render_local.ps1) 中）：
     ```powershell
     $env:TEMP = "D:\project\ai\test\.tmp"
     $env:TMP = "D:\project\ai\test\.tmp"
     $env:UV_CACHE_DIR = "D:\project\ai\test\.uv-cache"
     $env:UV_PYTHON_INSTALL_DIR = "D:\project\ai\test\.uv-python"
     $env:PIP_CACHE_DIR = "D:\project\ai\test\.pip-cache"
     ```
   - 原因：渲染 120 秒 `1920×1080@30fps` 原始 RGB 帧块需要约 22 GB 临时空间，默认写入 `C:\` 极易触发 `Errno 28: No space left on device`。

## 2. 项目 `uv` 虚拟环境规范（无需系统 C 盘环境）

- **项目配置**：根目录 `pyproject.toml` + 独立虚拟环境 `D:\project\ai\test\.venv`（Python 3.12）。
- **内置音视频工具**：`ffmpeg.exe` 与 `ffprobe.exe` 已通过 `static-ffmpeg` 安装在 `.venv\Scripts\` 中，通过 `uv run` 自动解析，无需在 C 盘或系统 `PATH` 全局安装 FFmpeg。
- **常用环境命令**（始终先设置 D 盘缓存变量，PowerShell 5.1 使用 `;` 而非 `&&`）：
  - 快速自检环境（验证 D 盘隔离、`uv`、`python`、`ffmpeg`、`ffprobe`）：
    ```powershell
    powershell -ExecutionPolicy Bypass -File .agents\skills\history-bio-local\scripts\render_local.ps1 -CheckEnvOnly
    ```
  - 安装新依赖（缓存留在 D 盘）：
    ```powershell
    $env:UV_CACHE_DIR = "D:\project\ai\test\.uv-cache"; uv add <package>
    ```
  - 运行自定义 Python 命令：
    ```powershell
    $env:TEMP = "D:\project\ai\test\.tmp"; $env:TMP = "D:\project\ai\test\.tmp"; uv run --no-sync python <script.py>
    ```

## 3. 本项目核心路径索引

- **上游渲染脚本（注意嵌套目录）**：
  - 渲染器：`.agents\skills\history-bio-reel\.agents\skills\history-bio-reel\scripts\render_history.py`
  - 质检器：`.agents\skills\history-bio-reel\.agents\skills\history-bio-reel\scripts\qa_verify.py`
  - 脚本规范：[scene_and_character_schema.md](../history-bio-reel/.agents/skills/history-bio-reel/references/scene_and_character_schema.md)
- **本项目封装脚本**：
  - 统一入口：[render_local.ps1](./scripts/render_local.ps1)
  - 多幕逐句同步渲染器：[render_multiseg.py](./scripts/render_multiseg.py)
  - 手机竖屏封面生成器：[render_cover.py](./scripts/render_cover.py)
  - 本地扩展人物渲染器（含少数民族服饰）：[local_puppets.py](./scripts/local_puppets.py)
- **故事脚本目录**：`stories\<人物拼音>\story.json`（示例：[stories/yu_qian/story.json](../../../stories/yu_qian/story.json)、多幕逐句同步示例：[stories/yu_qian/story_multiscene.json](../../../stories/yu_qian/story_multiscene.json)）
- **成品输出目录**：`out\<人物拼音>.mp4`、`out\<人物拼音>_sheet.jpg` 与 `out\<人物拼音>_cover.jpg`

## 4. 一键创作、渲染与验收流程

### 模式 A：传统 8 幕摘要字幕模式
1. 在 `stories\<slug>\story.json` 编写 8 幕脚本（遵循 [scene_and_character_schema.md](../history-bio-reel/.agents/skills/history-bio-reel/references/scene_and_character_schema.md)）。
2. 运行渲染与自动 QA：
   ```powershell
   powershell -ExecutionPolicy Bypass -File .agents\skills\history-bio-local\scripts\render_local.ps1 `
     -Story stories\<slug>\story.json `
     -Workers 4
   ```

### 模式 B：多幕逐句同步模式（去掉浓缩字幕，一句台词对应一幕并与语音严格同步）
1. 在 `stories\<slug>\story_multiscene.json` 为每个大幕配置 `"lines"` 数组（每条台词对应 1 个节拍/分镜，`{gold:...}` / `{red:...}` 直接标在台词上，年份/数字如需口语读音可补充 `"spoken"` 字段）：
   - 同一大幕内的多句台词共享连续的动画时间轴（人物呼吸、卷轴展开、地图行军、竹简滑入、烛火熄灭不重置）、不触发交叉淡化和大鼓重音；
   - 跨大幕切换时保留 `0.35s` 交叉淡化、生命刻度条平滑过渡和大鼓重音；
   - 也支持对旧 8 幕脚本传 `-SplitNarration` 自动按句拆幕，或传 `-NoTts` 跳过配音仅生成纯字幕 + 五声音阶配乐视频。
2. 运行多幕同步渲染（可用 `-MaxBeats N` 先渲染前 N 句做快速预览）：
   ```powershell
   powershell -ExecutionPolicy Bypass -File .agents\skills\history-bio-local\scripts\render_local.ps1 `
     -MultiSeg `
     -Story stories\<slug>\story_multiscene.json `
     -Workers 4
   ```
- 通用可选参数：`-Output out\<name>.mp4`、`-ContactSheet out\<name>_sheet.jpg`、`-Cover out\<name>_cover.jpg`、`-CoverRatio 9:16|3:4|16:9`（默认 `9:16`）、`-Gif out\<name>.gif`、`-TtsOnly`、`-SkipQA`、`-SkipCover`、`-CoverOnly`、`-MaxBeats <N>`、`-SheetOnly`（只出分镜图做快速预览，配合 `-NoTts` 约 20 秒）。

### 开头钩子 + 大段内分镜切换（模式 B，[shots.py](./scripts/shots.py)）
- **开头钩子（强烈建议每期都写）**：在 `story_multiscene.json` 顶层加 `"hook"`，它会作为第 0 幕插入在原第一幕之前，原有各幕、台词与节奏完全不变、接着往下走：
  ```json
  "hook": {
    "eyebrow": "明朝最冤的一个人",
    "kicker": "他救了大明",
    "kicker_sub": "却被大明处死",
    "montage": [4, 3, 6],
    "tts_rate": "+8%",
    "lines": [
      "他守住京城，{gold:救下了整个大明}",
      "八年后皇帝复位，{red:当天就把他打入大牢}",
      { "text": "他到底做错了什么？", "kicker": "他做错了什么？", "kicker_sub": "" }
    ]
  }
  ```
  - `montage` 写**原 scenes 数组下标**（从 0 开始），按台词逐条闪回后面的高潮幕（压暗、模糊、偏红），每句中段再切一次，每次切换带 2 帧白闪。
  - 第 0 帧就完整显示：没有黑场淡入，大字标题、字幕和配音都从 0 秒开始。HUD（年份、年龄）在钩子段隐藏。
  - 写法：前 1.5 秒抛结局或反差，最后一句用问句留悬念，承接正片第一句；控制在 3 句、约 6–8 秒。
- **大段内分镜切换（默认开启）**：同一幕的每句台词自动切换机位（第 1 句全景 → 人物特写 → 道具或卷轴细节 …），切换时带推镜过冲，句内持续缓推，动画时间轴不重置。
  - 单句指定机位：`{"text": "...", "shot": "face"}` 或 `{"shot": {"x": 960, "y": 600, "zoom": 1.6}}`。
  - 整幕指定顺序：幕上加 `"shots": ["wide", "right", "scroll"]`。可用名称见 `shots.py` 的 `SHOT_PRESETS`（地图有自动生成的 `leg1..N`/`target`，竹简有 `slips_r`/`slips_l`/`historian`）。
  - 全局关闭：顶层 `"shot_switch": false`。

### 高留存叙事创作铁律（拒绝百科提纲，强因果抓人）
编写任何 `story*.json` 脚本前，必须遵守以下 5 条留存原则（核心目标：不念人物简介，把生平改写成步步升级的因果悬疑局）：
1. **反常识开局（前 5 秒给未解问号，不给完整常识）**：
   - 严禁开局报年份（如“公元 xxxx 年”），严禁“他究竟经历了什么？”“他到底做错了什么？”等空洞套问。
   - 用 1–2 句抛出一个**反常识奇事 / 骗局 / 生死局**（观众大脑里必须立刻产生一个“然后呢？”），且每句钩子配独立 `kicker`/`kicker_sub` 防止静止大字挂屏。
2. **第 5 秒立刻接住钩子，禁止复述与无关倒叙**：
   - 正片第 1 幕必须直接承接开局抛出的悬念并交代具体代价，绝不换词重复开头已说过的信息，也不要先插一段和钩子无关的童年倒叙。
3. **强因果链 + 阶梯微钩子**：
   - 禁用“成了政治棋子 / 顶着满朝非议 / 半生身不由己”等百科总结词；用具体事件与致命细节串联因果（例如脚印如何败露、退戒怎样给死敌递刀），每幕结尾顺势引出下一幕更大的危机。
4. **画面与口播制造信息差，拒绝复读剧透**：
   - `header`、`scroll_lines`、`slips` 作为视觉证据或悬念词（如 `秘不发丧`、`欺君大罪`、`临行预言`），不提前把本幕结果写死在标题上，也不与口播原文机械复读。
5. **口语化具象表达 + 平滑语速 + 留白引讨论**：
   - 钩子与正片语速差控制在 `≤5%`（如钩子 `+5%`、正片 `+0%`，注意 Edge-TTS 的 `tts_rate` 必须带 `+`/`-` 号），避免“前快后慢”断崖泄气；结尾用历史悬案或抉择留白激发评论讨论。

- **自动封面输出**：每次渲染视频后会自动生成手机竖屏 9:16（`1080×1920`）封面图 `out\<name>_cover.jpg`（上半区居中年代徽章、眉题、书法国风标题+朱红印章、两行钩子标语、生命刻度条与副标，下半区 2 倍超采样人物特写，核心排版均位于 3:4 居中裁切安全区内；也支持 `-CoverRatio 3:4` 生成 `1080×1440` 或 `-CoverRatio 16:9` 生成横版 `1920×1080`）；也可在 `story.json` 顶层可选添加 `"cover": {"ratio": "9:16", "tagline": "...", "tagline_sub": "...", "eyebrow": "...", "badge": "...", "subline": "...", "seal": "...", "character": {...}}` 进行自定义，或使用 `-CoverOnly` 单独重绘封面。
- 避坑要点：
  - `flag_pass` 模板固定绘制披甲武将背影（`general_back`），`header` 建议 4–5 字以内以免与双旗重叠。
  - `hero_finale` 的 `motto` 每列控制在 4 字以内，避免与下方 `hero_name` 重叠。
  - `battle_map` 坐标保持在 `x ∈ [360, 1560]`、`y ∈ [360, 740]`，避免与顶部标题和底部字幕冲突。
- 脚本会自动拦截任何非 D 盘路径、在 `D:\project\ai\test\.tmp` 存放临时帧块并于结束后自动清理，渲染完成后自动调用 `qa_verify.py` 并输出封面。

### 验收清单
1. 确认 `qa_verify.py` 输出 `RESULT: PASSED (0 errors)`（`1920x1080 h264/yuv420p @ 30fps`，`aac 44100Hz 2ch`，响度 `-24` 至 `-10 dBFS`）。
2. 使用 `read_file` 查看生成的 `out\<name>_sheet.jpg` 与 `out\<name>_cover.jpg`，确认中文字体渲染正常、无文字/旗帜/卷轴/地图遮挡重叠、封面排版清晰、右上角生命刻度条正常推进。

## 5. 少数民族历史人物服饰确认铁律（必须先确认再制作）

当创作或设计**任何少数民族历史人物**（例如：鲜卑、契丹、女真、蒙古、藏族、苗族、壮族、满族、西夏、回鹘、南诏/白族等）的传记时，**严禁未经确认直接写死服饰并出片**，必须严格执行以下流程：

1. **前置确认门禁（必做）**：
   - 在编写 `story*.json` 或开始任何渲染之前，先停下来向用户提交一份清晰的**少数民族人物服饰与形制方案**，列出：
     - **民族与历史时期**（如北魏鲜卑、辽代契丹、元代蒙古、清代满族、明清西南土司/苗疆等）与史料/壁画/画像依据；
     - **角色模板**（`role`: `ethnic_noble` / `ethnic_warrior` / `ethnic_scholar`）；
     - **头饰**（`headgear`: `fur_hat` 毛皮暖帽 / `turban` 缠头帕饰 / `conical_hat` 笠帽 / `silver_crown` 民族银冠 / `official_winter` 貂缨冬冠 / `gelug_hat` 格鲁派黄帽 / `none` 束发发簪）；
     - **领型与细节**（`collar_style`: `side_fasten` 左/右衽斜襟袍 / `round` 圆领袍 / `cross` 交领；`fur_trim`: 是否加毛领袖边；`braids`: 是否带发辫；`ornaments`: `gold_pendant` 金佩饰 / `silver_torque` 银项圈 / `coral_beads` 珊瑚绿松石串珠 / `none`）；
     - **服饰配色方案**（`robe_color`、`collar_color`、`sash_color`、`pattern_color`、`cape_color`、`fur_color` 等十六进制色值及视觉含义）。
   - 只有在**用户明确确认或给出修改意见并定稿后**，才允许写入 `story*.json` 并进入渲染与封面生成。
2. **本地人物引擎字段说明（[local_puppets.py](./scripts/local_puppets.py)）**：
   - 扩展角色：`ethnic_noble`、`ethnic_warrior`、`ethnic_scholar`（其余原版 `general`、`general_back`、`emperor`、`scholar`、`youth` 自动透传上游引擎）。
   - 民族服饰参数：`collar_style`（`side_fasten` | `round` | `cross`）、`headgear`（`fur_hat` | `turban` | `conical_hat` | `silver_crown` | `official_winter` | `gelug_hat` | `none`）、`fur_trim`（布尔值）、`fur_color`、`sash_color`、`pattern_color`、`braids`（布尔值）、`ornaments`（`gold_pendant` | `silver_torque` | `coral_beads` | `none`）。

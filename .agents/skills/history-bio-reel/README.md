# History Bio Reel Skill (`history-bio-reel`)

> **100% Pure-Code Vibe-Coded Chinese Historical Biography Video Generator (`1920×1080 @ 30fps`)** — Modular 2D ancient Chinese vector puppets with audio-driven lip-sync, burning golden life-tick progress bar (`你 X 岁 / 一生 Y 年`), 8 documentary scene templates, free Edge-TTS Chinese narration, and procedural pentatonic guzheng/xiao/war-drum ambient music (inspired by Douyin's `@每天懂三下`).
>
> **纯代码本地生成第二人称历史人物传记中视频 Skill（`1920×1080` 横屏）** — 零视频模型费用、零画师成本，只需一份 JSON 史传脚本，全自动生成参数化 2D 古风矢量人物（含眨眼/呼吸/对口型）、右上角动态燃烧生命刻度条、宣纸诏书、古地图行军箭头、竹简史评、熄灭孤烛、免费中文旁白与古风五声音阶配乐。

<p align="center">
  <img src="docs/demo_huo_qubing.gif" alt="Huo Qubing Historical Biography Demo" width="560" />
</p>

- **Full `1920×1080` Demo Video (with Chinese Narration & Pentatonic Score)**: [`docs/demo_huo_qubing.mp4`](docs/demo_huo_qubing.mp4) (`《霍去病：二十四岁的冠军侯》`, `30fps`, `H.264/AAC`)
- **Full 8-Scene Contact Sheet**: [`docs/preview_contact_sheet.jpg`](docs/preview_contact_sheet.jpg)

---

## Why This Skill Exists / 为什么做这个 Skill

Second-person (`你`) historical biography mid-form videos (such as Douyin's `@每天懂三下` — 155 posts, 71K followers, 1.04M likes across Three Kingdoms, Tang, Song, and Ming dynasties) achieve exceptional watch time and qualify directly for `16:9 >60s` mid-form revenue programs because:
1. **Second-person immersion + burning life bar**: Watching `"你 18 岁 → 24 岁 / 一生 24 年"` tick across the top-right corner creates massive emotional retention.
2. **Authentic chronicle citations**: Every scene displays its real historical source (`《史记》`, `《汉书》`, `《三国志》`, `《宋史》`) alongside bamboo-slip historical commentary.
3. **100% Vibe-Coded repeatability**: No drawing, no AI video hallucination, no frame flickering — swap one JSON file to produce a new historical figure in under a minute.

这类第二人称“你”沉浸式历史人物中视频（横屏 1080p + 超过 1 分钟）天然契合抖音中视频计划、B 站和视频号，用右上角实时燃烧的“生命刻度条”+ 古籍出处 + 倒叙开场拉满完播。本 Skill 用纯本地代码把人物、卷轴、古地图、竹简、烛火、配音和古风配乐全自动跑通，换一份 JSON 脚本就能批量出三国、大唐、宋、明历代人物传记。

---

## Included Story Presets / 内置 3 套完整史传预设

| Hero | Preset JSON | Lifespan | Highlights / 看点 |
| :--- | :--- | :--- | :--- |
| **霍去病** *(Flagship)* | [`examples/huo_qubing/story.json`](examples/huo_qubing/story.json) | `24 年` | Uses all 8 templates: 封狼居胥战旗、平阳私生子、冠军侯宣纸诏书、河西走廊古地图行军箭头、匈奴未灭何以家为双人对话、司马迁竹简史评、二十四岁孤烛熄灭、茂陵收尾。 |
| **辛弃疾** | [`examples/xin_qiji/story.json`](examples/xin_qiji/story.json) | `68 年` | 五十骑闯五万金营、美芹十论、醉里挑灯看剑竹简、铅山临终三呼杀贼。 |
| **岳飞** | [`examples/yue_fei/story.json`](examples/yue_fei/story.json) | `39 年` | 朱仙镇四十五里、一日十二道金牌、风波亭孤烛熄灭、还我河山。 |

---

## Quick Start / 快速上手

### Option A: Use Directly as an Antigravity / Claude Code Skill

Install this repo into `.agents/skills/history-bio-reel`, or paste this prompt to your AI coding agent:

```text
Clone https://github.com/10291124jcjc-dotcom/history-bio-reel-skill into .agents/skills/history-bio-reel and use the history-bio-reel skill to write a historically verified 8-scene second-person biography for 李白 (or 于谦 / 戚继光) and render a 1920x1080 video with Chinese narration and ambient score.
```

### Option B: Run Locally via CLI

#### 1. Prerequisites
- Python 3.10+
- `ffmpeg` and `ffprobe` in `PATH`
- Chinese serif font (Windows includes `NotoSerifSC-VF.ttf` / `simsun.ttc` / `simkai.ttf`; Linux/macOS can install `Noto Serif CJK SC`)

```bash
pip install -r requirements.txt
```

#### 2. Render Any Historical Biography (`1920×1080 @ 30fps`)

```bash
# Flagship Huo Qubing demo
python .agents/skills/history-bio-reel/scripts/render_history.py \
  --story examples/huo_qubing/story.json \
  --output out/huo_qubing.mp4 \
  --contact-sheet out/huo_qubing_sheet.jpg

# Other included presets
python .agents/skills/history-bio-reel/scripts/render_history.py --story examples/xin_qiji/story.json --output out/xin_qiji.mp4
python .agents/skills/history-bio-reel/scripts/render_history.py --story examples/yue_fei/story.json --output out/yue_fei.mp4
```

#### 3. Verify Codec & Audio Loudness

```bash
python .agents/skills/history-bio-reel/scripts/qa_verify.py out/huo_qubing.mp4
```

---

## Visual Preview (All 8 Scenes)

![8-Scene Contact Sheet](docs/preview_contact_sheet.jpg)

---

## License

MIT License — free for personal and commercial use.

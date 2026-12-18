---
name: history-bio-reel
description: Pure-code Vibe-Coded 2D vector second-person Chinese historical biography mid-form video generator (1920x1080 @ 30fps, @每天懂三下 style). Renders modular 2D ancient Chinese characters with audio-driven lip-sync & blinking, animated burning golden life-tick progress bar ("你 X 岁 / 一生 Y 年"), 8 documentary scene templates (war-flag mountain pass, unrolling silk scroll, dialogue edict, animated battle map, bamboo slips, extinguishing candle, hero finale), free Edge-TTS Chinese narrator, and procedural pentatonic guzheng/xiao/war-drum score.
---

# History Bio Reel Skill (`history-bio-reel`)

Produce `1920×1080 @ 30fps` second-person historical biography explainer videos (Douyin Zhongshipin / Bilibili / YouTube `16:9` format, `@每天懂三下` style) using 100% pure local code — zero video-API spend, zero illustrator fees, and full deterministic historical accuracy.

## When to Use This Skill
- Creating viral Chinese second-person (`你`) historical biography videos with flashback narrative arcs and dynamic age/lifespan countdown bars.
- Batch-generating dynasty playlists (Three Kingdoms, Han, Tang, Song, Ming) simply by swapping a structured JSON story file.
- Publishing `>60s` horizontal `1920×1080` mid-form videos eligible for Douyin Zhongshipin Partner Program, Bilibili, and YouTube revenue sharing.

## Core Architecture
1. **Modular 2D Vector Puppet Engine** (`scripts/history_puppets.py`):
   - 2×-supersampled geometric ancient Chinese characters (`general`, `general_back`, `emperor`, `scholar`, `youth`) with blinking, breathing, cape flutter, and speech-driven lip-sync.
2. **8-Template Scene Composer & Signature HUD** (`scripts/history_scenes.py`):
   - Persistent top-left era/location, top-right animated `"你 X 岁 / 一生 Y 年"` golden vertical-tick life bar, bottom-right authentic historical citation, and bottom-center serif subtitle with inline `{gold:...}` / `{red:...}` keyword highlights.
   - 8 reusable animated templates: `flag_pass`, `candle_portrait`, `scroll_edict`, `dialogue_edict`, `battle_map`, `bamboo_slips`, `candle_extinguish`, `hero_finale`.
3. **Narration & Pentatonic Historical Score Engine** (`scripts/history_audio.py`):
   - Synthesizes calm documentary Chinese narration via free `edge-tts` (`zh-CN-YunjianNeural`), extracts exact per-scene timing and a 30fps speech envelope for lip-sync, and mixes it with a pure-code D-minor pentatonic guzheng + xiao drone + war-drum score with automatic voice ducking.
4. **Multi-Core CLI Renderer & QA Validator** (`scripts/render_history.py`, `scripts/qa_verify.py`):
   - Renders `1920×1080 @ 30fps` `H.264 High yuv420p + AAC` across CPU cores, exports a scene contact sheet and README GIF, and validates codec, resolution, and loudness (`-24` to `-10 dBFS`).

## Production SOP

### Step 1: Author or Customize a `story.json`
Follow the proven 4-act second-person narrative formula (documented in [references/scene_and_character_schema.md](references/scene_and_character_schema.md)):
1. **Cold-Open Climax Flashforward** (`flag_pass`): Start at the hero's peak historical moment with high-age life bar.
2. **Origin Flashback & Rise** (`candle_portrait` → `scroll_edict` → `battle_map` → `dialogue_edict`): Rewind age bar to youth and climb through signature deeds and quotes.
3. **Historical Nuance / Myth-Busting** (`bamboo_slips`): Cite real primary chronicles (`《史记》`/`《三国志》`/`《宋史》`) to add credibility and spark comment debate.
4. **Candle Extinguish & Poetic Finale** (`candle_extinguish` → `hero_finale`): Burn the life-tick bar to final age, snuff out the candle into rising smoke, and close with an unforgettable second-person epitaph.

### Step 2: Synthesize Narration & Render 1080p Video
```bash
python .agents/skills/history-bio-reel/scripts/render_history.py \
  --story examples/huo_qubing/story.json \
  --output out/huo_qubing.mp4 \
  --contact-sheet out/huo_qubing_sheet.jpg \
  --gif out/huo_qubing.gif
```

### Step 3: Automated & Visual/Audio QA
```bash
python .agents/skills/history-bio-reel/scripts/qa_verify.py out/huo_qubing.mp4
```
Inspect `out/huo_qubing_sheet.jpg` to verify zero text/flag/scroll overlap, crisp life-bar progression, and clear `{gold:...}` / `{red:...}` keyword highlights.

# Scene Templates & Character Puppet Schema

## 1. Story JSON Top-Level Fields
- `title`: Video title string.
- `hero`: Protagonist name.
- `lifespan`: Total years of life (integer, sets the top-right `"一生 Y 年"` scale).
- `tts_voice`: Edge-TTS voice ID (default `"zh-CN-YunjianNeural"` — deep calm documentary male; alternatives: `"zh-CN-YunxiNeural"`, `"zh-CN-YunyangNeural"`).
- `tts_rate`: Speech rate (default `"-5%"` for historical gravitas).
- `scenes`: Ordered array of scene objects.

## 2. Per-Scene Common Fields
- `type`: One of the 8 templates below.
- `year`: Era/year string shown top-left (e.g. `"公元前 119"`).
- `location`: Historical place shown below year (e.g. `"狼居胥山"`).
- `age`: Hero's age in this scene (integer; life-bar smoothly animates between scenes!).
- `subtitle`: Displayed bottom-center serif subtitle. Wrap dramatic phrases in `{gold:...}` or `{red:...}` for inline accent color.
- `narration`: Spoken text for TTS (write out numbers cleanly in Chinese, e.g. `公元前一百一十九年`).
- `citation`: Authentic historical book citation shown bottom-right (e.g. `"《史记·卫将军骠骑列传》"`).
- `pause_after`: Breathing silence after speech in seconds (default `0.75`).

## 3. All 8 Scene Templates (`"type"`)
| Type | Visual Elements | Extra Fields |
| :--- | :--- | :--- |
| `flag_pass` | Mountain pass cliffs, gate plaque, twin fluttering war flags, diagonal rain/wind, back-view hero | `header`, `plaque`, `flags` (2 chars), `character` |
| `candle_portrait` | Warm curtain backdrop, wooden desk, flickering candle, centered expressive character | `header`, `subheader`, `character` |
| `scroll_edict` | Character on left, flickering candle, unrolling antique vertical scroll + red seal on right | `header`, `scroll_lines` (array), `seal`, `character` |
| `dialogue_edict` | Two characters facing inward + floating imperial decree scroll between them | `header`, `scroll_lines`, `left_character`, `right_character` |
| `battle_map` | Antique parchment map with mountain ridges, river, progressive glowing red/gold marching arrow | `header`, `waypoints` (`[{name, x, y, major?, target?}]`) |
| `bamboo_slips` | Tied vertical wooden bamboo slips sliding in sequentially right-to-left + historian label | `historian`, `slips` (array of vertical strings) |
| `candle_extinguish` | Dark memorial backdrop, solitary candle flickering out into rising white smoke ribbon | `header` |
| `hero_finale` | Sunset mountain ridge, twin outer banners, close-up hero portrait, vertical golden motto | `flags`, `motto` (array of 2 lines), `hero_name`, `character` |

## 4. Character Puppet Spec (`character`)
- `role`: `"general"` | `"general_back"` | `"emperor"` | `"scholar"` | `"youth"`
- `expression`: `"determined"` | `"calm"` | `"stern"` | `"solemn"`
- `armor_color`, `armor_dark`, `cape_color`, `helmet_color`, `robe_color`, `collar_color`, `trim_color`: Hex colors.
- `beard`: `true` / `false`, `beard_style`: `"short"` | `"long"`

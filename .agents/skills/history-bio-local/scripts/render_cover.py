"""
Historical Biography Video Cover Generator (default 9:16 mobile portrait 1080x1920).

Produces a high-contrast thumbnail/cover image alongside every rendered video:
  - 9:16 (1080x1920, default) : Mobile-first vertical cover with all key typography
                                and hero portrait centered inside the 3:4 safe crop
  - 3:4  (1080x1440)          : Feed card vertical ratio
  - 16:9 (1920x1080)          : Classic widescreen landscape cover
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw

LOCAL_SCRIPTS_DIR = Path(__file__).resolve().parent
UPSTREAM_SCRIPTS_DIR = (
    Path(__file__).resolve().parents[2]
    / "history-bio-reel"
    / ".agents"
    / "skills"
    / "history-bio-reel"
    / "scripts"
)
for _p in (str(LOCAL_SCRIPTS_DIR), str(UPSTREAM_SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import history_scenes  # noqa: E402
import local_puppets  # noqa: E402
from history_scenes import get_font  # noqa: E402

history_scenes.draw_character = local_puppets.draw_character

RATIO_SIZES: Dict[str, Tuple[int, int]] = {
    "9:16": (1080, 1920),
    "3:4": (1080, 1440),
    "16:9": (1920, 1080),
}
DEFAULT_RATIO = "9:16"


def _make_cover_bg(
    w: int,
    h: int,
    top_rgb: Tuple[int, int, int],
    bot_rgb: Tuple[int, int, int],
    glows: Sequence[Tuple[Tuple[int, int, int], Tuple[float, float], float]],
) -> Image.Image:
    """Create a warm-dark vignette background at arbitrary (w, h) without upstream 1920x1080 globals."""
    yv = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = np.broadcast_to(top * (1.0 - yv) + bot * yv, (h, w, 3)).copy()

    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    aspect = float(w) / float(max(1, h))
    for rgb, pos, strength in glows:
        dx = (xx - pos[0]) * (1.45 if aspect >= 1.0 else 1.25)
        dy = (yy - pos[1]) * (1.15 if aspect >= 1.0 else 1.55)
        rad = np.exp(-(dx * dx + dy * dy) * 3.1)
        arr += rad[..., None] * np.array(rgb, dtype=np.float32)[None, None, :] * strength

    vx = (xx - 0.5) * 2.0
    vy = (yy - 0.5) * 2.0
    vig = np.clip(1.0 - 0.36 * (vx * vx * 0.75 + vy * vy * 0.8), 0.44, 1.0)
    arr *= vig[..., None]
    return Image.fromarray(np.clip(arr, 0.0, 255.0).astype(np.uint8), "RGB").convert("RGBA")


def _draw_cover_particles(canvas: Image.Image, w: int, h: int, t_sec: float = 1.2) -> None:
    """Draw floating golden dust motes scaled across the full cover dimensions."""
    d = ImageDraw.Draw(canvas)
    pad_x = max(24, int(w * 0.03))
    pad_y = max(36, int(h * 0.04))
    span_x = max(100, w - pad_x * 2)
    span_y = max(100, h - pad_y * 2)
    for i in range(30):
        bx = (i * 239 + 111) % span_x + pad_x
        by = (i * 173 + 67) % span_y + pad_y
        px = bx + math.sin(t_sec * (0.6 + (i % 4) * 0.15) + i) * 20
        py = (by - t_sec * (14 + (i % 5) * 4)) % span_y + pad_y
        r = 2 + (i % 3)
        a = int(38 + 32 * math.sin(t_sec * 2.0 + i * 1.3))
        d.ellipse([px - r, py - r, px + r, py + r], fill=(242, 204, 128, max(12, a)))


def select_cover_character(story: Dict[str, Any]) -> Dict[str, Any]:
    """Select the best front-facing hero puppet spec from story.json."""
    cover_cfg = story.get("cover", {})
    if isinstance(cover_cfg.get("character"), dict):
        return cover_cfg["character"]

    scenes: List[Dict[str, Any]] = story.get("scenes", [])
    for sc in scenes:
        if sc.get("type") == "hero_finale" and isinstance(sc.get("character"), dict):
            return sc["character"]

    for sc in scenes:
        ch = sc.get("character")
        if isinstance(ch, dict) and ch.get("role") != "general_back":
            return ch
        rch = sc.get("right_character")
        if isinstance(rch, dict) and rch.get("role") != "general_back":
            return rch

    return {"role": "scholar", "expression": "determined", "beard": True}


def _extract_tagline(story: Dict[str, Any]) -> str:
    cover_cfg = story.get("cover", {})
    if cover_cfg.get("tagline"):
        return str(cover_cfg["tagline"])

    title = str(story.get("title", story.get("hero", "")))
    title = re.sub(r"[（(][^）)]*(?:版|多幕|同步)[^）)]*[）)]", "", title).strip()
    for sep in ("：", ":"):
        if sep in title:
            return title.split(sep, 1)[1].strip()
    return title


def _extract_hook_pair(story: Dict[str, Any]) -> Tuple[str, str, bool]:
    """Return (main_line, sub_hook_line, used_hook_kicker)."""
    cover_cfg = story.get("cover", {})
    if cover_cfg.get("tagline"):
        raw = str(cover_cfg["tagline"]).strip()
        if cover_cfg.get("tagline_sub"):
            return raw, str(cover_cfg["tagline_sub"]).strip(), False
        if "\n" in raw:
            p0, p1 = (p.strip() for p in raw.split("\n", 1))
            return p0, p1, False
        return raw, "", False

    hook = story.get("hook")
    if isinstance(hook, dict) and hook.get("kicker"):
        k1 = str(hook["kicker"]).strip()
        k2 = str(hook.get("kicker_sub", "")).strip()
        return k1, k2, True

    return _extract_tagline(story), "", False


def _extract_badge(story: Dict[str, Any]) -> str:
    cover_cfg = story.get("cover", {})
    if cover_cfg.get("badge"):
        return str(cover_cfg["badge"])

    years = [str(sc.get("year", "")).strip() for sc in story.get("scenes", []) if sc.get("year")]
    if years:
        nums = []
        for y in years:
            m = re.search(r"(\d+)", y)
            if m:
                nums.append(int(m.group(1)))
        if nums and len(nums) >= 2:
            return f"公元 {min(nums)} — {max(nums)}"
        return years[0]
    return f"一生 {story.get('lifespan', 60)} 年"


def _extract_eyebrow(story: Dict[str, Any]) -> str:
    cover_cfg = story.get("cover", {})
    if cover_cfg.get("eyebrow"):
        return str(cover_cfg["eyebrow"])

    hook = story.get("hook")
    if isinstance(hook, dict) and hook.get("eyebrow"):
        return str(hook["eyebrow"])

    scenes = story.get("scenes", [])
    for sc in scenes:
        if sc.get("type") == "hero_finale" and sc.get("motto"):
            return "  ·  ".join(sc["motto"])
    for sc in scenes:
        if sc.get("header"):
            return str(sc["header"])
    return "历史人物传记"


def _extract_subline(story: Dict[str, Any], used_hook: bool = False, main_kicker: str = "") -> str:
    cover_cfg = story.get("cover", {})
    if cover_cfg.get("subline"):
        return str(cover_cfg["subline"])

    scenes = story.get("scenes", [])
    first_header = ""
    citations = []
    for sc in scenes:
        if not first_header and sc.get("header"):
            first_header = str(sc["header"])
        cit = sc.get("citation")
        if cit and cit not in citations:
            citations.append(str(cit))

    if used_hook:
        poetic = _extract_tagline(story)
        if poetic and poetic != main_kicker:
            return f"{poetic}   |   {citations[0]}" if citations else poetic

    if first_header and citations:
        return f"{first_header}   |   {citations[0]}"
    return citations[0] if citations else "第二人称沉浸历史传记"


def _fit_font(text: str, kind: str, max_size: int, min_size: int, max_w: float, draw: ImageDraw.ImageDraw):
    size = max_size
    ft = get_font(kind, size, 700)
    while draw.textlength(text, font=ft) > max_w and size > min_size:
        size -= 4
        ft = get_font(kind, size, 700)
    return ft, size


def _draw_centered_stroke_text(
    d: ImageDraw.ImageDraw,
    w: int,
    cy: float,
    text: str,
    kind: str,
    max_size: int,
    min_size: int,
    max_w: float,
    fill: Tuple[int, int, int, int],
    stroke_fill: Tuple[int, int, int, int],
    stroke_w: int,
) -> float:
    ft, _ = _fit_font(text, kind, max_size, min_size, max_w, d)
    tw = d.textlength(text, font=ft)
    bb = d.textbbox((0, 0), text, font=ft)
    x = (w - tw) * 0.5
    y = cy - (bb[1] + bb[3]) * 0.5
    d.text((x, y), text, font=ft, fill=fill, stroke_width=stroke_w, stroke_fill=stroke_fill)
    return y + (bb[3] - bb[1])


def _render_portrait_cover(story: Dict[str, Any], w: int, h: int) -> Image.Image:
    """Render 9:16 (1080x1920) or 3:4 (1080x1440) mobile portrait cover."""
    is_tall = h >= 1800
    bg = _make_cover_bg(
        w,
        h,
        top_rgb=(24, 16, 11),
        bot_rgb=(50, 30, 17),
        glows=[
            ((218, 134, 58), (0.50, 0.72 if is_tall else 0.74), 0.70),
            ((168, 86, 36), (0.50, 0.28 if is_tall else 0.26), 0.34),
        ],
    )
    d = ImageDraw.Draw(bg)

    # Distant mountain silhouette across lower background
    m_base = int(h * 0.78)
    m_amp = int(h * 0.13)
    d.polygon(
        [
            (0, h),
            (0, m_base),
            (int(w * 0.22), m_base - int(m_amp * 0.68)),
            (int(w * 0.48), m_base - int(m_amp * 0.28)),
            (int(w * 0.76), m_base - int(m_amp * 0.88)),
            (w, m_base - int(m_amp * 0.40)),
            (w, h),
        ],
        fill=(30, 19, 13, 212),
    )

    _draw_cover_particles(bg, w, h, t_sec=1.2)

    # Subtle antique double-line outer frame
    d.rectangle([32, 32, w - 32, h - 32], outline=(188, 146, 78, 120), width=2)
    d.rectangle([44, 44, w - 44, h - 44], outline=(188, 146, 78, 62), width=1)

    # Layout vertical anchors (9:16 keeps core block + face inside 3:4 center crop y=[240..1680])
    if is_tall:
        badge_y, eye_y, hero_y = 106, 248, 318
        k1_cy, k2_cy, rule_y = 616, 728, 796
        bar_y, sub_y = 852, 914
        char_scale, char_base_y = 1.68, 1985
        name_sizes = (204, 168, 134)
        k1_max, k2_max = 104, 88
    else:
        badge_y, eye_y, hero_y = 62, 142, 196
        k1_cy, k2_cy, rule_y = 428, 520, 574
        bar_y, sub_y = 616, 664
        char_scale, char_base_y = 1.28, 1510
        name_sizes = (168, 142, 116)
        k1_max, k2_max = 86, 74

    # 1. Top centered era badge pill
    badge_txt = _extract_badge(story)
    ft_badge = get_font("serif", 28, 600)
    bw = d.textlength(badge_txt, font=ft_badge)
    pill_w = bw + 48
    px0 = (w - pill_w) * 0.5
    d.rounded_rectangle(
        [px0, badge_y, px0 + pill_w, badge_y + 50],
        radius=8,
        fill=(38, 25, 16, 210),
        outline=(212, 168, 82, 175),
        width=2,
    )
    d.text((px0 + 24, badge_y + 8), badge_txt, font=ft_badge, fill=(238, 214, 160, 245))

    # 2. Centered eyebrow motif
    eyebrow = _extract_eyebrow(story)
    ft_eye, _ = _fit_font(eyebrow, "serif", 40 if is_tall else 34, 26, w - 140, d)
    ew = d.textlength(eyebrow, font=ft_eye)
    d.text(((w - ew) * 0.5 + 2, eye_y + 2), eyebrow, font=ft_eye, fill=(12, 8, 5, 210))
    d.text(((w - ew) * 0.5, eye_y), eyebrow, font=ft_eye, fill=(228, 188, 106, 240))

    # 3. Centered Calligraphy Hero Name + Red Seal Stamp
    hero = str(story.get("hero", "史传"))
    name_size = name_sizes[0] if len(hero) <= 2 else (name_sizes[1] if len(hero) == 3 else name_sizes[2])
    ft_hero, name_size = _fit_font(hero, "kai", name_size, 84, w - 260, d)
    hero_w = d.textlength(hero, font=ft_hero)
    seal_sz = 86 if is_tall else 72
    seal_gap = 28
    group_w = hero_w + seal_gap + seal_sz
    gx0 = (w - group_w) * 0.5

    for ox, oy in ((4, 6), (2, 3)):
        d.text((gx0 + ox, hero_y + oy), hero, font=ft_hero, fill=(14, 9, 6, 225))
    d.text((gx0, hero_y), hero, font=ft_hero, fill=(246, 238, 220, 255))

    seal_txt = str(story.get("cover", {}).get("seal", "史传"))
    sx0 = gx0 + hero_w + seal_gap
    sy0 = hero_y + int(name_size * 0.24)
    d.rounded_rectangle(
        [sx0, sy0, sx0 + seal_sz, sy0 + seal_sz],
        radius=8,
        fill=(182, 40, 32, 242),
        outline=(236, 194, 128, 200),
        width=2,
    )
    ft_seal = get_font("kai", 38 if len(seal_txt) <= 2 else 28, 700)
    sbb = d.textbbox((0, 0), seal_txt, font=ft_seal)
    d.text(
        (sx0 + seal_sz * 0.5 - (sbb[0] + sbb[2]) * 0.5, sy0 + seal_sz * 0.5 - (sbb[1] + sbb[3]) * 0.5),
        seal_txt,
        font=ft_seal,
        fill=(248, 236, 214, 250),
    )

    # 4. Impact headline (two-line hook kicker or single-line tagline)
    k1, k2, used_hook = _extract_hook_pair(story)
    if k2:
        _draw_centered_stroke_text(
            d,
            w,
            k1_cy,
            k1,
            "kai",
            k1_max,
            56,
            w - 130,
            fill=(246, 196, 82, 255),
            stroke_fill=(20, 8, 4, 255),
            stroke_w=6,
        )
        _draw_centered_stroke_text(
            d,
            w,
            k2_cy,
            k2,
            "kai",
            k2_max,
            48,
            w - 130,
            fill=(236, 74, 58, 255),
            stroke_fill=(18, 6, 4, 255),
            stroke_w=5,
        )
        rule_w = 420
        d.line([((w - rule_w) * 0.5, rule_y), ((w + rule_w) * 0.5, rule_y)], fill=(232, 78, 60, 210), width=4)
    else:
        _draw_centered_stroke_text(
            d,
            w,
            (k1_cy + k2_cy) * 0.5,
            k1,
            "serif",
            84 if is_tall else 72,
            46,
            w - 130,
            fill=(244, 196, 82, 255),
            stroke_fill=(16, 10, 6, 240),
            stroke_w=4,
        )
        rule_w = 360
        d.line([((w - rule_w) * 0.5, rule_y), ((w + rule_w) * 0.5, rule_y)], fill=(218, 168, 74, 195), width=3)

    # 5. Centered golden life-tick bar ("一生 Y 年")
    lifespan = int(story.get("lifespan", 60))
    life_str = f"一生 {lifespan} 年"
    ft_life = get_font("serif", 30 if is_tall else 28, 600)
    life_w = d.textlength(life_str, font=ft_life)
    bar_w = 420 if is_tall else 360
    gap_bar = 22
    total_bar_w = bar_w + gap_bar + life_w
    bx0 = (w - total_bar_w) * 0.5
    n_ticks = 34
    for ti in range(n_ticks):
        tx = bx0 + ti * (bar_w / float(n_ticks - 1))
        half_h = 12 if (ti % 8 == 0) else (8 if (ti % 4 == 0) else 5)
        d.line([(tx, bar_y - half_h), (tx, bar_y + half_h)], fill=(242, 186, 72, 245), width=4)
    d.text((bx0 + bar_w + gap_bar, bar_y - 19), life_str, font=ft_life, fill=(238, 224, 198, 238))

    # 6. Centered chronicle subline
    subline = _extract_subline(story, used_hook=used_hook, main_kicker=k1)
    ft_sub, _ = _fit_font(subline, "serif", 30 if is_tall else 26, 22, w - 130, d)
    sw = d.textlength(subline, font=ft_sub)
    d.text(((w - sw) * 0.5, sub_y), subline, font=ft_sub, fill=(208, 194, 170, 232))

    # 7. Lower hero portrait (2x supersampled puppet)
    char_spec = select_cover_character(story)
    local_puppets.draw_character(bg, w * 0.5, char_base_y, char_scale, char_spec, t_sec=1.2, speech_amp=0.0)

    # Subtle bottom gradient scrim + centered series watermark
    scrim_h = 140 if is_tall else 110
    scrim = Image.new("RGBA", (w, scrim_h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for yi in range(scrim_h):
        a = int(175 * (yi / float(scrim_h)))
        sd.line([(0, yi), (w, yi)], fill=(12, 8, 5, a))
    bg.alpha_composite(scrim, (0, h - scrim_h))

    wm = "第二人称沉浸史传"
    ft_wm = get_font("serif", 24, 400)
    wm_w = d.textlength(wm, font=ft_wm)
    d.text(((w - wm_w) * 0.5, h - (74 if is_tall else 64)), wm, font=ft_wm, fill=(196, 166, 114, 195))
    return bg


def _render_landscape_cover(story: Dict[str, Any]) -> Image.Image:
    """Render classic 1920x1080 widescreen cover."""
    w, h = RATIO_SIZES["16:9"]
    bg = _make_cover_bg(
        w,
        h,
        top_rgb=(24, 16, 11),
        bot_rgb=(54, 32, 18),
        glows=[((218, 134, 58), (0.28, 0.54), 0.68)],
    )
    d = ImageDraw.Draw(bg)

    d.polygon(
        [
            (0, h),
            (0, 770),
            (320, 620),
            (690, 735),
            (1080, 560),
            (1480, 690),
            (1920, 585),
            (1920, h),
        ],
        fill=(30, 19, 13, 210),
    )

    _draw_cover_particles(bg, w, h, t_sec=1.2)

    d.rectangle([40, 40, w - 40, h - 40], outline=(188, 146, 78, 115), width=2)
    d.rectangle([52, 52, w - 52, h - 52], outline=(188, 146, 78, 60), width=1)

    char_spec = select_cover_character(story)
    local_puppets.draw_character(bg, 510, 1175, 1.82, char_spec, t_sec=1.2, speech_amp=0.0)

    badge_txt = _extract_badge(story)
    ft_badge = get_font("serif", 28, 600)
    bw = d.textlength(badge_txt, font=ft_badge)
    d.rounded_rectangle(
        [88, 78, 88 + bw + 44, 128],
        radius=6,
        fill=(38, 25, 16, 200),
        outline=(212, 168, 82, 165),
        width=2,
    )
    d.text((110, 86), badge_txt, font=ft_badge, fill=(238, 214, 160, 240))

    x_left = 955
    max_w = 865

    eyebrow = _extract_eyebrow(story)
    ft_eye = get_font("serif", 36, 600)
    d.text((x_left + 2, 190), eyebrow, font=ft_eye, fill=(12, 8, 5, 200))
    d.text((x_left, 188), eyebrow, font=ft_eye, fill=(224, 184, 102, 235))

    hero = str(story.get("hero", "史传"))
    name_size = 188 if len(hero) <= 2 else (154 if len(hero) == 3 else 122)
    ft_hero = get_font("kai", name_size, 700)
    hero_y = 262
    for ox, oy in ((4, 6), (2, 3)):
        d.text((x_left + ox, hero_y + oy), hero, font=ft_hero, fill=(14, 9, 6, 220))
    d.text((x_left, hero_y), hero, font=ft_hero, fill=(246, 238, 220, 255))

    hero_w = d.textlength(hero, font=ft_hero)
    seal_txt = str(story.get("cover", {}).get("seal", "史传"))
    sx0 = min(w - 180, x_left + hero_w + 34)
    sy0 = hero_y + int(name_size * 0.24)
    d.rounded_rectangle(
        [sx0, sy0, sx0 + 82, sy0 + 82],
        radius=8,
        fill=(178, 40, 32, 238),
        outline=(236, 194, 128, 195),
        width=2,
    )
    ft_seal = get_font("kai", 36 if len(seal_txt) <= 2 else 28, 700)
    sbb = d.textbbox((0, 0), seal_txt, font=ft_seal)
    d.text(
        (sx0 + 41 - (sbb[0] + sbb[2]) * 0.5, sy0 + 41 - (sbb[1] + sbb[3]) * 0.5),
        seal_txt,
        font=ft_seal,
        fill=(248, 236, 214, 248),
    )

    lifespan = int(story.get("lifespan", 60))
    bar_y = 532
    bar_w = 500
    n_ticks = 38
    for ti in range(n_ticks):
        tx = x_left + ti * (bar_w / float(n_ticks - 1))
        half_h = 13 if (ti % 8 == 0) else (9 if (ti % 4 == 0) else 6)
        d.line([(tx, bar_y - half_h), (tx, bar_y + half_h)], fill=(242, 186, 72, 245), width=4)
    ft_life = get_font("serif", 32, 600)
    d.text((x_left + bar_w + 26, bar_y - 20), f"一生 {lifespan} 年", font=ft_life, fill=(238, 224, 198, 235))

    k1, k2, used_hook = _extract_hook_pair(story)
    if k2:
        ft_k1, _ = _fit_font(k1, "kai", 72, 44, max_w, d)
        d.text((x_left, 594), k1, font=ft_k1, fill=(246, 196, 82, 255), stroke_width=4, stroke_fill=(20, 8, 4, 255))
        ft_k2, _ = _fit_font(k2, "kai", 62, 40, max_w, d)
        d.text((x_left, 684), k2, font=ft_k2, fill=(236, 74, 58, 255), stroke_width=4, stroke_fill=(18, 6, 4, 255))
        sub_y = 774
    else:
        ft_tag, _ = _fit_font(k1, "serif", 64, 40, max_w, d)
        tag_y = 602
        d.text((x_left + 3, tag_y + 4), k1, font=ft_tag, fill=(14, 9, 6, 220))
        d.text((x_left, tag_y), k1, font=ft_tag, fill=(244, 196, 82, 255))
        sub_y = 718

    subline = _extract_subline(story, used_hook=used_hook, main_kicker=k1)
    ft_sub = get_font("serif", 30, 400)
    d.text((x_left, sub_y), subline, font=ft_sub, fill=(196, 184, 162, 225))

    wm = "第二人称沉浸史传"
    ft_wm = get_font("serif", 24, 400)
    wm_w = d.textlength(wm, font=ft_wm)
    d.text((w - 88 - wm_w, h - 96), wm, font=ft_wm, fill=(182, 154, 106, 180))
    return bg


def generate_cover(story: Dict[str, Any], out_path: str, ratio: str | None = None) -> str:
    """Render a historical biography cover image (default 9:16 mobile portrait) and save as JPEG."""
    chosen = (ratio or story.get("cover", {}).get("ratio") or DEFAULT_RATIO).strip()
    if chosen not in RATIO_SIZES:
        raise ValueError(f"Unsupported cover ratio {chosen!r}; expected one of {tuple(RATIO_SIZES.keys())}")
    w, h = RATIO_SIZES[chosen]

    if chosen == "16:9":
        bg = _render_landscape_cover(story)
    else:
        bg = _render_portrait_cover(story, w, h)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(out, quality=94)
    print(f"[history-bio-cover] Cover saved: {out} ({w}x{h}, {chosen})", flush=True)
    return str(out)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Historical Biography Cover Image (default 9:16 mobile)")
    parser.add_argument("--story", required=True, help="Path to story JSON config")
    parser.add_argument("--output", required=True, help="Output cover JPG/PNG path")
    parser.add_argument(
        "--ratio",
        default=None,
        choices=tuple(RATIO_SIZES.keys()),
        help="Cover aspect ratio: 9:16 (1080x1920, default), 3:4 (1080x1440), or 16:9 (1920x1080)",
    )
    args = parser.parse_args()

    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    generate_cover(story, args.output, ratio=args.ratio)


if __name__ == "__main__":
    main()

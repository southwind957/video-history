"""
1920x1080 Second-Person Historical Biography Scene Composer (@每天懂三下 style).

Implements:
  - Signature HUD:
      * Top-left  : Era/Year + spaced historical location
      * Top-right : Animated "你 X 岁" + burning golden vertical-tick life bar + "一生 Y 年"
      * Bottom-right: Authentic historical citation (《史记》《汉书》《三国志》...)
      * Bottom-center: Serif subtitle bar with inline {gold:...} & {red:...} keyword highlights
  - 8 Reusable Animated Scene Templates:
      * flag_pass         : Mountain canyon pass, wall, fluttering war flags, wind/rain, back hero
      * candle_portrait   : Dark study curtain, flickering candle glow, expressive portrait + title
      * scroll_edict      : Character + unrolling antique silk/parchment scroll + red seal stamp
      * dialogue_edict    : Two historical figures + centered imperial decree scroll + dramatic header
      * battle_map        : Antique cartographic map + animated glowing marching route arrows & peaks
      * bamboo_slips      : Vertical tied bamboo slips sliding in sequentially + historian attribution
      * candle_extinguish : Solitary flickering candle dimming & extinguishing into rising white smoke
      * hero_finale       : Sunset mountain silhouette, twin banners, hero portrait, vertical golden motto
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from history_puppets import draw_character

W, H = 1920, 1080

# Font discovery (Windows + cross-platform fallback)
def _find_font(candidates: List[str]) -> str:
    for p in candidates:
        if Path(p).exists():
            return p
    return candidates[-1]


SERIF_FONT_PATH = _find_font([
    r"C:\Windows\Fonts\NotoSerifSC-VF.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/System/Library/Fonts/Songti.ttc",
])

KAI_FONT_PATH = _find_font([
    r"C:\Windows\Fonts\simkai.ttf",
    r"C:\Windows\Fonts\simfang.ttf",
    SERIF_FONT_PATH,
])

SANS_FONT_PATH = _find_font([
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
    SERIF_FONT_PATH,
])

_FONT_CACHE: Dict[Tuple[str, int, int], ImageFont.FreeTypeFont] = {}


def get_font(kind: str, size: int, weight: int = 700) -> ImageFont.FreeTypeFont:
    key = (kind, size, weight)
    if key not in _FONT_CACHE:
        path = SERIF_FONT_PATH if kind == "serif" else (KAI_FONT_PATH if kind == "kai" else SANS_FONT_PATH)
        ft = ImageFont.truetype(path, size)
        # Apply variable font weight if supported (e.g. NotoSerifSC-VF.ttf)
        try:
            ft.set_variation_by_axes([weight])
        except Exception:
            pass
        _FONT_CACHE[key] = ft
    return _FONT_CACHE[key]


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(x * math.pi)


# ---------------------------------------------------------------------------
# Background & Atmospheric Lighting Helpers
# ---------------------------------------------------------------------------

def make_vignette_bg(
    top_rgb: Tuple[int, int, int],
    bot_rgb: Tuple[int, int, int],
    glow_rgb: Tuple[int, int, int] = (120, 74, 38),
    glow_pos: Tuple[float, float] = (0.50, 0.52),
    glow_strength: float = 0.42,
    curtain_stripes: bool = False,
) -> Image.Image:
    """Create rich warm-dark historical documentary canvas (RGB -> RGBA)."""
    yv = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    arr = top * (1.0 - yv) + bot * yv
    arr = np.broadcast_to(arr, (H, W, 3)).copy()

    # Radial warm spotlight glow
    yy = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    dx = (xx - glow_pos[0]) * 1.45
    dy = (yy - glow_pos[1]) * 1.15
    rad = np.exp(-(dx * dx + dy * dy) * 3.1)
    arr += rad[..., None] * np.array(glow_rgb, dtype=np.float32)[None, None, :] * glow_strength

    # Subtle vertical drapery/curtain folds (matches @每天懂三下 indoor scenes!)
    if curtain_stripes:
        folds = 0.5 + 0.5 * np.sin(xx * math.pi * 22.0)
        arr *= 0.88 + 0.12 * folds[..., None]

    # Soft outer cinematic vignette
    vx = (xx - 0.5) * 2.0
    vy = (yy - 0.5) * 2.0
    vig = np.clip(1.0 - 0.36 * (vx * vx * 0.7 + vy * vy * 0.8), 0.45, 1.0)
    arr *= vig[..., None]

    out = np.clip(arr, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, "RGB").convert("RGBA")


def draw_fluttering_flag(
    canvas: Image.Image,
    pole_x: float,
    top_y: float,
    pole_h: float,
    flag_w: float,
    flag_h: float,
    label: str,
    fill_rgba: Tuple[int, int, int, int],
    t_sec: float,
    phase: float = 0.0,
) -> None:
    d = ImageDraw.Draw(canvas)
    # Pole & gold finial
    d.line([(pole_x, top_y), (pole_x, top_y + pole_h)], fill=(96, 68, 44, 255), width=6)
    d.ellipse([pole_x - 10, top_y - 10, pole_x + 10, top_y + 10], fill=(232, 184, 72, 255))

    # Sine-wave animated flag cloth polygon
    segs = 14
    top_pts = []
    bot_pts = []
    for i in range(segs + 1):
        u = i / segs
        x = pole_x + 4 + u * flag_w
        wave = math.sin(u * 4.4 - t_sec * 4.8 + phase) * (14.0 * u)
        top_pts.append((x, top_y + 12 + wave))
        bot_pts.append((x, top_y + 12 + flag_h + wave * 0.92))
    poly = top_pts + list(reversed(bot_pts))
    d.polygon(poly, fill=fill_rgba, outline=(218, 174, 86, 210), width=3)

    # Calligraphy character centered on flag
    ft = get_font("kai", int(flag_h * 0.58), 700)
    mid_wave = math.sin(2.2 - t_sec * 4.8 + phase) * 7.0
    cx = pole_x + 4 + flag_w * 0.50
    cy = top_y + 12 + flag_h * 0.50 + mid_wave
    bb = d.textbbox((0, 0), label, font=ft)
    d.text(
        (cx - (bb[0] + bb[2]) * 0.5, cy - (bb[1] + bb[3]) * 0.5),
        label,
        font=ft,
        fill=(24, 18, 14, 235),
    )


def draw_candle(
    canvas: Image.Image,
    cx: float,
    base_y: float,
    height: float,
    t_sec: float,
    lit_factor: float = 1.0,
    smoke_progress: float = 0.0,
) -> None:
    """Draw flickering antique wax candle + soft radial warm glow + optional extinguishing smoke."""
    d = ImageDraw.Draw(canvas)
    cw = max(24.0, height * 0.16)
    top_y = base_y - height

    # Wax body
    d.rounded_rectangle(
        [cx - cw * 0.5, top_y, cx + cw * 0.5, base_y],
        radius=6,
        fill=(218, 206, 182, 255),
        outline=(152, 138, 114, 255),
        width=2,
    )
    # Soft side shading on wax
    d.rectangle([cx + cw * 0.12, top_y + 4, cx + cw * 0.48, base_y - 2], fill=(176, 162, 138, 130))
    # Wick
    d.line([(cx, top_y), (cx, top_y - 16)], fill=(45, 36, 30, 255), width=3)

    if lit_factor > 0.02:
        flicker = 1.0 + 0.08 * math.sin(t_sec * 11.5) + 0.05 * math.cos(t_sec * 19.3)
        sway = math.sin(t_sec * 7.8) * 3.5 * lit_factor
        # Soft radial candle halo
        halo_r = int(210 * lit_factor * flicker)
        if halo_r > 12:
            halo = Image.new("RGBA", (halo_r * 2, halo_r * 2), (0, 0, 0, 0))
            hd = ImageDraw.Draw(halo)
            hd.ellipse([halo_r * 0.25, halo_r * 0.25, halo_r * 1.75, halo_r * 1.75], fill=(255, 178, 72, int(92 * lit_factor)))
            halo = halo.filter(ImageFilter.GaussianBlur(radius=halo_r * 0.34))
            canvas.alpha_composite(halo, (int(cx - halo_r), int(top_y - 28 - halo_r)))

        # Outer & inner teardrop flame
        fh = 56.0 * lit_factor * flicker
        fw = 20.0 * lit_factor * flicker
        fy = top_y - 12
        d.polygon(
            [
                (cx, fy + 4),
                (cx - fw, fy - fh * 0.35),
                (cx + sway, fy - fh),
                (cx + fw, fy - fh * 0.35),
            ],
            fill=(255, 166, 48, int(235 * lit_factor)),
        )
        d.polygon(
            [
                (cx, fy),
                (cx - fw * 0.52, fy - fh * 0.30),
                (cx + sway * 0.7, fy - fh * 0.72),
                (cx + fw * 0.52, fy - fh * 0.30),
            ],
            fill=(255, 248, 210, int(250 * lit_factor)),
        )

    # Curling white smoke ribbon after candle goes out
    if smoke_progress > 0.01:
        sp = min(1.0, smoke_progress)
        smoke = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(smoke)
        pts = []
        steps = 26
        max_rise = 280.0 * sp
        for i in range(steps):
            u = i / float(steps - 1)
            sx = cx + math.sin(u * 5.2 - t_sec * 2.2) * (24.0 * u + 4.0)
            sy = top_y - 18 - u * max_rise
            pts.append((sx, sy))
        alpha_s = int(155 * (1.0 - 0.55 * sp))
        sd.line(pts, fill=(210, 206, 198, alpha_s), width=10, joint="curve")
        smoke = smoke.filter(ImageFilter.GaussianBlur(radius=6))
        canvas.alpha_composite(smoke)


def draw_particles(canvas: Image.Image, t_sec: float, mode: str = "dust") -> None:
    """Draw subtle floating golden dust motes or diagonal wind/rain streaks."""
    d = ImageDraw.Draw(canvas)
    if mode == "rain":
        for i in range(36):
            seed_x = ((i * 197 + 83) % 1920)
            seed_y = ((i * 313 + int(t_sec * (780 + (i % 5) * 90))) % 1160) - 80
            dx = -28
            dy = 95 + (i % 4) * 18
            d.line([(seed_x, seed_y), (seed_x + dx, seed_y + dy)], fill=(196, 188, 174, 58), width=2)
    else:
        for i in range(28):
            bx = (i * 239 + 111) % 1840 + 40
            by = (i * 173 + 67) % 920 + 80
            px = bx + math.sin(t_sec * (0.6 + (i % 4) * 0.15) + i) * 26
            py = (by - t_sec * (14 + (i % 5) * 4)) % 980 + 40
            r = 2 + (i % 3)
            a = int(38 + 32 * math.sin(t_sec * 2.0 + i * 1.3))
            d.ellipse([px - r, py - r, px + r, py + r], fill=(242, 204, 128, max(12, a)))


# ---------------------------------------------------------------------------
# Signature HUD & Highlighted Subtitles
# ---------------------------------------------------------------------------

def draw_hud(
    canvas: Image.Image,
    year_str: str,
    location_str: str,
    age_val: float,
    lifespan: int,
    citation: str,
) -> None:
    d = ImageDraw.Draw(canvas)

    # 1. Top-left: Year + spaced location
    ft_year = get_font("serif", 42, 700)
    ft_loc = get_font("serif", 26, 400)
    d.text((104, 84), year_str, font=ft_year, fill=(244, 237, 224, 245))
    spaced_loc = "  ".join(list(location_str)) if len(location_str) <= 5 else location_str
    d.text((106, 140), spaced_loc, font=ft_loc, fill=(176, 165, 148, 220))

    # 2. Top-right: "你 [AGE] 岁" + burning golden vertical-tick life bar + "一生 [LIFESPAN] 年"
    right_x = 1816
    ft_small = get_font("serif", 32, 500)
    ft_age = get_font("serif", 66, 700)
    age_text = str(max(1, int(round(age_val))))

    w_sui = d.textlength(" 岁", font=ft_small)
    w_age = d.textlength(age_text, font=ft_age)
    w_ni = d.textlength("你 ", font=ft_small)

    x_sui = right_x - w_sui
    x_age = x_sui - w_age - 2
    x_ni = x_age - w_ni - 2

    d.text((x_ni, 98), "你 ", font=ft_small, fill=(235, 228, 215, 240))
    d.text((x_age, 64), age_text, font=ft_age, fill=(242, 186, 72, 255))
    d.text((x_sui, 98), " 岁", font=ft_small, fill=(235, 228, 215, 240))

    # Life-tick bar (48 crisp vertical bars with subtle rhythm every 5th tick)
    bar_w = 316
    bar_x0 = right_x - bar_w
    bar_y_mid = 152
    n_ticks = 48
    frac = max(0.0, min(1.0, age_val / float(max(1, lifespan))))
    lit_ticks = frac * n_ticks

    for ti in range(n_ticks):
        tx = bar_x0 + ti * (bar_w / float(n_ticks - 1))
        # Rhythmic height variation like a precision historical timeline ruler
        half_h = 11 if (ti % 8 == 0) else (8 if (ti % 4 == 0) else 6)
        if ti < lit_ticks:
            col = (240, 186, 74, 245)
        else:
            col = (94, 84, 72, 185)
        d.line([(tx, bar_y_mid - half_h), (tx, bar_y_mid + half_h)], fill=col, width=3)

    # Subtle glowing cursor dot at active age boundary
    cur_x = bar_x0 + frac * bar_w
    d.ellipse([cur_x - 4, bar_y_mid - 15, cur_x + 4, bar_y_mid - 7], fill=(255, 222, 138, 245))

    ft_life = get_font("serif", 22, 400)
    life_str = f"一生 {lifespan} 年"
    wl = d.textlength(life_str, font=ft_life)
    d.text((right_x - wl, 172), life_str, font=ft_life, fill=(158, 148, 132, 215))

    # 3. Bottom-right: historical source citation
    if citation:
        ft_cit = get_font("serif", 23, 400)
        wc = d.textlength(citation, font=ft_cit)
        d.text((1836 - wc, 1022), citation, font=ft_cit, fill=(146, 136, 120, 195))


def _parse_rich_text(text: str) -> List[Tuple[str, Tuple[int, int, int, int]]]:
    """Parse inline {gold:...} and {red:...} markup into (segment, rgba) tokens."""
    pattern = re.compile(r"\{(gold|red):([^}]+)\}")
    tokens: List[Tuple[str, Tuple[int, int, int, int]]] = []
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            tokens.append((text[pos : m.start()], (246, 242, 234, 255)))
        tag, content = m.group(1), m.group(2)
        col = (244, 188, 72, 255) if tag == "gold" else (228, 78, 66, 255)
        tokens.append((content, col))
        pos = m.end()
    if pos < len(text):
        tokens.append((text[pos:], (246, 242, 234, 255)))
    return tokens


def draw_subtitle(canvas: Image.Image, subtitle: str, reveal_frac: float = 1.0) -> None:
    if not subtitle:
        return
    d = ImageDraw.Draw(canvas)
    ft = get_font("serif", 50, 700)
    tokens = _parse_rich_text(subtitle)

    # Measure total width to center cleanly; auto-shrink if very long line
    total_w = sum(d.textlength(seg, font=ft) for seg, _ in tokens)
    if total_w > 1640:
        ft = get_font("serif", 42, 700)
        total_w = sum(d.textlength(seg, font=ft) for seg, _ in tokens)

    x = (W - total_w) * 0.5
    y = 918
    alpha_scale = min(1.0, reveal_frac / 0.12)

    for seg, col in tokens:
        c = (col[0], col[1], col[2], int(col[3] * alpha_scale))
        sh = (12, 9, 6, int(215 * alpha_scale))
        # Crisp multi-offset dark shadow for instant readability
        for ox, oy in ((0, 3), (2, 2), (-2, 2), (0, -1)):
            d.text((x + ox, y + oy), seg, font=ft, fill=sh)
        d.text((x, y), seg, font=ft, fill=c)
        x += d.textlength(seg, font=ft)


def draw_center_title(canvas: Image.Image, title: str, y: float, size: int = 62, color=(238, 228, 206, 245), alpha: float = 1.0) -> None:
    if not title or alpha <= 0.01:
        return
    d = ImageDraw.Draw(canvas)
    ft = get_font("serif", size, 700)
    tw = d.textlength(title, font=ft)
    x = (W - tw) * 0.5
    sh = (14, 10, 6, int(190 * alpha))
    col = (color[0], color[1], color[2], int(color[3] * alpha))
    d.text((x + 3, y + 4), title, font=ft, fill=sh)
    d.text((x, y), title, font=ft, fill=col)


# ---------------------------------------------------------------------------
# Individual Scene Renderers
# ---------------------------------------------------------------------------

def _render_flag_pass(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    # Canyon opening & sunset glow (mirrors @每天懂三下's iconic 剑阁 scene!)
    bg = make_vignette_bg((34, 24, 18), (64, 42, 26), glow_rgb=(210, 122, 54), glow_pos=(0.50, 0.54), glow_strength=0.68)
    d = ImageDraw.Draw(bg)

    # Left & right steep dark canyon cliffs framing the central sky pass
    d.polygon([(0, 0), (630, 0), (540, 360), (600, 680), (510, 1080), (0, 1080)], fill=(68, 56, 44, 255))
    d.polygon([(1920, 0), (1290, 0), (1380, 360), (1320, 680), (1410, 1080), (1920, 1080)], fill=(68, 56, 44, 255))
    # Inner cliff shadow edges
    d.polygon([(0, 0), (560, 0), (470, 380), (520, 720), (440, 1080), (0, 1080)], fill=(48, 39, 30, 210))
    d.polygon([(1920, 0), (1360, 0), (1450, 380), (1400, 720), (1480, 1080), (1920, 1080)], fill=(48, 39, 30, 210))

    # Distant fortress gate / stone altar wall across the pass
    d.rectangle([590, 520, 1330, 770], fill=(108, 96, 78, 255))
    for bx in range(598, 1310, 56):
        d.rectangle([bx, 496, bx + 34, 524], fill=(124, 112, 92, 255))
    # Gate roof + plaque
    d.polygon([(700, 446), (960, 376), (1220, 446)], fill=(46, 36, 30, 255))
    d.rectangle([740, 444, 1180, 520], fill=(104, 34, 26, 255))
    plaque = sc.get("plaque", "")
    if plaque:
        d.rounded_rectangle([852, 448, 1068, 502], radius=6, fill=(24, 28, 40, 255), outline=(228, 184, 80, 230), width=2)
        ft_p = get_font("kai", 36, 700)
        pw = d.textlength(plaque, font=ft_p)
        d.text((960 - pw * 0.5, 454), plaque, font=ft_p, fill=(242, 198, 86, 255))

    # Twin fluttering war flags spaced cleanly around center headline
    flags = sc.get("flags", ["汉", "霍"])
    draw_fluttering_flag(bg, 618, 108, 412, 168, 130, flags[0], (48, 118, 72, 240), t_abs, 0.0)
    draw_fluttering_flag(bg, 1152, 108, 412, 168, 130, flags[-1], (156, 38, 32, 240), t_abs, 1.8)

    # Diagonal wind/rain streaks
    draw_particles(bg, t_abs, mode="rain")

    # Hero standing in back view gazing out
    hero = dict(sc.get("character", {}))
    hero["role"] = "general_back"
    draw_character(bg, 960, 1050, 1.38, hero, t_abs, speech_amp)

    # Dramatic top headline centered cleanly between the twin flags
    a_t = ease_out_cubic(local_t / 0.65)
    draw_center_title(bg, sc.get("header", ""), 262, size=66, color=(244, 200, 96, 255), alpha=a_t)
    return bg


def _render_candle_portrait(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    bg = make_vignette_bg((26, 16, 12), (46, 28, 18), glow_rgb=(130, 80, 42), glow_pos=(0.50, 0.58), glow_strength=0.45, curtain_stripes=True)
    draw_particles(bg, t_abs, mode="dust")

    # Wooden desk bar near bottom
    d = ImageDraw.Draw(bg)
    d.rectangle([280, 965, 1640, 992], fill=(92, 58, 36, 255))
    d.rectangle([320, 992, 344, 1080], fill=(72, 44, 26, 255))
    d.rectangle([1576, 992, 1600, 1080], fill=(72, 44, 26, 255))

    # Character with gentle entrance slide
    enter = ease_out_cubic(local_t / 0.55)
    char_y = 1040 + (1.0 - enter) * 45
    draw_character(bg, 960, char_y, 1.32, sc.get("character", {}), t_abs, speech_amp)

    # Flickering candle on desk
    draw_candle(bg, 1465, 968, 165, t_abs, lit_factor=1.0)

    # Header & optional sub-header
    draw_center_title(bg, sc.get("header", ""), 188, size=62, color=(238, 224, 198, 255), alpha=enter)
    if sc.get("subheader"):
        draw_center_title(bg, sc["subheader"], 268, size=34, color=(224, 114, 82, 235), alpha=enter)
    return bg


def _render_scroll_edict(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    bg = make_vignette_bg((30, 21, 14), (58, 42, 26), glow_rgb=(145, 96, 48), glow_pos=(0.45, 0.55), glow_strength=0.45)
    draw_particles(bg, t_abs, mode="dust")

    enter = ease_out_cubic(local_t / 0.55)
    draw_character(bg, 680, 1050 + (1.0 - enter) * 35, 1.34, sc.get("character", {}), t_abs, speech_amp)
    draw_candle(bg, 355, 990, 185, t_abs, lit_factor=1.0)

    # Unrolling antique parchment vertical scroll on right (mirrors 《凉州上士》!)
    unroll = ease_out_cubic(max(0.0, (local_t - 0.25) / 0.85))
    sx0, sx1 = 1190, 1520
    sy0 = 195
    full_h = 560
    cur_h = max(30, int(full_h * unroll))
    d = ImageDraw.Draw(bg)

    # Wooden top & bottom scroll rollers
    d.rounded_rectangle([sx0 - 18, sy0 - 14, sx1 + 18, sy0 + 8], radius=6, fill=(104, 68, 38, 255))
    # Parchment body gradient approximation
    d.rectangle([sx0, sy0, sx1, sy0 + cur_h], fill=(226, 215, 188, 255), outline=(176, 160, 128, 255), width=2)
    d.rectangle([sx0 + 14, sy0 + 12, sx1 - 14, sy0 + cur_h - 12], outline=(168, 146, 112, 165), width=2)
    d.rounded_rectangle([sx0 - 18, sy0 + cur_h - 6, sx1 + 18, sy0 + cur_h + 16], radius=6, fill=(104, 68, 38, 255))

    # Vertical calligraphy columns inside scroll
    scroll_lines = sc.get("scroll_lines", ["冠军侯"])
    if unroll > 0.45:
        txt_a = ease_out_cubic((unroll - 0.45) / 0.55)
        n_cols = len(scroll_lines)
        fsize = 96 if n_cols == 1 and len(scroll_lines[0]) <= 4 else (56 if n_cols <= 2 else 44)
        ft_v = get_font("kai", fsize, 700)
        col_gap = min(98, (sx1 - sx0 - 60) / max(1, n_cols))
        cx_start = (sx0 + sx1) * 0.5 + (n_cols - 1) * col_gap * 0.5
        for ci, col_txt in enumerate(scroll_lines):
            cx = cx_start - ci * col_gap
            ch_h = fsize * 1.15
            start_y = sy0 + (full_h - len(col_txt) * ch_h) * 0.46
            for k, ch in enumerate(col_txt):
                bb = d.textbbox((0, 0), ch, font=ft_v)
                d.text(
                    (cx - (bb[0] + bb[2]) * 0.5, start_y + k * ch_h),
                    ch,
                    font=ft_v,
                    fill=(42, 28, 18, int(245 * txt_a)),
                )

    # Red imperial seal stamp popping in after scroll unrolls
    seal_t = max(0.0, (local_t - 1.25) / 0.30)
    if seal_t > 0.0 and sc.get("seal"):
        sa = ease_out_cubic(seal_t)
        d.rounded_rectangle([sx0 + 36, sy0 + full_h - 108, sx0 + 104, sy0 + full_h - 40], radius=6, fill=(182, 42, 34, int(230 * sa)), outline=(232, 188, 128, int(180 * sa)), width=2)
        ft_s = get_font("kai", 36, 700)
        bb = d.textbbox((0, 0), sc["seal"], font=ft_s)
        d.text(
            (sx0 + 70 - (bb[0] + bb[2]) * 0.5, sy0 + full_h - 74 - (bb[1] + bb[3]) * 0.5),
            sc["seal"],
            font=ft_s,
            fill=(248, 236, 214, int(245 * sa)),
        )

    # Position header centered gracefully above the left character (zero scroll overlap!)
    if sc.get("header"):
        ft_hd = get_font("serif", 52, 700)
        hw = d.textlength(sc["header"], font=ft_hd)
        hx = 680 - hw * 0.5
        d.text((hx + 3, 214), sc["header"], font=ft_hd, fill=(14, 10, 6, int(190 * enter)))
        d.text((hx, 210), sc["header"], font=ft_hd, fill=(238, 224, 198, int(250 * enter)))
    return bg


def _render_dialogue_edict(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    bg = make_vignette_bg((34, 24, 16), (62, 42, 26), glow_rgb=(176, 108, 52), glow_pos=(0.50, 0.52), glow_strength=0.52)
    draw_particles(bg, t_abs, mode="dust")

    enter = ease_out_cubic(local_t / 0.55)
    # Left & Right characters facing inward
    left_c = sc.get("left_character", {})
    right_c = sc.get("right_character", {})
    draw_character(bg, 560 - (1.0 - enter) * 40, 1055, 1.26, left_c, t_abs, speech_amp * 0.35)
    draw_character(bg, 1360 + (1.0 - enter) * 40, 1055, 1.26, right_c, t_abs, speech_amp)

    # Centered edict scroll floating between them
    unroll = ease_out_cubic(max(0.0, (local_t - 0.3) / 0.7))
    d = ImageDraw.Draw(bg)
    sx0, sx1 = 835, 1085
    sy0, sy1 = 390, 790
    mid_y = (sy0 + sy1) * 0.5
    half_h = int((sy1 - sy0) * 0.5 * unroll)
    if half_h > 10:
        d.rectangle([sx0, mid_y - half_h, sx1, mid_y + half_h], fill=(224, 210, 180, 255), outline=(146, 118, 84, 255), width=3)
        d.rounded_rectangle([sx0 - 16, mid_y - half_h - 10, sx0 + 12, mid_y + half_h + 10], radius=5, fill=(108, 70, 38, 255))
        d.rounded_rectangle([sx1 - 12, mid_y - half_h - 10, sx1 + 16, mid_y + half_h + 10], radius=5, fill=(108, 70, 38, 255))

        lines = sc.get("scroll_lines", ["匈奴未灭", "何以家为"])
        if unroll > 0.55:
            ta = ease_out_cubic((unroll - 0.55) / 0.45)
            ft = get_font("kai", 48, 700)
            gap = 78
            x0 = 960 + (len(lines) - 1) * gap * 0.5
            for ci, txt in enumerate(lines):
                cx = x0 - ci * gap
                start_y = mid_y - len(txt) * 56 * 0.5
                for k, ch in enumerate(txt):
                    bb = d.textbbox((0, 0), ch, font=ft)
                    d.text((cx - (bb[0] + bb[2]) * 0.5, start_y + k * 56), ch, font=ft, fill=(38, 24, 16, int(245 * ta)))

    draw_center_title(bg, sc.get("header", ""), 210, size=62, color=(244, 200, 96, 255), alpha=enter)
    return bg


def _render_battle_map(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    # Antique parchment war-map backdrop
    bg = make_vignette_bg((176, 158, 126), (146, 126, 94), glow_rgb=(235, 215, 172), glow_pos=(0.50, 0.50), glow_strength=0.45)
    d = ImageDraw.Draw(bg)

    # Subtle cartographic grid lines & mountain ridges
    for gx in range(160, 1920, 220):
        d.line([(gx, 0), (gx, H)], fill=(122, 104, 78, 52), width=2)
    for gy in range(140, 1080, 200):
        d.line([(0, gy), (W, gy)], fill=(122, 104, 78, 52), width=2)

    # Stylized mountain range silhouettes (祁连山 / 燕然山)
    mountains = sc.get("mountains", [(680, 620, 160), (880, 560, 190), (1090, 600, 150), (470, 520, 140)])
    for mx, my, mw in mountains:
        pts = [(mx - mw, my), (mx - mw * 0.35, my - mw * 0.52), (mx, my - mw * 0.30), (mx + mw * 0.35, my - mw * 0.62), (mx + mw, my)]
        d.polygon(pts, fill=(126, 106, 76, 150), outline=(96, 78, 54, 190))

    # River / desert corridor curved contour
    d.line([(260, 740), (620, 660), (1020, 590), (1480, 690), (1740, 640)], fill=(108, 128, 134, 125), width=10, joint="curve")

    # Cities / Waypoints & Progressive Animated Glowing Marching Route Arrow!
    waypoints = sc.get("waypoints", [
        {"name": "长安", "x": 1460, "y": 690, "major": True},
        {"name": "陇西", "x": 1180, "y": 610},
        {"name": "焉支山", "x": 860, "y": 500},
        {"name": "祁连山", "x": 540, "y": 420, "target": True},
    ])

    prog = ease_in_out(min(1.0, max(0.0, (local_t - 0.35) / max(1.5, dur * 0.62))))
    n_segs = max(1, len(waypoints) - 1)
    seg_total = prog * n_segs

    # Draw progressive red/gold marching trail
    for si in range(n_segs):
        sf = max(0.0, min(1.0, seg_total - si))
        if sf <= 0.0:
            continue
        p0 = (waypoints[si]["x"], waypoints[si]["y"])
        p1 = (waypoints[si + 1]["x"], waypoints[si + 1]["y"])
        # Slight dramatic arc midpoint
        mx = (p0[0] + p1[0]) * 0.5
        my = (p0[1] + p1[1]) * 0.5 - 48
        pts = []
        steps = 20
        for k in range(steps + 1):
            u = (k / steps) * sf
            qx = (1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * mx + u * u * p1[0]
            qy = (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * my + u * u * p1[1]
            pts.append((qx, qy))
        if len(pts) >= 2:
            d.line(pts, fill=(186, 42, 32, 235), width=12, joint="curve")
            d.line(pts, fill=(244, 198, 86, 210), width=4, joint="curve")
            # Arrowhead at leading tip
            if sf > 0.12:
                tx, ty = pts[-1]
                px, py = pts[-2]
                ang = math.atan2(ty - py, tx - px)
                al = 28
                a1 = (tx - al * math.cos(ang - 0.45), ty - al * math.sin(ang - 0.45))
                a2 = (tx - al * math.cos(ang + 0.45), ty - al * math.sin(ang + 0.45))
                d.polygon([(tx + 6 * math.cos(ang), ty + 6 * math.sin(ang)), a1, a2], fill=(196, 40, 30, 255))

    # Draw waypoint circles & labels
    ft_city = get_font("serif", 32, 700)
    for wi, wp in enumerate(waypoints):
        wx, wy = wp["x"], wp["y"]
        reached = seg_total >= wi - 0.05
        r = 16 if (wp.get("major") or wp.get("target")) else 11
        if wp.get("target") and reached:
            pulse = 1.0 + 0.35 * math.sin(t_abs * 5.0)
            d.ellipse([wx - r * 2.2 * pulse, wy - r * 2.2 * pulse, wx + r * 2.2 * pulse, wy + r * 2.2 * pulse], outline=(196, 46, 36, 160), width=4)
        fill_c = (196, 44, 34, 255) if reached else (92, 78, 58, 220)
        d.ellipse([wx - r, wy - r, wx + r, wy + r], fill=fill_c, outline=(244, 226, 184, 255), width=3)
        tw = d.textlength(wp["name"], font=ft_city)
        d.text((wx - tw * 0.5, wy + r + 10), wp["name"], font=ft_city, fill=(44, 30, 18, 245))

    # Dark top/bottom gradient scrim so white HUD & subtitles remain 100% crisp!
    scrim = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(scrim)
    for y_i in range(230):
        a = int(195 * (1.0 - y_i / 230.0))
        sd.line([(0, y_i), (W, y_i)], fill=(22, 16, 11, a))
    for y_i in range(250):
        a = int(215 * (y_i / 250.0))
        sd.line([(0, H - 250 + y_i), (W, H - 250 + y_i)], fill=(22, 16, 11, a))
    bg.alpha_composite(scrim)

    draw_center_title(bg, sc.get("header", ""), 215, size=56, color=(74, 36, 18, 255), alpha=ease_out_cubic(local_t / 0.5))
    return bg


def _render_bamboo_slips(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    # Dark obsidian archive backdrop (mirrors @每天懂三下's 陈寿竹简史评!)
    bg = make_vignette_bg((18, 14, 10), (34, 25, 16), glow_rgb=(135, 92, 42), glow_pos=(0.56, 0.50), glow_strength=0.38)
    draw_particles(bg, t_abs, mode="dust")
    d = ImageDraw.Draw(bg)

    # Historian attribution on left
    hist = sc.get("historian", "司马迁说")
    ft_h = get_font("serif", 42, 600)
    ha = ease_out_cubic(local_t / 0.5)
    d.text((310, 460), hist, font=ft_h, fill=(212, 198, 174, int(235 * ha)))

    # Tied vertical bamboo slips appearing right-to-left sequentially
    slips = sc.get("slips", ["少言不泄", "有气敢任", "然少而侍中", "贵不省士"])
    n = len(slips)
    slip_w = 96
    gap = 26
    total_w = n * slip_w + (n - 1) * gap
    x_right_end = 1040 + total_w * 0.5
    sy0, sy1 = 235, 805

    # Horizontal hemp cord ties behind slips
    cord_prog = ease_out_cubic(local_t / 1.2)
    cord_x0 = x_right_end - total_w * cord_prog
    for cy in (sy0 + 78, sy1 - 78):
        d.line([(cord_x0 - 20, cy), (x_right_end + 20, cy)], fill=(148, 114, 68, 220), width=6)

    ft_b = get_font("kai", 52, 700)
    for idx, text in enumerate(slips):
        # Right-to-left traditional Chinese reading order
        delay = 0.25 + idx * 0.45
        p = ease_out_cubic(max(0.0, (local_t - delay) / 0.55))
        if p <= 0.01:
            continue
        sx = x_right_end - (idx + 1) * slip_w - idx * gap
        y_off = (1.0 - p) * 60
        # Bamboo wood strip
        d.rounded_rectangle(
            [sx, sy0 + y_off, sx + slip_w, sy1 + y_off],
            radius=8,
            fill=(214, 184, 126, int(250 * p)),
            outline=(142, 108, 60, int(250 * p)),
            width=3,
        )
        # Subtle inner grain edge highlight
        d.line([(sx + 8, sy0 + 12 + y_off), (sx + 8, sy1 - 12 + y_off)], fill=(238, 218, 168, int(130 * p)), width=3)
        # Binding knots on slip
        for cy in (sy0 + 78 + y_off, sy1 - 78 + y_off):
            d.line([(sx - 2, cy), (sx + slip_w + 2, cy)], fill=(122, 88, 46, int(240 * p)), width=6)

        # Vertical calligraphy text
        ch_step = min(84, (sy1 - sy0 - 180) / max(1, len(text)))
        start_y = sy0 + 96 + ((sy1 - sy0 - 192) - len(text) * ch_step) * 0.5 + y_off
        for k, ch in enumerate(text):
            bb = d.textbbox((0, 0), ch, font=ft_b)
            d.text(
                (sx + slip_w * 0.5 - (bb[0] + bb[2]) * 0.5, start_y + k * ch_step),
                ch,
                font=ft_b,
                fill=(38, 24, 14, int(245 * p)),
            )

    return bg


def _render_candle_extinguish(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    # Flame dies gracefully around 45% into scene, releasing curling white smoke
    out_t = dur * 0.45
    if local_t < out_t:
        lit = 1.0 - 0.15 * (local_t / max(0.1, out_t))
        smoke_p = 0.0
    else:
        fade = min(1.0, (local_t - out_t) / 0.55)
        lit = max(0.0, (1.0 - fade) * 0.85)
        smoke_p = min(1.0, (local_t - out_t) / max(1.0, dur - out_t))

    bg = make_vignette_bg((14, 11, 9), (24, 18, 13), glow_rgb=(160, 96, 40), glow_pos=(0.50, 0.54), glow_strength=0.42 * lit + 0.04)
    draw_candle(bg, 960, 745, 225, t_abs, lit_factor=lit, smoke_progress=smoke_p)

    # Poetic date epitaph directly under candle
    a = ease_out_cubic(local_t / 0.7)
    draw_center_title(bg, sc.get("header", ""), 785, size=34, color=(196, 184, 162, 230), alpha=a)
    return bg


def _render_hero_finale(sc: Dict[str, Any], local_t: float, dur: float, t_abs: float, speech_amp: float) -> Image.Image:
    bg = make_vignette_bg((36, 22, 14), (72, 40, 22), glow_rgb=(220, 128, 52), glow_pos=(0.50, 0.52), glow_strength=0.62)
    d = ImageDraw.Draw(bg)

    # Distant Qilian Mountain silhouette (祁连山冢意象)
    d.polygon([(0, 1080), (0, 760), (420, 560), (760, 680), (1180, 510), (1560, 660), (1920, 580), (1920, 1080)], fill=(38, 24, 16, 215))

    # Flanking war flags pushed outward cleanly so motto has zero pole overlap
    flags = sc.get("flags", ["汉", "霍"])
    draw_fluttering_flag(bg, 165, 225, 650, 180, 140, flags[0], (48, 118, 72, 235), t_abs, 0.4)
    draw_fluttering_flag(bg, 1595, 225, 650, 180, 140, flags[-1], (162, 40, 32, 235), t_abs, 2.2)

    draw_particles(bg, t_abs, mode="dust")

    # Hero majestic front close-up portrait
    enter = ease_out_cubic(local_t / 0.65)
    draw_character(bg, 960, 1105 + (1.0 - enter) * 40, 1.56, sc.get("character", {}), t_abs, speech_amp)

    # Vertical golden poetic couplet cleanly placed between hero and right banner
    motto = sc.get("motto", ["封狼居胥", "饮马瀚海"])
    ft_m = get_font("kai", 48, 700)
    mx0 = 1445
    for ci, line in enumerate(motto):
        cx = mx0 - ci * 74
        for k, ch in enumerate(line):
            bb = d.textbbox((0, 0), ch, font=ft_m)
            d.text(
                (cx - (bb[0] + bb[2]) * 0.5, 375 + k * 60),
                ch,
                font=ft_m,
                fill=(244, 200, 96, int(240 * enter)),
            )

    # Hero name cleanly below the couplet
    if sc.get("hero_name"):
        ft_n = get_font("kai", 56, 700)
        nw = d.textlength(sc["hero_name"], font=ft_n)
        d.text((1408 - nw * 0.5, 655), sc["hero_name"], font=ft_n, fill=(238, 224, 196, int(235 * enter)))

    return bg


SCENE_RENDERERS = {
    "flag_pass": _render_flag_pass,
    "candle_portrait": _render_candle_portrait,
    "scroll_edict": _render_scroll_edict,
    "dialogue_edict": _render_dialogue_edict,
    "battle_map": _render_battle_map,
    "bamboo_slips": _render_bamboo_slips,
    "candle_extinguish": _render_candle_extinguish,
    "hero_finale": _render_hero_finale,
}


# ---------------------------------------------------------------------------
# Master Frame Composer (Timeline + Smooth Age-Bar Interpolation + Crossfade)
# ---------------------------------------------------------------------------

def render_video_frame(
    story: Dict[str, Any],
    timeline: List[Dict[str, Any]],
    frame_idx: int,
    fps: int,
    speech_amp: float,
) -> np.ndarray:
    t_abs = frame_idx / float(fps)
    scenes = story["scenes"]
    lifespan = int(story.get("lifespan", 24))

    # Locate active scene
    active_i = len(timeline) - 1
    for i, tm in enumerate(timeline):
        if t_abs < float(tm["end_s"]):
            active_i = i
            break

    tm = timeline[active_i]
    sc = scenes[active_i]
    local_t = max(0.0, t_abs - float(tm["start_s"]))
    dur = float(tm["duration_s"])

    # Smooth age interpolation during the first 0.55s of a scene transition
    prev_age = float(scenes[active_i - 1]["age"]) if active_i > 0 else float(sc["age"])
    cur_age = float(sc["age"])
    age_blend = ease_out_cubic(local_t / 0.55)
    display_age = prev_age + (cur_age - prev_age) * age_blend

    # Render current scene
    fn = SCENE_RENDERERS.get(sc.get("type", "candle_portrait"), _render_candle_portrait)
    img = fn(sc, local_t, dur, t_abs, speech_amp)

    # Smooth 0.35s cross-dissolve from previous scene at scene boundary
    xfade_s = 0.35
    if active_i > 0 and local_t < xfade_s:
        prev_sc = scenes[active_i - 1]
        prev_tm = timeline[active_i - 1]
        prev_fn = SCENE_RENDERERS.get(prev_sc.get("type", "candle_portrait"), _render_candle_portrait)
        prev_img = prev_fn(prev_sc, float(prev_tm["duration_s"]), float(prev_tm["duration_s"]), t_abs, 0.0)
        alpha = ease_in_out(local_t / xfade_s)
        img = Image.blend(prev_img, img, alpha)
    elif active_i == 0 and t_abs < 0.45:
        # Gentle fade-in from black at video start
        black = Image.new("RGBA", (W, H), (10, 8, 6, 255))
        img = Image.blend(black, img, ease_out_cubic(t_abs / 0.45))

    # Overlay persistent HUD (stays crisp across transitions!)
    draw_hud(
        img,
        year_str=sc.get("year", ""),
        location_str=sc.get("location", ""),
        age_val=display_age,
        lifespan=lifespan,
        citation=sc.get("citation", ""),
    )

    # Overlay highlighted bottom serif subtitle
    draw_subtitle(img, sc.get("subtitle", ""), reveal_frac=min(1.0, local_t / 0.35))

    # Gentle fade-out on final 0.9s of video
    total_end = float(timeline[-1]["end_s"]) + 1.4
    rem = total_end - t_abs
    if rem < 0.9:
        black = Image.new("RGBA", (W, H), (10, 8, 6, 255))
        img = Image.blend(black, img, max(0.0, rem / 0.9))

    return np.asarray(img.convert("RGB"), dtype=np.uint8)

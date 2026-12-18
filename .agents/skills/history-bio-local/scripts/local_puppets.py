"""
Workspace-local Character Puppet Renderer extending upstream history_puppets.py.

Supports all upstream roles plus customizable ethnic minority roles:
  - ethnic_noble, ethnic_warrior, ethnic_scholar
  - Configurable collar_style: "side_fasten" | "round" | "cross"
  - Configurable headgear: "fur_hat" | "turban" | "conical_hat" | "silver_crown" | "official_winter" | "gelug_hat" | "none"
  - Configurable fur_trim, fur_color, sash_color, pattern_color, braids, ornaments
"""

from __future__ import annotations

import math
import sys
from pathlib import Path
from typing import Any, Dict, Tuple

from PIL import Image, ImageDraw

UPSTREAM_SCRIPTS_DIR = (
    Path(__file__).resolve().parents[2]
    / "history-bio-reel"
    / ".agents"
    / "skills"
    / "history-bio-reel"
    / "scripts"
)
if str(UPSTREAM_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(UPSTREAM_SCRIPTS_DIR))

from history_puppets import _rgba, draw_character as _base_draw_character  # noqa: E402

RGBA = Tuple[int, int, int, int]
ETHNIC_ROLES = {"ethnic_noble", "ethnic_warrior", "ethnic_scholar"}


def _draw_ethnic_character(
    canvas: Image.Image,
    cx: float,
    base_y: float,
    scale: float,
    spec: Dict[str, Any],
    t_sec: float,
    speech_amp: float = 0.0,
) -> None:
    pw = int(round(560 * scale))
    ph = int(round(680 * scale))
    if pw < 32 or ph < 32:
        return

    S = 2
    patch = Image.new("RGBA", (pw * S, ph * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)

    ox = pw * S * 0.5
    oy = ph * S * 0.94
    u = scale * S

    role = spec.get("role", "ethnic_noble")
    robe_col = _rgba(spec.get("robe_color", "#2C586E"))
    robe_dark = _rgba(spec.get("robe_dark", "#1D3B4B"))
    collar_col = _rgba(spec.get("collar_color", "#D4A143"))
    trim_col = _rgba(spec.get("trim_color", "#D9A441"))
    sash_col = _rgba(spec.get("sash_color", "#9E2A24"))
    pattern_col = _rgba(spec.get("pattern_color", "#C9963B"))
    cape_col = _rgba(spec.get("cape_color", "#7E1F1B"))
    cape_dark = _rgba(spec.get("cape_dark", "#541310"))
    fur_col = _rgba(spec.get("fur_color", "#EAE2D3"))
    fur_shade = _rgba(spec.get("fur_shade", "#CFC3AE"))
    skin_col = _rgba(spec.get("skin_color", "#DFBA96"))
    skin_shade = _rgba(spec.get("skin_shade", "#C79C75"))
    hair_col = _rgba(spec.get("hair_color", "#201B18"))
    helmet_col = _rgba(spec.get("helmet_color", "#9CA6B2"))

    collar_style = spec.get("collar_style", "side_fasten")  # side_fasten, round, cross
    headgear = spec.get("headgear", "fur_hat")  # fur_hat, turban, conical_hat, silver_crown, official_winter, gelug_hat, none
    fur_trim = bool(spec.get("fur_trim", role in ("ethnic_noble", "ethnic_warrior")))
    braids = bool(spec.get("braids", False))
    ornaments = spec.get("ornaments", "gold_pendant")  # gold_pendant, silver_torque, coral_beads, none
    expression = spec.get("expression", "determined")
    has_beard = bool(spec.get("beard", False))
    beard_style = spec.get("beard_style", "short")

    breath = math.sin(t_sec * 2.1 + cx * 0.01) * 3.5 * u
    head_tilt_y = math.sin(t_sec * 1.6 + 0.5) * 2.2 * u
    blink_cycle = (t_sec + (cx * 0.003)) % 3.9
    is_blink = 3.72 < blink_cycle < 3.86

    # 1. Optional rear cloak / cape (for noble & warrior)
    if role in ("ethnic_noble", "ethnic_warrior") or spec.get("cape_color"):
        sway = math.sin(t_sec * 2.5 + cx * 0.01) * 8.0 * u
        d.polygon(
            [
                (ox - 116 * u, oy - 318 * u + breath),
                (ox + 116 * u, oy - 318 * u + breath),
                (ox + 154 * u + sway, oy),
                (ox - 154 * u + sway, oy),
            ],
            fill=cape_col,
        )
        d.polygon(
            [
                (ox - 116 * u, oy - 318 * u + breath),
                (ox - 88 * u, oy - 318 * u + breath),
                (ox - 118 * u + sway, oy),
                (ox - 154 * u + sway, oy),
            ],
            fill=cape_dark,
        )

    # 2. Robe torso & wide/fitted sleeves
    ty = oy - 320 * u + breath
    d.rounded_rectangle(
        [ox - 110 * u, ty, ox + 110 * u, oy + 12 * u],
        radius=42 * u,
        fill=robe_col,
        outline=robe_dark,
        width=max(2, int(3.5 * u)),
    )
    for side in (-1, 1):
        d.polygon(
            [
                (ox + side * 96 * u, ty + 20 * u),
                (ox + side * 136 * u, ty + 178 * u),
                (ox + side * 106 * u, oy + 8 * u),
                (ox + side * 44 * u, oy + 8 * u),
            ],
            fill=robe_col,
            outline=robe_dark,
        )
        if fur_trim:
            # Textured cuff fur trim
            d.rounded_rectangle(
                [ox + side * 72 * u - 32 * u, ty + 162 * u, ox + side * 72 * u + 32 * u, ty + 190 * u],
                radius=12 * u,
                fill=fur_col,
                outline=fur_shade,
                width=max(1, int(2 * u)),
            )

    # 3. Ethnic Collar Styles (side_fasten / round / cross)
    if collar_style == "round":
        # Round-collar robe + brocade chest badge (补子/锦纹)
        d.arc(
            [ox - 54 * u, ty - 18 * u, ox + 54 * u, ty + 62 * u],
            10,
            170,
            fill=collar_col,
            width=max(4, int(18 * u)),
        )
        d.rounded_rectangle(
            [ox - 46 * u, ty + 74 * u, ox + 46 * u, ty + 154 * u],
            radius=8 * u,
            fill=robe_dark,
            outline=pattern_col,
            width=max(2, int(3.5 * u)),
        )
        d.polygon(
            [(ox, ty + 84 * u), (ox + 30 * u, ty + 114 * u), (ox, ty + 144 * u), (ox - 30 * u, ty + 114 * u)],
            fill=pattern_col,
        )
    elif collar_style == "cross":
        d.line([(ox - 48 * u, ty + 2 * u), (ox + 36 * u, ty + 168 * u)], fill=collar_col, width=max(4, int(20 * u)))
        d.line([(ox + 48 * u, ty + 2 * u), (ox - 16 * u, ty + 116 * u)], fill=collar_col, width=max(4, int(20 * u)))
        d.line([(ox - 48 * u, ty + 2 * u), (ox + 36 * u, ty + 168 * u)], fill=pattern_col, width=max(2, int(6 * u)))
    else:
        # "side_fasten": Asymmetric diagonal wrap-front robe (大襟斜襟/右衽)
        d.line(
            [(ox - 44 * u, ty + 4 * u), (ox + 58 * u, ty + 96 * u), (ox + 58 * u, oy + 6 * u)],
            fill=collar_col,
            width=max(4, int(18 * u)),
            joint="curve",
        )
        d.line(
            [(ox - 44 * u, ty + 4 * u), (ox + 58 * u, ty + 96 * u), (ox + 58 * u, oy + 6 * u)],
            fill=pattern_col,
            width=max(2, int(5 * u)),
            joint="curve",
        )
        # Decorative ornamental frog buttons along diagonal placket
        for bx, by_off in ((10, 48), (44, 82), (58, 128), (58, 174)):
            d.ellipse(
                [ox + bx * u - 6 * u, ty + by_off * u - 6 * u, ox + bx * u + 6 * u, ty + by_off * u + 6 * u],
                fill=trim_col,
                outline=robe_dark,
                width=max(1, int(1.5 * u)),
            )

    # 4. Warrior pauldrons or Noble fur collar wrap
    if role == "ethnic_warrior":
        for side in (-1, 1):
            px = ox + side * 112 * u
            py = ty + 30 * u
            pr = 46 * u
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=helmet_col, outline=trim_col, width=max(2, int(3.5 * u)))
            d.ellipse([px - pr * 0.56, py - pr * 0.56, px + pr * 0.56, py + pr * 0.56], fill=trim_col)
    if fur_trim:
        for seg in range(-76, 77, 26):
            r = 22 * u
            d.ellipse(
                [ox + seg * u - r, ty - 6 * u, ox + seg * u + r, ty + 36 * u],
                fill=fur_col,
                outline=fur_shade,
                width=max(1, int(1.8 * u)),
            )

    # 5. Waist sash & ornamental belt plaque
    by = ty + 216 * u
    d.rounded_rectangle(
        [ox - 108 * u, by, ox + 108 * u, by + 34 * u],
        radius=8 * u,
        fill=sash_col,
        outline=trim_col,
        width=max(2, int(3 * u)),
    )
    d.rounded_rectangle(
        [ox - 26 * u, by - 4 * u, ox + 26 * u, by + 38 * u],
        radius=8 * u,
        fill=trim_col,
        outline=(255, 238, 188, 255),
        width=max(1, int(2 * u)),
    )

    # 6. Chest Ornaments (silver_torque / coral_beads / gold_pendant)
    if ornaments == "silver_torque":
        s_col = (224, 232, 240, 255)
        s_hi = (248, 252, 255, 255)
        for ring_i in range(3):
            rw = (64 + ring_i * 14) * u
            rh = (36 + ring_i * 12) * u
            d.arc([ox - rw, ty + 2 * u, ox + rw, ty + 34 * u + rh], 12, 168, fill=s_col, width=max(2, int(7 * u)))
            d.arc([ox - rw, ty + 2 * u, ox + rw, ty + 34 * u + rh], 20, 160, fill=s_hi, width=max(1, int(2 * u)))
    elif ornaments == "coral_beads":
        for bi in range(-5, 6):
            ang = bi * 0.24
            bx = ox + math.sin(ang) * 58 * u
            by_b = ty + 18 * u + math.cos(ang) * 44 * u
            b_col = (204, 58, 44, 255) if (bi % 2 == 0) else (58, 156, 156, 255)
            br = (9 if bi == 0 else 7) * u
            d.ellipse([bx - br, by_b - br, bx + br, by_b + br], fill=b_col, outline=trim_col, width=max(1, int(1.5 * u)))
    elif ornaments == "gold_pendant":
        d.arc([ox - 46 * u, ty - 6 * u, ox + 46 * u, ty + 78 * u], 15, 165, fill=trim_col, width=max(2, int(4.5 * u)))
        d.ellipse([ox - 18 * u, ty + 62 * u, ox + 18 * u, ty + 98 * u], fill=trim_col, outline=(255, 236, 178, 255), width=max(1, int(2 * u)))

    # 7. Neck, Ears, Hair & Optional Side Braids
    hy = oy - 422 * u + breath + head_tilt_y
    d.rounded_rectangle([ox - 24 * u, hy + 58 * u, ox + 24 * u, ty + 26 * u], radius=10 * u, fill=skin_shade)

    if braids:
        for side in (-1, 1):
            bx_base = ox + side * 68 * u
            for seg_i in range(7):
                sy = hy + 38 * u + seg_i * 22 * u
                sway_b = math.sin(t_sec * 2.4 + seg_i * 0.4) * (2.5 * u)
                d.ellipse(
                    [bx_base + sway_b - 11 * u, sy - 12 * u, bx_base + sway_b + 11 * u, sy + 12 * u],
                    fill=hair_col,
                    outline=(54, 46, 40, 220),
                    width=max(1, int(1.5 * u)),
                )
            d.ellipse([bx_base - 8 * u, hy + 186 * u, bx_base + 8 * u, hy + 202 * u], fill=trim_col)

    for side in (-1, 1):
        d.ellipse([ox + side * 76 * u - 14 * u, hy - 4 * u, ox + side * 76 * u + 14 * u, hy + 34 * u], fill=skin_shade)
    d.ellipse([ox - 78 * u, hy - 86 * u, ox + 78 * u, hy + 28 * u], fill=hair_col)

    # 8. Face Shape
    face_pts = [
        (ox - 72 * u, hy - 44 * u),
        (ox + 72 * u, hy - 44 * u),
        (ox + 66 * u, hy + 30 * u),
        (ox + 34 * u, hy + 82 * u),
        (ox, hy + 94 * u),
        (ox - 34 * u, hy + 82 * u),
        (ox - 66 * u, hy + 30 * u),
    ]
    d.polygon(face_pts, fill=skin_col)
    d.polygon(
        [
            (ox + 36 * u, hy - 40 * u),
            (ox + 72 * u, hy - 40 * u),
            (ox + 66 * u, hy + 30 * u),
            (ox + 34 * u, hy + 82 * u),
            (ox + 16 * u, hy + 88 * u),
            (ox + 42 * u, hy + 24 * u),
        ],
        fill=(skin_shade[0], skin_shade[1], skin_shade[2], 95),
    )

    # 9. Eyes & Eyebrows
    eye_y = hy + 4 * u
    for side in (-1, 1):
        ex = ox + side * 31 * u
        if is_blink:
            d.line([(ex - 16 * u, eye_y), (ex + 16 * u, eye_y)], fill=hair_col, width=max(2, int(3.5 * u)))
        else:
            d.ellipse([ex - 17 * u, eye_y - 11 * u, ex + 17 * u, eye_y + 11 * u], fill=(248, 245, 240, 255), outline=hair_col, width=max(1, int(2.2 * u)))
            d.ellipse([ex - 7.5 * u, eye_y - 7.5 * u, ex + 7.5 * u, eye_y + 7.5 * u], fill=hair_col)
            d.ellipse([ex - 3.5 * u, eye_y - 5.5 * u, ex + 0.5 * u, eye_y - 1.5 * u], fill=(255, 255, 255, 220))

        by_in = eye_y - 20 * u
        by_out = eye_y - 24 * u
        if expression in ("determined", "stern"):
            by_in = eye_y - 15 * u
            by_out = eye_y - 27 * u
        elif expression == "solemn":
            by_in = eye_y - 24 * u
            by_out = eye_y - 17 * u
        d.line([(ex - side * 16 * u, by_in), (ex + side * 20 * u, by_out)], fill=hair_col, width=max(2, int(6.5 * u)))

    # 10. Nose
    d.line([(ox, hy + 6 * u), (ox - 5 * u, hy + 34 * u), (ox + 6 * u, hy + 36 * u)], fill=skin_shade, width=max(2, int(3 * u)))

    # 11. Beard & Lip-Sync Mouth
    my = hy + 56 * u
    if has_beard:
        if beard_style == "long":
            d.polygon(
                [(ox - 28 * u, my - 6 * u), (ox + 28 * u, my - 6 * u), (ox + 34 * u, my + 128 * u), (ox, my + 156 * u), (ox - 34 * u, my + 128 * u)],
                fill=hair_col,
            )
        else:
            d.arc([ox - 28 * u, my - 12 * u, ox + 28 * u, my + 16 * u], 195, 345, fill=hair_col, width=max(2, int(5.5 * u)))
            d.polygon([(ox - 14 * u, my + 12 * u), (ox + 14 * u, my + 12 * u), (ox, my + 56 * u)], fill=hair_col)

    open_h = min(13.0, max(0.0, speech_amp * 22.0)) * u
    if open_h > 2.2 * u:
        d.ellipse([ox - 14 * u, my - open_h * 0.45, ox + 14 * u, my + open_h * 0.75], fill=(115, 42, 38, 255), outline=hair_col, width=max(1, int(2 * u)))
    else:
        if expression == "calm":
            d.arc([ox - 15 * u, my - 8 * u, ox + 15 * u, my + 8 * u], 15, 165, fill=(110, 52, 46, 255), width=max(2, int(3 * u)))
        else:
            d.line([(ox - 14 * u, my + 2 * u), (ox + 14 * u, my + 2 * u)], fill=(105, 48, 42, 255), width=max(2, int(3.2 * u)))

    # 12. Ethnic Headgear
    if headgear == "fur_hat":
        # Domed nomadic winter hat with fluffy fur brim & top tassel
        d.pieslice([ox - 78 * u, hy - 126 * u, ox + 78 * u, hy + 8 * u], 180, 360, fill=robe_col, outline=trim_col, width=max(2, int(3 * u)))
        d.rounded_rectangle([ox - 92 * u, hy - 68 * u, ox + 92 * u, hy - 26 * u], radius=20 * u, fill=fur_col, outline=fur_shade, width=max(2, int(3 * u)))
        d.ellipse([ox - 12 * u, hy - 138 * u, ox + 12 * u, hy - 114 * u], fill=trim_col)
        sway_t = math.sin(t_sec * 3.8) * 10 * u
        d.polygon([(ox - 6 * u, hy - 126 * u), (ox + 6 * u, hy - 126 * u), (ox + 18 * u + sway_t, hy - 156 * u), (ox - 10 * u + sway_t, hy - 150 * u)], fill=sash_col)
    elif headgear == "turban":
        # Layered wrapped cloth turban with front jewel brooch
        t_col = _rgba(spec.get("headgear_color", "#EAE3D2"))
        t_shade = _rgba(spec.get("headgear_shade", "#C8BEAA"))
        d.rounded_rectangle([ox - 84 * u, hy - 112 * u, ox + 84 * u, hy - 34 * u], radius=34 * u, fill=t_col, outline=t_shade, width=max(2, int(3 * u)))
        d.line([(ox - 78 * u, hy - 78 * u), (ox + 78 * u, hy - 56 * u)], fill=t_shade, width=max(2, int(4 * u)))
        d.line([(ox - 78 * u, hy - 54 * u), (ox + 78 * u, hy - 84 * u)], fill=t_shade, width=max(2, int(4 * u)))
        d.ellipse([ox - 14 * u, hy - 86 * u, ox + 14 * u, hy - 58 * u], fill=trim_col, outline=sash_col, width=max(2, int(2.5 * u)))
    elif headgear == "conical_hat":
        # Wide-brimmed conical bamboo/felt hat
        hat_col = _rgba(spec.get("headgear_color", "#C8AD76"))
        hat_dark = _rgba(spec.get("headgear_shade", "#967C4D"))
        d.polygon([(ox - 134 * u, hy - 42 * u), (ox, hy - 136 * u), (ox + 134 * u, hy - 42 * u)], fill=hat_col, outline=hat_dark, width=max(2, int(3 * u)))
        d.ellipse([ox - 12 * u, hy - 144 * u, ox + 12 * u, hy - 124 * u], fill=trim_col)
        d.line([(ox - 54 * u, hy - 42 * u), (ox, hy + 88 * u), (ox + 54 * u, hy - 42 * u)], fill=hat_dark, width=max(1, int(2.2 * u)))
    elif headgear == "silver_crown":
        # Ornate silver crown headdress with crescent horns & hanging pendants
        s_col = (224, 232, 240, 255)
        s_dark = (146, 158, 172, 255)
        d.rounded_rectangle([ox - 80 * u, hy - 74 * u, ox + 80 * u, hy - 36 * u], radius=10 * u, fill=s_col, outline=s_dark, width=max(2, int(3 * u)))
        d.polygon([(ox - 68 * u, hy - 74 * u), (ox - 86 * u, hy - 138 * u), (ox - 28 * u, hy - 74 * u)], fill=s_col, outline=s_dark)
        d.polygon([(ox + 68 * u, hy - 74 * u), (ox + 86 * u, hy - 138 * u), (ox + 28 * u, hy - 74 * u)], fill=s_col, outline=s_dark)
        d.polygon([(ox - 24 * u, hy - 74 * u), (ox, hy - 148 * u), (ox + 24 * u, hy - 74 * u)], fill=s_col, outline=s_dark)
        for px in (-62, -32, 0, 32, 62):
            d.ellipse([ox + px * u - 5 * u, hy - 60 * u, ox + px * u + 5 * u, hy - 50 * u], fill=(204, 58, 44, 255))
            d.line([(ox + px * u, hy - 36 * u), (ox + px * u, hy - 16 * u)], fill=s_col, width=max(1, int(2 * u)))
    elif headgear == "official_winter":
        # Fur-rimmed winter court hat with crimson silk fringe & top finial
        d.pieslice([ox - 80 * u, hy - 118 * u, ox + 80 * u, hy + 10 * u], 180, 360, fill=(32, 34, 42, 255), outline=trim_col, width=max(2, int(2.5 * u)))
        for ang_deg in range(200, 341, 14):
            rad_a = math.radians(ang_deg)
            fx = ox + math.cos(rad_a) * 76 * u
            fy = hy - 54 * u + math.sin(rad_a) * 60 * u
            d.line([(ox, hy - 116 * u), (fx, fy)], fill=(172, 38, 32, 235), width=max(2, int(3.5 * u)))
        d.rounded_rectangle([ox - 92 * u, hy - 64 * u, ox + 92 * u, hy - 32 * u], radius=16 * u, fill=fur_col, outline=fur_shade, width=max(2, int(2.5 * u)))
        d.ellipse([ox - 12 * u, hy - 134 * u, ox + 12 * u, hy - 108 * u], fill=trim_col)
    elif headgear == "gelug_hat":
        # Gelugpa pointed yellow ceremonial hat (夏赛) with side ear-flaps & crimson brow lining
        hat_col = _rgba(spec.get("headgear_color", "#E6B422"))
        hat_shade = _rgba(spec.get("headgear_shade", "#B88414"))
        hat_hi = (245, 211, 102, 255)
        crimson_lining = (126, 31, 27, 255)

        # Side ear-flaps hanging cleanly outside face contour
        for side in (-1, 1):
            flap_pts = [
                (ox + side * 66 * u, hy - 44 * u),
                (ox + side * 84 * u, hy - 34 * u),
                (ox + side * 80 * u, hy + 26 * u),
                (ox + side * 68 * u, hy + 18 * u),
            ]
            d.polygon(flap_pts, fill=hat_shade if side == 1 else hat_col, outline=hat_shade, width=max(1, int(2 * u)))

        # Pointed peach-curved crown
        left_pts = []
        right_pts = []
        steps = 12
        for si in range(steps + 1):
            t = si / float(steps)
            # Quadratic curve from (-80, -34) via control (-56, -110) to apex (0, -144)
            lx = (1 - t) ** 2 * (-80) + 2 * (1 - t) * t * (-56) + t * t * 0
            ly = (1 - t) ** 2 * (-34) + 2 * (1 - t) * t * (-108) + t * t * (-144)
            left_pts.append((ox + lx * u, hy + ly * u))
            rx = (1 - t) ** 2 * 0 + 2 * (1 - t) * t * 56 + t * t * 80
            ry = (1 - t) ** 2 * (-144) + 2 * (1 - t) * t * (-108) + t * t * (-34)
            right_pts.append((ox + rx * u, hy + ry * u))
        crown_pts = left_pts + right_pts[1:]
        d.polygon(crown_pts, fill=hat_col, outline=hat_shade, width=max(2, int(3 * u)))

        # Subtle right-side shading & central fold ridge highlight
        shade_pts = [(ox, hy - 144 * u)] + right_pts[1:] + [(ox, hy - 38 * u)]
        d.polygon(shade_pts, fill=(hat_shade[0], hat_shade[1], hat_shade[2], 95))
        d.line([(ox, hy - 140 * u), (ox, hy - 42 * u)], fill=hat_hi, width=max(2, int(4.5 * u)))

        # Maroon inner lining strip along the front brow rim
        d.rounded_rectangle(
            [ox - 78 * u, hy - 42 * u, ox + 78 * u, hy - 32 * u],
            radius=4 * u,
            fill=crimson_lining,
            outline=hat_shade,
            width=max(1, int(2 * u)),
        )
    else:
        # Styled hair bun with ornament pin
        d.ellipse([ox - 72 * u, hy - 82 * u, ox + 72 * u, hy - 18 * u], fill=hair_col)
        d.rounded_rectangle([ox - 28 * u, hy - 116 * u, ox + 28 * u, hy - 68 * u], radius=14 * u, fill=hair_col)
        d.line([(ox - 52 * u, hy - 84 * u), (ox + 52 * u, hy - 84 * u)], fill=trim_col, width=max(2, int(4 * u)))

    final = patch.resize((pw, ph), Image.LANCZOS)
    canvas.alpha_composite(final, (int(round(cx - pw * 0.5)), int(round(base_y - ph * 0.94))))


def draw_character(
    canvas: Image.Image,
    cx: float,
    base_y: float,
    scale: float,
    spec: Dict[str, Any],
    t_sec: float,
    speech_amp: float = 0.0,
) -> None:
    """Dispatch ethnic minority roles to _draw_ethnic_character and standard roles upstream."""
    if spec.get("role", "general") in ETHNIC_ROLES:
        _draw_ethnic_character(canvas, cx, base_y, scale, spec, t_sec, speech_amp)
    else:
        _base_draw_character(canvas, cx, base_y, scale, spec, t_sec, speech_amp)

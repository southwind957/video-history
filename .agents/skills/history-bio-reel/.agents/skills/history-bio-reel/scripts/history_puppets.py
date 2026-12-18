"""
2x-Supersampled Modular 2D Vector Historical Puppet Renderer (@每天懂三下 style).

Draws charming, crisp geometric 2D ancient Chinese characters with:
  - Smooth anti-aliased 2x supersampling
  - Archetypes: general (armored warrior), youth (young attendant/scholar),
                emperor (imperial beaded crown & dragon robe), scholar (robe & beard),
                general_back (rear heroic cape view facing mountain pass)
  - Live animation: periodic blinking, subtle breathing bob, speech-driven mouth movement,
                    and wind-fluttering crimson/gold cape.
"""

from __future__ import annotations

import math
from typing import Any, Dict, Tuple

from PIL import Image, ImageDraw


RGBA = Tuple[int, int, int, int]


def _rgba(hex_or_tuple: Any, alpha: int = 255) -> RGBA:
    if isinstance(hex_or_tuple, (tuple, list)):
        if len(hex_or_tuple) == 4:
            return tuple(int(v) for v in hex_or_tuple)  # type: ignore
        return (int(hex_or_tuple[0]), int(hex_or_tuple[1]), int(hex_or_tuple[2]), alpha)
    h = str(hex_or_tuple).lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def draw_character(
    canvas: Image.Image,
    cx: float,
    base_y: float,
    scale: float,
    spec: Dict[str, Any],
    t_sec: float,
    speech_amp: float = 0.0,
) -> None:
    """Render a 2x-supersampled historical character sprite onto canvas (RGBA)."""
    # Render onto local 2x patch and Lanczos-downsample for razor-sharp vector curves
    pw = int(round(560 * scale))
    ph = int(round(680 * scale))
    if pw < 32 or ph < 32:
        return
    S = 2
    patch = Image.new("RGBA", (pw * S, ph * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(patch)

    ox = pw * S * 0.5
    oy = ph * S * 0.94  # bottom anchor
    u = scale * S  # 1 logical pixel in 2x space

    role = spec.get("role", "general")
    armor_col = _rgba(spec.get("armor_color", "#2E6A4E"))
    armor_dark = _rgba(spec.get("armor_dark", "#1E4A36"))
    cape_col = _rgba(spec.get("cape_color", "#B82924"))
    cape_dark = _rgba(spec.get("cape_dark", "#7E1A17"))
    robe_col = _rgba(spec.get("robe_color", "#E6DFD0"))
    trim_col = _rgba(spec.get("trim_color", "#C9963B"))
    skin_col = _rgba(spec.get("skin_color", "#DFBA96"))
    skin_shade = _rgba(spec.get("skin_shade", "#C79C75"))
    hair_col = _rgba(spec.get("hair_color", "#201B18"))
    helmet_col = _rgba(spec.get("helmet_color", "#A8B0BA"))
    helmet_dark = _rgba(spec.get("helmet_dark", "#737C87"))
    expression = spec.get("expression", "determined")  # determined, calm, stern, solemn
    has_beard = bool(spec.get("beard", False))
    beard_style = spec.get("beard_style", "short")  # short, long, goatee

    # Subtle living motion
    breath = math.sin(t_sec * 2.1 + cx * 0.01) * 3.5 * u
    head_tilt_y = math.sin(t_sec * 1.6 + 0.5) * 2.2 * u
    # Periodic blink every ~3.8s
    blink_cycle = (t_sec + (cx * 0.003)) % 3.9
    is_blink = 3.72 < blink_cycle < 3.86

    # --- Back View General (Hero gazing at pass/banners) ---
    if role == "general_back":
        # Fluttering cape behind shoulders
        sway1 = math.sin(t_sec * 3.2) * 14.0 * u
        sway2 = math.cos(t_sec * 2.6 + 0.8) * 18.0 * u
        cape_pts = [
            (ox - 108 * u, oy - 315 * u + breath),
            (ox + 108 * u, oy - 315 * u + breath),
            (ox + 165 * u + sway1, oy - 8 * u),
            (ox + 50 * u + sway2 * 0.5, oy + 4 * u),
            (ox - 50 * u + sway1 * 0.4, oy + 2 * u),
            (ox - 158 * u + sway2, oy - 10 * u),
        ]
        d.polygon(cape_pts, fill=cape_col)
        # Cape inner shadow folds
        d.polygon(
            [
                (ox - 55 * u, oy - 300 * u + breath),
                (ox - 20 * u, oy - 300 * u + breath),
                (ox - 52 * u + sway2 * 0.6, oy - 4 * u),
                (ox - 95 * u + sway2 * 0.8, oy - 6 * u),
            ],
            fill=cape_dark,
        )
        d.polygon(
            [
                (ox + 26 * u, oy - 300 * u + breath),
                (ox + 62 * u, oy - 300 * u + breath),
                (ox + 102 * u + sway1 * 0.7, oy - 6 * u),
                (ox + 58 * u + sway1 * 0.5, oy - 4 * u),
            ],
            fill=cape_dark,
        )

        # Ornate scaled pauldrons
        for side in (-1, 1):
            px = ox + side * 112 * u
            py = oy - 296 * u + breath
            pr = 52 * u
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=armor_col, outline=trim_col, width=max(2, int(3.5 * u)))
            # Decorative concentric armor scale arcs
            for ring in (0.72, 0.44):
                rr = pr * ring
                d.ellipse([px - rr, py - rr, px + rr, py + rr], outline=armor_dark, width=max(1, int(2.2 * u)))

        # Back of neck & dark tied hair
        hy = oy - 398 * u + breath + head_tilt_y
        d.rounded_rectangle([ox - 30 * u, hy + 40 * u, ox + 30 * u, hy + 92 * u], radius=10 * u, fill=skin_shade)
        # Hair drape under helmet
        d.rounded_rectangle([ox - 74 * u, hy - 22 * u, ox + 74 * u, hy + 72 * u], radius=34 * u, fill=hair_col)
        # Vertical hair sheen lines
        for hx_off in range(-54, 55, 14):
            d.line(
                [(ox + hx_off * u, hy - 10 * u), (ox + hx_off * u, hy + 62 * u)],
                fill=(48, 42, 38, 220),
                width=max(1, int(2 * u)),
            )

        # Helmet dome + crimson plume finial
        d.pieslice([ox - 84 * u, hy - 110 * u, ox + 84 * u, hy + 38 * u], 180, 360, fill=helmet_col, outline=helmet_dark, width=max(2, int(3 * u)))
        d.rounded_rectangle([ox - 98 * u, hy - 44 * u, ox + 98 * u, hy - 22 * u], radius=10 * u, fill=helmet_dark)
        # Red plume crest fluttering
        plume_sway = math.sin(t_sec * 4.5) * 16 * u
        d.polygon(
            [
                (ox - 10 * u, hy - 110 * u),
                (ox + 10 * u, hy - 110 * u),
                (ox + 34 * u + plume_sway, hy - 152 * u),
                (ox - 6 * u + plume_sway * 0.7, hy - 144 * u),
            ],
            fill=cape_col,
        )
        d.ellipse([ox - 13 * u, hy - 122 * u, ox + 13 * u, hy - 98 * u], fill=trim_col)

        final = patch.resize((pw, ph), Image.LANCZOS)
        canvas.alpha_composite(final, (int(round(cx - pw * 0.5)), int(round(base_y - ph * 0.94))))
        return

    # --- Front / 3/4 Character Body ---
    # 1. Rear cape (for general & emperor)
    if role in ("general", "emperor"):
        sway = math.sin(t_sec * 2.5 + cx * 0.01) * 8.0 * u
        d.polygon(
            [
                (ox - 114 * u, oy - 318 * u + breath),
                (ox + 114 * u, oy - 318 * u + breath),
                (ox + 150 * u + sway, oy),
                (ox - 150 * u + sway, oy),
            ],
            fill=cape_col,
        )
        d.polygon(
            [
                (ox - 114 * u, oy - 318 * u + breath),
                (ox - 86 * u, oy - 318 * u + breath),
                (ox - 116 * u + sway, oy),
                (ox - 150 * u + sway, oy),
            ],
            fill=cape_dark,
        )

    # 2. Torso & Sleeves
    ty = oy - 320 * u + breath
    if role == "general":
        # Armored torso with lamellar grid & chest mirror disc (护心镜)
        d.rounded_rectangle(
            [ox - 104 * u, ty, ox + 104 * u, oy + 10 * u],
            radius=36 * u,
            fill=armor_col,
            outline=armor_dark,
            width=max(2, int(3.5 * u)),
        )
        # Lamellar armor plate lines
        for row_y in range(36, 305, 28):
            yy = ty + row_y * u
            if yy < oy:
                d.line([(ox - 94 * u, yy), (ox + 94 * u, yy)], fill=armor_dark, width=max(1, int(2 * u)))
        for col_x in range(-66, 67, 26):
            d.line([(ox + col_x * u, ty + 32 * u), (ox + col_x * u, oy)], fill=armor_dark, width=max(1, int(1.8 * u)))

        # Crimson V-straps & bronze waist belt
        d.line([(ox - 68 * u, ty + 6 * u), (ox, ty + 128 * u)], fill=cape_col, width=max(3, int(12 * u)))
        d.line([(ox + 68 * u, ty + 6 * u), (ox, ty + 128 * u)], fill=cape_col, width=max(3, int(12 * u)))
        # Chest mirror (护心镜)
        mr = 30 * u
        d.ellipse([ox - mr, ty + 96 * u - mr, ox + mr, ty + 96 * u + mr], fill=helmet_col, outline=trim_col, width=max(2, int(4.5 * u)))
        d.ellipse([ox - mr * 0.52, ty + 96 * u - mr * 0.52, ox + mr * 0.52, ty + 96 * u + mr * 0.52], fill=(215, 222, 232, 255))

        # Waist belt + jade buckle
        by = ty + 216 * u
        d.rounded_rectangle([ox - 106 * u, by, ox + 106 * u, by + 32 * u], radius=8 * u, fill=cape_dark, outline=trim_col, width=max(2, int(3 * u)))
        d.rounded_rectangle([ox - 24 * u, by - 4 * u, ox + 24 * u, by + 36 * u], radius=8 * u, fill=trim_col, outline=(255, 236, 178, 255), width=max(1, int(2 * u)))

        # Ornate circular pauldrons (兽面护肩)
        for side in (-1, 1):
            px = ox + side * 116 * u
            py = ty + 30 * u
            pr = 48 * u
            d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=armor_col, outline=trim_col, width=max(2, int(3.5 * u)))
            d.ellipse([px - pr * 0.62, py - pr * 0.62, px + pr * 0.62, py + pr * 0.62], fill=trim_col, outline=armor_dark, width=max(1, int(2 * u)))
            d.ellipse([px - pr * 0.25, py - pr * 0.25, px + pr * 0.25, py + pr * 0.25], fill=cape_col)

        # Arms folded solemnly at waist
        for side in (-1, 1):
            ax0 = ox + side * 102 * u
            ax1 = ox + side * 26 * u
            d.line([(ax0, ty + 62 * u), (ox + side * 114 * u, ty + 185 * u), (ax1, ty + 230 * u)], fill=armor_dark, width=max(6, int(38 * u)), joint="curve")
            d.line([(ax0, ty + 62 * u), (ox + side * 114 * u, ty + 185 * u), (ax1, ty + 230 * u)], fill=armor_col, width=max(4, int(30 * u)), joint="curve")

    else:
        # Scholar / Emperor / Youth Hanfu Cross-Collar Robe (交领汉服)
        base_r = _rgba("#1E1918") if role == "emperor" else robe_col
        edge_r = trim_col if role == "emperor" else _rgba(spec.get("collar_color", "#364A66"))
        d.rounded_rectangle(
            [ox - 112 * u, ty, ox + 112 * u, oy + 12 * u],
            radius=44 * u,
            fill=base_r,
            outline=(38, 32, 28, 120),
            width=max(2, int(3 * u)),
        )
        # Wide sleeves
        for side in (-1, 1):
            d.polygon(
                [
                    (ox + side * 96 * u, ty + 22 * u),
                    (ox + side * 138 * u, ty + 175 * u),
                    (ox + side * 108 * u, oy + 8 * u),
                    (ox + side * 42 * u, oy + 8 * u),
                ],
                fill=base_r,
            )
        # Hanfu Y-shaped cross-collar lapels
        d.line([(ox - 46 * u, ty + 2 * u), (ox + 34 * u, ty + 165 * u)], fill=edge_r, width=max(4, int(22 * u)))
        d.line([(ox + 46 * u, ty + 2 * u), (ox - 14 * u, ty + 116 * u)], fill=edge_r, width=max(4, int(22 * u)))
        if role == "emperor":
            # Gold imperial chest medallion & sash
            d.ellipse([ox - 34 * u, ty + 152 * u, ox + 34 * u, ty + 220 * u], fill=trim_col, outline=(255, 232, 165, 255), width=max(2, int(3 * u)))
            d.rectangle([ox - 108 * u, ty + 236 * u, ox + 108 * u, ty + 266 * u], fill=cape_col, outline=trim_col, width=max(2, int(3 * u)))

    # 3. Neck & Collar
    hy = oy - 422 * u + breath + head_tilt_y
    d.rounded_rectangle([ox - 24 * u, hy + 58 * u, ox + 24 * u, ty + 26 * u], radius=10 * u, fill=skin_shade)

    # 4. Ears & Hair Silhouette Behind Head
    if role == "general":
        # Helmet ear flaps (护耳)
        for side in (-1, 1):
            d.rounded_rectangle(
                [ox + side * 66 * u - 18 * u, hy - 18 * u, ox + side * 66 * u + 18 * u, hy + 68 * u],
                radius=14 * u,
                fill=(92, 62, 42, 255),
            )
    else:
        for side in (-1, 1):
            d.ellipse([ox + side * 76 * u - 14 * u, hy - 4 * u, ox + side * 76 * u + 14 * u, hy + 34 * u], fill=skin_shade)
        # Hair sideburns/back
        d.ellipse([ox - 78 * u, hy - 86 * u, ox + 78 * u, hy + 28 * u], fill=hair_col)

    # 5. Face Shape (Tapered warm geometric oval, classic @每天懂三下 proportions)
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
    # Soft cheek shading on right side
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

    # 6. Eyes & Expressive Eyebrows
    eye_y = hy + 4 * u
    for side in (-1, 1):
        ex = ox + side * 31 * u
        if is_blink:
            d.line([(ex - 16 * u, eye_y), (ex + 16 * u, eye_y)], fill=hair_col, width=max(2, int(3.5 * u)))
        else:
            d.ellipse([ex - 17 * u, eye_y - 11 * u, ex + 17 * u, eye_y + 11 * u], fill=(248, 245, 240, 255), outline=hair_col, width=max(1, int(2.2 * u)))
            d.ellipse([ex - 7.5 * u, eye_y - 7.5 * u, ex + 7.5 * u, eye_y + 7.5 * u], fill=hair_col)
            d.ellipse([ex - 3.5 * u, eye_y - 5.5 * u, ex + 0.5 * u, eye_y - 1.5 * u], fill=(255, 255, 255, 220))

        # Eyebrows based on expression
        by_in = eye_y - 20 * u
        by_out = eye_y - 24 * u
        if expression in ("determined", "stern"):
            by_in = eye_y - 15 * u
            by_out = eye_y - 27 * u
        elif expression == "solemn":
            by_in = eye_y - 24 * u
            by_out = eye_y - 17 * u
        d.line(
            [(ex - side * 16 * u, by_in), (ex + side * 20 * u, by_out)],
            fill=hair_col,
            width=max(2, int(6.5 * u)),
        )

    # 7. Nose
    d.line([(ox, hy + 6 * u), (ox - 5 * u, hy + 34 * u), (ox + 6 * u, hy + 36 * u)], fill=skin_shade, width=max(2, int(3 * u)))

    # 8. Beard & Speaking Mouth (Audio-Driven Lip Sync!)
    my = hy + 56 * u
    if has_beard:
        if beard_style == "long":
            d.polygon(
                [
                    (ox - 28 * u, my - 6 * u),
                    (ox + 28 * u, my - 6 * u),
                    (ox + 34 * u, my + 128 * u),
                    (ox, my + 156 * u),
                    (ox - 34 * u, my + 128 * u),
                ],
                fill=hair_col,
            )
        else:
            # Mustache + goatee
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

    # 9. Headgear (Helmet / Imperial Mian Crown / Topknot)
    if role == "general":
        # Han iron/silver war helmet (兜鍪) + red crest plume
        d.pieslice([ox - 82 * u, hy - 122 * u, ox + 82 * u, hy + 18 * u], 180, 360, fill=helmet_col, outline=helmet_dark, width=max(2, int(3 * u)))
        d.rounded_rectangle([ox - 96 * u, hy - 54 * u, ox + 96 * u, hy - 34 * u], radius=10 * u, fill=helmet_dark)
        # Gold brow plate & finial
        d.polygon([(ox, hy - 124 * u), (ox + 12 * u, hy - 52 * u), (ox - 12 * u, hy - 52 * u)], fill=trim_col)
        plume_sway = math.sin(t_sec * 4.2 + 0.4) * 10 * u
        d.polygon(
            [
                (ox - 8 * u, hy - 122 * u),
                (ox + 8 * u, hy - 122 * u),
                (ox + 22 * u + plume_sway, hy - 158 * u),
                (ox - 12 * u + plume_sway * 0.7, hy - 152 * u),
            ],
            fill=cape_col,
        )
        d.ellipse([ox - 12 * u, hy - 130 * u, ox + 12 * u, hy - 108 * u], fill=trim_col)
    elif role == "emperor":
        # Imperial Mian Guan (平天冠 / 冕冠 with hanging jade beads)
        d.rounded_rectangle([ox - 54 * u, hy - 104 * u, ox + 54 * u, hy - 42 * u], radius=12 * u, fill=(28, 24, 22, 255))
        d.rounded_rectangle([ox - 118 * u, hy - 118 * u, ox + 118 * u, hy - 96 * u], radius=6 * u, fill=(36, 30, 26, 255), outline=trim_col, width=max(2, int(3.5 * u)))
        # Hanging pearl strings (冕旒)
        for bx in range(-88, 89, 22):
            bsway = math.sin(t_sec * 2.2 + bx * 0.05) * 3 * u
            d.line([(ox + bx * u, hy - 96 * u), (ox + bx * u + bsway, hy - 32 * u)], fill=trim_col, width=max(1, int(2 * u)))
            for by_off in (-76, -56, -36):
                d.ellipse([ox + bx * u + bsway * 0.6 - 4 * u, hy + by_off * u - 4 * u, ox + bx * u + bsway * 0.6 + 4 * u, hy + by_off * u + 4 * u], fill=(242, 232, 198, 255))
    elif role == "scholar":
        # Han/Song official cap / cloth wrap (纶巾 / 乌纱)
        d.rounded_rectangle([ox - 58 * u, hy - 112 * u, ox + 58 * u, hy - 42 * u], radius=18 * u, fill=(36, 34, 34, 255))
        d.line([(ox - 48 * u, hy - 74 * u), (ox + 48 * u, hy - 74 * u)], fill=trim_col, width=max(2, int(4 * u)))
    else:
        # Youth tied hair bun + crimson ribbon + jade pin
        d.ellipse([ox - 72 * u, hy - 82 * u, ox + 72 * u, hy - 18 * u], fill=hair_col)
        d.rounded_rectangle([ox - 28 * u, hy - 116 * u, ox + 28 * u, hy - 68 * u], radius=14 * u, fill=hair_col)
        d.rectangle([ox - 30 * u, hy - 90 * u, ox + 30 * u, hy - 76 * u], fill=cape_col)
        d.line([(ox - 54 * u, hy - 84 * u), (ox + 54 * u, hy - 84 * u)], fill=trim_col, width=max(2, int(4 * u)))

    final = patch.resize((pw, ph), Image.LANCZOS)
    canvas.alpha_composite(final, (int(round(cx - pw * 0.5)), int(round(base_y - ph * 0.94))))

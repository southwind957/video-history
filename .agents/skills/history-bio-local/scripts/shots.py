"""
Virtual camera shots + opening hook renderer for the multi-segment pipeline.

1. Intra-act shot switching
   Every visual act is still rendered once on a 1920x1080 canvas (continuous
   animation time is untouched).  A virtual camera then crops/zooms that canvas
   per spoken beat: beat 0 = wide establishing shot, later beats cut to
   close-ups / detail shots (face, scroll, flag, candle, map waypoint ...).
   Each cut lands with a short "punch-in" overshoot and the camera keeps a slow
   drift inside the beat, so the frame never freezes for 10-18 s again.

   Overrides (optional, in story JSON):
     act-level  "shots": [ "wide", "face", {"x":..,"y":..,"zoom":..}, ... ]
     line-level {"text": "...", "shot": "face"}   or   {"shot": {"x":..,"y":..,"zoom":..}}
     story-level "shot_switch": false   -> disable camera entirely

2. Opening hook ("hook" at story top level)
   A dedicated cold-open act rendered BEFORE scene 0: flash-forward montage of
   later climax acts (graded dark/red), huge kicker title visible on frame 0
   (no fade from black), punchy narration lines.  It is prepended as an extra
   act, so all original acts/lines/timings continue unchanged after it.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from history_scenes import H, W, ease_in_out, ease_out_cubic, get_font

Shot = Tuple[float, float, float]  # (center_x, center_y, zoom)

WIDE: Shot = (960.0, 540.0, 1.0)

# Named framings per scene template (coordinates on the 1920x1080 act canvas).
SHOT_PRESETS: Dict[str, Dict[str, Shot]] = {
    "flag_pass": {
        "wide": WIDE,
        "hero": (960, 745, 1.45),
        "gate": (960, 360, 1.42),
    },
    "candle_portrait": {
        "wide": WIDE,
        "face": (960, 500, 1.62),
        "candle": (1330, 760, 1.75),
        "title": (960, 330, 1.45),
    },
    "scroll_edict": {
        "wide": WIDE,
        "face": (660, 520, 1.6),
        "scroll": (1420, 480, 2.0),
    },
    "dialogue_edict": {
        "wide": WIDE,
        "left": (560, 640, 1.6),
        "right": (1360, 640, 1.6),
        "scroll": (960, 600, 1.75),
    },
    "battle_map": {"wide": WIDE},
    "bamboo_slips": {"wide": WIDE},
    "candle_extinguish": {
        "wide": WIDE,
        "candle": (960, 640, 1.55),
        "flame": (960, 560, 2.1),
        "epitaph": (960, 720, 1.7),
    },
    "hero_finale": {
        "wide": WIDE,
        "face": (960, 560, 1.55),
        "motto": (1400, 500, 1.8),
    },
}

# Default cut order per template (beat 0 is always the first entry).
SHOT_ORDER: Dict[str, List[str]] = {
    "flag_pass": ["wide", "hero", "gate"],
    "candle_portrait": ["wide", "face", "candle", "title"],
    "scroll_edict": ["wide", "face", "scroll", "face"],
    "dialogue_edict": ["wide", "left", "right", "scroll"],
    "candle_extinguish": ["wide", "candle", "flame", "epitaph"],
    "hero_finale": ["wide", "face", "motto"],
}

PUNCH_S = 0.30      # duration of punch-in overshoot after a cut
PUNCH_AMT = 0.07    # overshoot zoom fraction
DRIFT_ZOOM = 0.04   # slow push-in inside each beat
DRIFT_PAN = 22.0    # px horizontal drift inside each beat


def _dynamic_shots(act: Dict[str, Any]) -> Dict[str, Shot]:
    """Framings that depend on act content (map waypoints, bamboo slips)."""
    t = act.get("type", "")
    out: Dict[str, Shot] = {}
    if t == "battle_map":
        wps = act.get("waypoints") or []
        # keep the crop below the map header (y≈215-280)
        min_cy = lambda z: 290 + H / (2.0 * z)  # noqa: E731
        for i in range(1, len(wps)):
            a, b = wps[i - 1], wps[i]
            out[f"leg{i}"] = ((a["x"] + b["x"]) * 0.5, max((a["y"] + b["y"]) * 0.5 + 20, min_cy(1.5)), 1.5)
        if wps:
            out["target"] = (float(wps[-1]["x"]), max(float(wps[-1]["y"]) + 30, min_cy(1.75)), 1.75)
    elif t == "bamboo_slips":
        slips = act.get("slips") or []
        n = max(1, len(slips))
        slip_w, gap = 96, 26
        total_w = n * slip_w + (n - 1) * gap
        x_right_end = 1040 + total_w * 0.5
        cx = [x_right_end - (i + 1) * slip_w - i * gap + slip_w * 0.5 for i in range(n)]
        half = max(1, n // 2)
        out["slips"] = (1040, 540, 1.35)
        out["slips_r"] = (sum(cx[:half]) / half, 600, 1.5)
        out["slips_l"] = (sum(cx[half:]) / max(1, n - half), 600, 1.5) if n > half else out["slips_r"]
        out["historian"] = (520, 500, 1.7)
    return out


def _named_shots(act: Dict[str, Any]) -> Dict[str, Shot]:
    named = dict(SHOT_PRESETS.get(act.get("type", ""), {"wide": WIDE}))
    named.update(_dynamic_shots(act))
    named.setdefault("wide", WIDE)
    return named


def _default_order(act: Dict[str, Any]) -> List[str]:
    t = act.get("type", "")
    if t == "battle_map":
        legs = [k for k in _dynamic_shots(act) if k.startswith("leg")]
        return ["wide"] + legs + (["target"] if legs else [])
    if t == "bamboo_slips":
        return ["slips", "slips_r", "slips_l", "historian"]
    return SHOT_ORDER.get(t, ["wide"])


def _resolve(spec: Any, named: Dict[str, Shot]) -> Shot:
    if isinstance(spec, dict):
        return (float(spec.get("x", 960)), float(spec.get("y", 540)), float(spec.get("zoom", 1.0)))
    if isinstance(spec, (list, tuple)) and len(spec) == 3:
        return (float(spec[0]), float(spec[1]), float(spec[2]))
    return named.get(str(spec), WIDE)


def assign_beat_shots(acts: List[Dict[str, Any]], beats: List[Dict[str, Any]], enabled: bool = True) -> None:
    """Write beat['_shot'] = (cx, cy, zoom) and beat['_shot_k'] (index inside its act)."""
    k_in_group: Dict[int, int] = {}
    for b in beats:
        gid = b["group_id"]
        k = k_in_group.get(gid, 0)
        k_in_group[gid] = k + 1
        b["_shot_k"] = k
        act = acts[b["act_index"]]
        if not enabled or act.get("type") == "hook":
            b["_shot"] = WIDE
            continue
        named = _named_shots(act)
        if b.get("shot") is not None:
            b["_shot"] = _resolve(b["shot"], named)
            continue
        order = act.get("shots") or _default_order(act)
        b["_shot"] = _resolve(order[k % len(order)], named)


def camera_at(beat_tms: List[Dict[str, Any]], beats: List[Dict[str, Any]], group_id: Any, t_abs: float) -> Shot:
    """Camera (cx, cy, zoom) for a group at absolute time t (clamped to the group's beats)."""
    idx = [i for i, bm in enumerate(beat_tms) if bm["group_id"] == group_id]
    if not idx:
        return WIDE
    cur = idx[0]
    for i in idx:
        if t_abs >= float(beat_tms[i]["start_s"]):
            cur = i
    bm = beat_tms[cur]
    cx, cy, z = beats[cur].get("_shot", WIDE)
    local = max(0.0, min(float(bm["duration_s"]), t_abs - float(bm["start_s"])))
    prog = local / max(0.05, float(bm["duration_s"]))
    k = int(beats[cur].get("_shot_k", 0))

    # slow drift so no beat is ever a frozen frame
    z *= 1.0 + DRIFT_ZOOM * ease_in_out(prog)
    cx += (DRIFT_PAN if k % 2 == 0 else -DRIFT_PAN) * (prog - 0.5)

    # punch-in overshoot right after an intra-act cut
    if k > 0 and local < PUNCH_S and beats[cur].get("_shot") != beats[cur - 1].get("_shot"):
        z *= 1.0 + PUNCH_AMT * (1.0 - ease_out_cubic(local / PUNCH_S))
    return (cx, cy, z)


def apply_camera(img: Image.Image, shot: Shot) -> Image.Image:
    cx, cy, z = shot
    z = max(1.0, float(z))
    if z <= 1.0005 and abs(cx - 960) < 0.5 and abs(cy - 540) < 0.5:
        return img
    cw, ch = W / z, H / z
    x0 = min(max(cx - cw * 0.5, 0.0), W - cw)
    y0 = min(max(cy - ch * 0.5, 0.0), H - ch)
    inv = 1.0 / z
    return img.transform((W, H), Image.AFFINE, (inv, 0.0, x0, 0.0, inv, y0), resample=Image.BILINEAR)


# ---------------------------------------------------------------------------
# Opening hook
# ---------------------------------------------------------------------------

def _grade_flashback(img: Image.Image, strength: float = 1.0) -> Image.Image:
    """Blur + desaturate + darken + crimson tint: reads instantly as 'flash-forward'
    and keeps the giant kicker text readable on any scene (even the bright map)."""
    img = img.convert("RGB").filter(ImageFilter.GaussianBlur(2.2))
    a = np.asarray(img, dtype=np.float32)
    gray = a @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    mix = a * (1.0 - 0.6 * strength) + gray[..., None] * (0.6 * strength)
    # compress highlights so bright parchment can't wash out the title
    mix = 255.0 * np.power(mix / 255.0, 1.35)
    mix *= 1.0 - 0.42 * strength
    mix[..., 0] += 26.0 * strength
    mix[..., 2] -= 10.0 * strength
    yy = np.linspace(-1.0, 1.0, H, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    vig = 1.0 - 0.45 * np.clip(xx * xx * 0.6 + yy * yy, 0.0, 1.0)
    mix *= vig[..., None]
    return Image.fromarray(np.clip(mix, 0, 255).astype(np.uint8)).convert("RGBA")


def _draw_text_center(canvas: Image.Image, text: str, cy: float, size: int, fill, stroke_fill, stroke: int, kind: str = "kai") -> None:
    d = ImageDraw.Draw(canvas)
    ft = get_font(kind, size, 700)
    tw = d.textlength(text, font=ft)
    while tw > W - 160 and size > 40:
        size -= 6
        ft = get_font(kind, size, 700)
        tw = d.textlength(text, font=ft)
    bb = d.textbbox((0, 0), text, font=ft)
    d.text(((W - tw) * 0.5, cy - (bb[1] + bb[3]) * 0.5), text, font=ft, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def render_hook(
    hook_act: Dict[str, Any],
    beat: Dict[str, Any],
    beat_local_t: float,
    beat_dur: float,
    group_local_t: float,
    t_abs: float,
    acts: List[Dict[str, Any]],
    group_dur_of_act: Callable[[int], float],
    render_act: Callable[[Dict[str, Any], float, float, float, float], Image.Image],
) -> Image.Image:
    """Flash-forward montage frame + giant kicker. Fully opaque from frame 0."""
    montage: List[int] = [m for m in (hook_act.get("montage") or []) if 0 <= m < len(acts) and m != 0]
    k = int(beat.get("_shot_k", 0))

    if montage:
        m_idx = montage[k % len(montage)]
        m_act = acts[m_idx]
        g_dur = max(1.0, group_dur_of_act(m_idx))
        m_local = float(m_act.get("montage_t", g_dur * 0.78))
        base = render_act(m_act, m_local, g_dur, t_abs, 0.25)

        named = _named_shots(m_act)
        order = [s for s in _default_order(m_act) if s != "wide"] or ["wide"]
        first_half = beat_local_t < beat_dur * 0.5
        shot_name = order[0] if first_half else order[min(1, len(order) - 1)]
        cx, cy, z = named.get(shot_name, WIDE)
        half_local = beat_local_t if first_half else beat_local_t - beat_dur * 0.5
        z = max(1.12, z) * (1.0 + 0.05 * min(1.0, half_local / max(0.3, beat_dur * 0.5)))
        if half_local < 0.22:
            z *= 1.0 + 0.09 * (1.0 - ease_out_cubic(half_local / 0.22))
        img = _grade_flashback(apply_camera(base, (cx, cy, z)))
        is_first_frame_cut = k == 0 and first_half
        if half_local < 0.07 and not is_first_frame_cut:  # 2-frame white flash on every later cut
            flash = Image.new("RGBA", (W, H), (255, 246, 228, 255))
            img = Image.blend(img, flash, 0.45 * (1.0 - half_local / 0.07))
    else:
        img = Image.new("RGBA", (W, H), (22, 10, 8, 255))

    # Letterbox bars + crimson rules frame the cold open
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 70], fill=(8, 6, 5, 255))
    d.rectangle([0, H - 70, W, H], fill=(8, 6, 5, 255))

    kicker = beat["kicker"] if "kicker" in beat else hook_act.get("kicker", "")
    kicker_sub = beat["kicker_sub"] if "kicker_sub" in beat else hook_act.get("kicker_sub", "")
    kicker_sub = (kicker_sub or "").strip()
    eyebrow = hook_act.get("eyebrow", "")
    pop = 1.0 + 0.16 * (1.0 - ease_out_cubic(min(1.0, group_local_t / 0.24)))
    if eyebrow:
        _draw_text_center(img, eyebrow, 200, 44, (236, 222, 196, 255), (10, 6, 4, 255), 3, kind="serif")
    if kicker:
        _draw_text_center(img, kicker, 350, int(150 * pop), (246, 196, 82, 255), (24, 8, 4, 255), 8)
    if kicker_sub:
        sub_pop = 1.0 + 0.2 * (1.0 - ease_out_cubic(min(1.0, max(0.0, group_local_t - 0.12) / 0.24)))
        _draw_text_center(img, kicker_sub, 530, int(96 * sub_pop), (236, 72, 58, 255), (20, 6, 4, 255), 6)
        w_rule = 520
        d.line([((W - w_rule) / 2, 610), ((W + w_rule) / 2, 610)], fill=(236, 72, 58, 200), width=4)
    return img

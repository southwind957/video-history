"""
Multi-Scene 1-Line-Per-Beat Synced Narration Renderer (1920x1080 @ 30fps).

Supports replacing condensed summary subtitles with exact spoken narration lines:
  - 1 spoken line = 1 beat (subtitle == spoken line, 1-to-1 audio/subtitle sync)
  - Consecutive beats sharing the same visual act (group_id) share continuous
    scene animation time (group_local_t / group_dur), avoiding animation resets,
    crossfades, and war-drum hits between lines of the same visual act.
  - Supports three story formats:
      1. Act-with-lines: each item in story["scenes"] has a "lines" array.
      2. Flat multi-scene: consecutive items sharing the same "group_id".
      3. --split-narration: auto-splits legacy 8-scene narration into beats.
  - Supports --no-tts for pure subtitle + pentatonic BGM renders.
"""

from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
import asyncio
import json
import math
import re
import subprocess
import sys
import tempfile
import time
import wave
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image
from scipy.signal import butter, sosfiltfilt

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
import render_cover  # noqa: E402
import shots  # noqa: E402

history_scenes.draw_character = local_puppets.draw_character

from history_audio import (  # noqa: E402
    SR,
    _decode_audio_to_mono_f32,
    _synth_chinese_bgm,
    _synth_edge_tts_scene,
    _trim_silence,
)
from history_scenes import (  # noqa: E402
    H,
    SCENE_RENDERERS,
    W,
    draw_hud,
    draw_subtitle,
    ease_in_out,
    ease_out_cubic,
)

_W_STORY: Dict[str, Any] | None = None
_W_ACTS: List[Dict[str, Any]] | None = None
_W_META: Dict[str, Any] | None = None
_W_ENV: np.ndarray | None = None
_W_FPS: int = 30

_TAG_RE = re.compile(r"\{(gold|red):([^}]+)\}")


def strip_tags(text: str) -> str:
    """Strip inline {gold:...} and {red:...} markup for spoken TTS and length checks."""
    return _TAG_RE.sub(r"\2", text)


def _visible_len(text: str) -> int:
    return len(strip_tags(text).strip())


def _clean_trailing_punct(text: str) -> str:
    return text.strip().rstrip("，,。；;、")


def _split_long_clause(clause: str, max_chars: int) -> List[str]:
    """Split a single sentence on commas only outside {gold:...}/{red:...} tags."""
    if _visible_len(clause) <= max_chars:
        cleaned = _clean_trailing_punct(clause)
        return [cleaned] if cleaned else []

    parts: List[str] = []
    buf: List[str] = []
    brace_depth = 0
    for ch in clause:
        if ch == "{":
            brace_depth += 1
            buf.append(ch)
        elif ch == "}":
            brace_depth = max(0, brace_depth - 1)
            buf.append(ch)
        elif ch in ("，", ",") and brace_depth == 0:
            candidate = "".join(buf).strip()
            if candidate:
                parts.append(candidate)
                buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)

    if len(parts) <= 1:
        cleaned = _clean_trailing_punct(clause)
        return [cleaned] if cleaned else []

    # Greedily merge short comma segments up to max_chars
    merged: List[str] = []
    cur = ""
    for p in parts:
        p_clean = _clean_trailing_punct(p)
        if not p_clean:
            continue
        if not cur:
            cur = p_clean
        elif _visible_len(cur) + 1 + _visible_len(p_clean) <= max_chars:
            cur = f"{cur}，{p_clean}"
        else:
            merged.append(cur)
            cur = p_clean
    if cur:
        merged.append(cur)
    return merged


def split_narration_lines(text: str, max_chars: int = 22) -> List[str]:
    """Split narration text on sentence endings and long comma clauses, preserving tags."""
    sentences: List[str] = []
    buf: List[str] = []
    brace_depth = 0
    for ch in text.strip():
        if ch == "{":
            brace_depth += 1
            buf.append(ch)
        elif ch == "}":
            brace_depth = max(0, brace_depth - 1)
            buf.append(ch)
        elif ch in ("。", "！", "？", "；") and brace_depth == 0:
            if ch in ("！", "？"):
                buf.append(ch)
            sent = "".join(buf).strip()
            if sent:
                sentences.append(sent)
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        sentences.append(tail)

    out: List[str] = []
    for sent in sentences:
        out.extend(_split_long_clause(sent, max_chars))
    return out


def expand_story_to_beats(
    story: Dict[str, Any], split_narration: bool = False
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Expand story['scenes'] into visual acts and per-line synced beats."""
    raw_scenes = story["scenes"]
    acts: List[Dict[str, Any]] = []
    beats: List[Dict[str, Any]] = []

    has_lines = any("lines" in sc for sc in raw_scenes)
    has_group_id = any("group_id" in sc for sc in raw_scenes)

    if has_lines:
        for act_idx, sc in enumerate(raw_scenes):
            act = {k: v for k, v in sc.items() if k != "lines"}
            act["act_index"] = act_idx
            acts.append(act)
            lines = sc.get("lines") or []
            if not lines:
                fallback = sc.get("text") or sc.get("narration") or sc.get("subtitle") or ""
                lines = [fallback]
            for item in lines:
                if isinstance(item, str):
                    sub_txt = item
                    spoken_txt = strip_tags(item)
                    extra: Dict[str, Any] = {}
                else:
                    sub_txt = item.get("text") or item.get("subtitle") or item.get("spoken") or ""
                    spoken_txt = strip_tags(item.get("spoken") or sub_txt)
                    extra = {k: v for k, v in item.items() if k not in ("text", "subtitle", "spoken")}
                beat: Dict[str, Any] = {
                    "act_index": act_idx,
                    "group_id": act_idx,
                    "subtitle": sub_txt,
                    "spoken": spoken_txt,
                    "age": extra.get("age", act.get("age", 1)),
                    "year": extra.get("year", act.get("year", "")),
                    "location": extra.get("location", act.get("location", "")),
                    "citation": extra.get("citation", act.get("citation", "")),
                }
                for key in ("pause_after", "min_duration", "shot", "tts_rate"):
                    if key in extra:
                        beat[key] = extra[key]
                beats.append(beat)

    elif has_group_id and not split_narration:
        gid_to_act_idx: Dict[Any, int] = {}
        prev_gid: Any = object()
        for sc in raw_scenes:
            gid = sc.get("group_id")
            if gid != prev_gid:
                act_idx = len(acts)
                act = dict(sc)
                act["act_index"] = act_idx
                acts.append(act)
                gid_to_act_idx[gid] = act_idx
                prev_gid = gid
            else:
                act_idx = gid_to_act_idx[gid]
            sub_txt = sc.get("text") or sc.get("subtitle") or sc.get("narration") or ""
            spoken_txt = strip_tags(sc.get("spoken") or sc.get("narration") or sub_txt)
            beat = {
                "act_index": act_idx,
                "group_id": act_idx,
                "subtitle": sub_txt,
                "spoken": spoken_txt,
                "age": sc.get("age", acts[act_idx].get("age", 1)),
                "year": sc.get("year", acts[act_idx].get("year", "")),
                "location": sc.get("location", acts[act_idx].get("location", "")),
                "citation": sc.get("citation", acts[act_idx].get("citation", "")),
            }
            for key in ("pause_after", "min_duration", "shot", "tts_rate"):
                if key in sc:
                    beat[key] = sc[key]
            beats.append(beat)

    else:
        for act_idx, sc in enumerate(raw_scenes):
            act = dict(sc)
            act["act_index"] = act_idx
            acts.append(act)
            if split_narration:
                src = sc.get("narration") or sc.get("text") or sc.get("subtitle") or ""
                line_list = split_narration_lines(src)
            else:
                src = sc.get("text") or sc.get("narration") or sc.get("subtitle") or ""
                line_list = [src]
            for line_txt in line_list:
                beats.append(
                    {
                        "act_index": act_idx,
                        "group_id": act_idx,
                        "subtitle": line_txt,
                        "spoken": strip_tags(line_txt),
                        "age": act.get("age", 1),
                        "year": act.get("year", ""),
                        "location": act.get("location", ""),
                        "citation": act.get("citation", ""),
                    }
                )

    return prepend_hook(story, acts, beats)


def prepend_hook(
    story: Dict[str, Any], acts: List[Dict[str, Any]], beats: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Insert the optional cold-open hook as act 0; all original acts shift by +1 untouched."""
    hook = story.get("hook")
    if not hook or not hook.get("lines") or not acts:
        return acts, beats

    for a in acts:
        a["act_index"] += 1
    for b in beats:
        b["act_index"] += 1
        b["group_id"] += 1

    first_age = acts[0].get("age", 1)
    hook_act = {k: v for k, v in hook.items() if k != "lines"}
    hook_act["type"] = "hook"
    hook_act["act_index"] = 0
    hook_act["age"] = first_age
    hook_act.setdefault("pause_after", 0.32)
    # montage indices are written against the ORIGINAL scenes list -> shift +1
    hook_act["montage"] = [int(m) + 1 for m in hook.get("montage", [])]

    hook_beats: List[Dict[str, Any]] = []
    for item in hook["lines"]:
        if isinstance(item, str):
            sub_txt, spoken_txt, extra = item, strip_tags(item), {}
        else:
            sub_txt = item.get("text") or item.get("spoken") or ""
            spoken_txt = strip_tags(item.get("spoken") or sub_txt)
            extra = item
        hb: Dict[str, Any] = {
            "act_index": 0,
            "group_id": 0,
            "subtitle": sub_txt,
            "spoken": spoken_txt,
            "age": first_age,
            "year": "",
            "location": "",
            "citation": "",
            "is_hook": True,
            "pause_after": float(extra.get("pause_after", 0.12)),
        }
        if hook.get("tts_rate"):
            hb["tts_rate"] = hook["tts_rate"]
        for key in ("tts_rate", "kicker", "kicker_sub", "min_duration"):
            if key in extra:
                hb[key] = extra[key]
        hook_beats.append(hb)
    # last hook line hands over to act 1 with the act-level pause
    if not (isinstance(hook["lines"][-1], dict) and "pause_after" in hook["lines"][-1]):
        hook_beats[-1]["pause_after"] = float(hook_act["pause_after"])

    return [hook_act] + acts, hook_beats + beats


def _cache_matches(meta: Dict[str, Any], beats: List[Dict[str, Any]], no_tts: bool, default_rate: str = "") -> bool:
    cached_beats = meta.get("beats", [])
    if len(cached_beats) != len(beats) or bool(meta.get("no_tts", False)) != bool(no_tts):
        return False
    for cb, b in zip(cached_beats, beats):
        if cb.get("spoken") != b["spoken"]:
            return False
        if cb.get("tts_rate", default_rate) != b.get("tts_rate", default_rate):
            return False
        if float(cb.get("pause_after_used", -1)) != float(b.get("pause_after", -1)):
            return False
        if not no_tts and not Path(cb.get("mp3", "")).exists():
            return False
    return True


def build_timeline(
    story: Dict[str, Any],
    acts: List[Dict[str, Any]],
    beats: List[Dict[str, Any]],
    tts_dir: str,
    no_tts: bool = False,
) -> Dict[str, Any]:
    """Synthesize (or estimate for --no-tts) per-beat timing and group boundaries."""
    out_dir = Path(tts_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tl_path = out_dir / "timeline_multiseg.json"

    voice = story.get("tts_voice", "zh-CN-YunjianNeural")
    rate = story.get("tts_rate", "-5%")
    pitch = story.get("tts_pitch", "-2Hz")

    if tl_path.exists():
        cached = json.loads(tl_path.read_text(encoding="utf-8"))
        if _cache_matches(cached, beats, no_tts, rate):
            return cached

    if not no_tts:
        async def _synth_all() -> None:
            for i, b in enumerate(beats):
                mp3_path = out_dir / f"beat_{i:03d}.mp3"
                await _synth_edge_tts_scene(b["spoken"], voice, b.get("tts_rate", rate), pitch, str(mp3_path))

        asyncio.run(_synth_all())

    beat_entries: List[Dict[str, Any]] = []
    has_hook = bool(beats) and bool(beats[0].get("is_hook"))
    # With a cold-open hook, voice + picture start on frame 0 (no black breath).
    cur_t = 0.0 if has_hook else 0.45
    n_beats = len(beats)

    for i, b in enumerate(beats):
        is_group_start = i == 0 or b["group_id"] != beats[i - 1]["group_id"]
        is_group_end = i == n_beats - 1 or b["group_id"] != beats[i + 1]["group_id"]

        if no_tts:
            mp3_path = ""
            speech_dur = max(1.2, _visible_len(b["spoken"]) / 4.2)
        else:
            mp3_path = str(out_dir / f"beat_{i:03d}.mp3")
            mono = _trim_silence(_decode_audio_to_mono_f32(mp3_path, SR), SR)
            speech_dur = mono.size / float(SR)

        lead_s = 0.18 if is_group_start else 0.06
        if i == 0 and has_hook:
            lead_s = 0.04
        default_pad = float(acts[b["act_index"]].get("pause_after", 0.72)) if is_group_end else 0.22
        pad_after = float(b.get("pause_after", default_pad))
        min_dur = float(b.get("min_duration", 0.0))
        dur = max(min_dur, lead_s + speech_dur + pad_after)

        beat_entries.append(
            {
                "index": i,
                "act_index": b["act_index"],
                "group_id": b["group_id"],
                "spoken": b["spoken"],
                "tts_rate": b.get("tts_rate", rate),
                "pause_after_used": float(b.get("pause_after", -1)),
                "mp3": mp3_path,
                "start_s": round(cur_t, 4),
                "speech_start_s": round(cur_t + lead_s, 4),
                "speech_dur_s": round(speech_dur, 4),
                "duration_s": round(dur, 4),
                "end_s": round(cur_t + dur, 4),
            }
        )
        cur_t += dur

    # Aggregate contiguous beats into visual act groups
    groups: List[Dict[str, Any]] = []
    for be in beat_entries:
        if not groups or groups[-1]["group_id"] != be["group_id"]:
            groups.append(
                {
                    "group_index": len(groups),
                    "group_id": be["group_id"],
                    "act_index": be["act_index"],
                    "start_s": be["start_s"],
                    "end_s": be["end_s"],
                    "duration_s": be["duration_s"],
                    "age": acts[be["act_index"]].get("age", 1),
                }
            )
        else:
            g = groups[-1]
            g["end_s"] = be["end_s"]
            g["duration_s"] = round(float(g["end_s"]) - float(g["start_s"]), 4)

    total_dur = round(cur_t + 1.4, 3)
    meta = {
        "no_tts": bool(no_tts),
        "total_duration_s": total_dur,
        "groups": groups,
        "beats": beat_entries,
    }
    tl_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def mix_multiseg_audio(
    meta: Dict[str, Any],
    out_wav: str,
    fps: int = 30,
    no_tts: bool = False,
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Mix per-beat Edge-TTS narration with pentatonic score; war drums only on act starts."""
    total_dur = float(meta["total_duration_s"])
    n_samples = int(round(total_dur * SR))
    n_frames = int(math.ceil(total_dur * fps))
    voice_bus = np.zeros(n_samples, dtype=np.float64)

    if not no_tts:
        for be in meta["beats"]:
            mono = _trim_silence(_decode_audio_to_mono_f32(be["mp3"], SR), SR).astype(np.float64)
            rms_v = float(np.sqrt(np.mean(mono * mono)) + 1e-9)
            mono = mono * (0.145 / rms_v)
            idx = int(round(float(be["speech_start_s"]) * SR))
            end = min(n_samples, idx + mono.size)
            if end > idx:
                voice_bus[idx:end] += mono[: end - idx]

        speech_env = np.zeros(n_frames, dtype=np.float32)
        spf = SR / float(fps)
        for f in range(n_frames):
            s0 = int(round(f * spf))
            s1 = min(n_samples, int(round((f + 1) * spf)))
            if s1 > s0:
                speech_env[f] = float(np.sqrt(np.mean(voice_bus[s0:s1] ** 2)))
        max_e = float(np.percentile(speech_env, 95)) + 1e-6
        speech_env = np.clip(speech_env / max_e, 0.0, 1.0)
    else:
        speech_env = np.zeros(n_frames, dtype=np.float32)

    act_starts = [float(g["start_s"]) for g in meta["groups"]]
    bgm = _synth_chinese_bgm(total_dur, act_starts)
    bgm_rms = float(np.sqrt(np.mean(bgm * bgm)) + 1e-9)
    bgm = bgm * (0.068 / bgm_rms)

    if not no_tts:
        win = int(0.18 * SR)
        kernel = np.ones(win, dtype=np.float64) / win
        v_smooth = np.convolve(np.abs(voice_bus), kernel, mode="same")
        duck = 1.0 - 0.56 * np.clip(v_smooth / 0.035, 0.0, 1.0)
    else:
        duck = np.ones(n_samples, dtype=np.float64)

    mix = np.zeros((n_samples, 2), dtype=np.float64)
    mix[:, 0] = voice_bus + bgm[:, 0] * duck
    mix[:, 1] = voice_bus + bgm[:, 1] * duck

    sos_hp = butter(2, 30.0 / (0.5 * SR), btype="high", output="sos")
    mix[:, 0] = sosfiltfilt(sos_hp, mix[:, 0])
    mix[:, 1] = sosfiltfilt(sos_hp, mix[:, 1])

    cur_rms = float(np.sqrt(np.mean(mix * mix)) + 1e-12)
    target_rms = 10.0 ** (-15.5 / 20.0)
    mix *= target_rms / cur_rms

    peak_lim = 10.0 ** (-1.5 / 20.0)
    if float(np.max(np.abs(mix))) > peak_lim:
        mix = peak_lim * np.tanh(mix / peak_lim)

    final_rms = 20.0 * math.log10(float(np.sqrt(np.mean(mix * mix)) + 1e-12))
    final_peak = 20.0 * math.log10(float(np.max(np.abs(mix)) + 1e-12))

    pcm = np.clip(mix * 32767.0, -32768, 32767).astype(np.int16)
    Path(out_wav).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    return speech_env, {"rms_db": round(final_rms, 2), "peak_db": round(final_peak, 2)}


def _act_group_dur(meta: Dict[str, Any], act_index: int) -> float:
    for g in meta["groups"]:
        if g["act_index"] == act_index:
            return float(g["duration_s"])
    return 6.0


def _render_act(act: Dict[str, Any], local_t: float, dur: float, t_abs: float, amp: float) -> Image.Image:
    fn = SCENE_RENDERERS.get(act.get("type", "candle_portrait"), SCENE_RENDERERS["candle_portrait"])
    return fn(act, local_t, dur, t_abs, amp)


def _render_group_image(
    acts: List[Dict[str, Any]],
    beats: List[Dict[str, Any]],
    meta: Dict[str, Any],
    group_idx: int,
    t_abs: float,
    speech_amp: float,
) -> Image.Image:
    """Render one visual act at time t (clamped to its span) through the virtual camera."""
    grp = meta["groups"][group_idx]
    act = acts[grp["act_index"]]
    g_start, g_dur = float(grp["start_s"]), float(grp["duration_s"])
    group_local_t = min(g_dur, max(0.0, t_abs - g_start))
    t_cam = min(t_abs, float(grp["end_s"]) - 1e-3)

    if act.get("type") == "hook":
        beat_tms = meta["beats"]
        bi = next(
            (i for i, bm in enumerate(beat_tms) if bm["group_id"] == grp["group_id"] and t_cam < float(bm["end_s"])),
            max(i for i, bm in enumerate(beat_tms) if bm["group_id"] == grp["group_id"]),
        )
        bm = beat_tms[bi]
        return shots.render_hook(
            act,
            beats[bi],
            max(0.0, t_cam - float(bm["start_s"])),
            float(bm["duration_s"]),
            group_local_t,
            t_abs,
            acts,
            lambda ai: _act_group_dur(meta, ai),
            _render_act,
        )

    img = _render_act(act, group_local_t, g_dur, t_abs, speech_amp)
    return shots.apply_camera(img, shots.camera_at(meta["beats"], beats, grp["group_id"], t_cam))


def render_multiseg_frame(
    story: Dict[str, Any],
    acts: List[Dict[str, Any]],
    beats: List[Dict[str, Any]],
    meta: Dict[str, Any],
    frame_idx: int,
    fps: int,
    speech_amp: float,
) -> np.ndarray:
    t_abs = frame_idx / float(fps)
    lifespan = int(story.get("lifespan", 60))
    beat_tms = meta["beats"]
    groups = meta["groups"]

    # Locate active beat
    bi = len(beat_tms) - 1
    for i, bm in enumerate(beat_tms):
        if t_abs < float(bm["end_s"]):
            bi = i
            break

    bm = beat_tms[bi]
    beat = beats[bi]
    group_idx = next(
        (gi for gi, g in enumerate(groups) if g["group_id"] == bm["group_id"]),
        0,
    )
    grp = groups[group_idx]
    act = acts[grp["act_index"]]

    beat_local_t = max(0.0, t_abs - float(bm["start_s"]))
    group_local_t = max(0.0, t_abs - float(grp["start_s"]))
    group_dur = float(grp["duration_s"])

    # Smooth age interpolation at act transitions (or per-beat age overrides)
    cur_age = float(beat.get("age", act.get("age", 1)))
    if bi > 0 and float(beats[bi - 1].get("age", cur_age)) != cur_age:
        prev_age = float(beats[bi - 1].get("age", cur_age))
        blend_t = group_local_t if beat["group_id"] != beats[bi - 1]["group_id"] else beat_local_t
        display_age = prev_age + (cur_age - prev_age) * ease_out_cubic(blend_t / 0.55)
    elif group_idx > 0:
        prev_age = float(groups[group_idx - 1]["age"])
        display_age = prev_age + (cur_age - prev_age) * ease_out_cubic(group_local_t / 0.55)
    else:
        display_age = cur_age

    fn = SCENE_RENDERERS.get(act.get("type", "candle_portrait"), SCENE_RENDERERS["candle_portrait"])
    img = _render_group_image(acts, beats, meta, group_idx, t_abs, speech_amp)
    is_hook = act.get("type") == "hook"

    # 0.35s cross-dissolve ONLY across visual act boundaries
    xfade_s = 0.35
    if group_idx > 0 and group_local_t < xfade_s:
        prev_img = _render_group_image(acts, beats, meta, group_idx - 1, t_abs, 0.0)
        img = Image.blend(prev_img, img, ease_in_out(group_local_t / xfade_s))
    elif group_idx == 0 and t_abs < 0.45 and not is_hook:
        black = Image.new("RGBA", (W, H), (10, 8, 6, 255))
        img = Image.blend(black, img, ease_out_cubic(t_abs / 0.45))

    if not is_hook:
        draw_hud(
            img,
            year_str=beat.get("year", act.get("year", "")),
            location_str=beat.get("location", act.get("location", "")),
            age_val=display_age,
            lifespan=lifespan,
            citation=beat.get("citation", act.get("citation", "")),
        )

    reveal = 1.0 if beat.get("is_hook") else min(1.0, beat_local_t / 0.16)
    draw_subtitle(img, beat.get("subtitle", ""), reveal_frac=reveal)

    rem = float(meta["total_duration_s"]) - t_abs
    if rem < 0.9:
        black = Image.new("RGBA", (W, H), (10, 8, 6, 255))
        img = Image.blend(black, img, max(0.0, rem / 0.9))

    return np.asarray(img.convert("RGB"), dtype=np.uint8)


def _init_worker(
    story_json: str, acts_json: str, beats_json: str, meta_json: str, env_path: str, fps: int
) -> None:
    global _W_STORY, _W_ACTS, _W_META, _W_ENV, _W_FPS
    _W_STORY = json.loads(story_json)
    _W_ACTS = json.loads(acts_json)
    _W_BEATS[:] = json.loads(beats_json)
    _W_META = json.loads(meta_json)
    _W_ENV = np.load(env_path)
    _W_FPS = fps


_W_BEATS: List[Dict[str, Any]] = []


def _render_chunk(args: Tuple[int, int, str]) -> Tuple[int, str]:
    start_f, end_f, chunk_path = args
    assert _W_STORY is not None and _W_ACTS is not None and _W_META is not None and _W_ENV is not None
    with open(chunk_path, "wb") as f:
        for fi in range(start_f, end_f):
            amp = float(_W_ENV[fi]) if fi < _W_ENV.size else 0.0
            rgb = render_multiseg_frame(_W_STORY, _W_ACTS, _W_BEATS, _W_META, fi, _W_FPS, amp)
            f.write(rgb.tobytes())
    return start_f, chunk_path


def save_multiseg_contact_sheet(
    story: Dict[str, Any],
    acts: List[Dict[str, Any]],
    beats: List[Dict[str, Any]],
    meta: Dict[str, Any],
    fps: int,
    out_path: str,
) -> None:
    """Save a 4-column contact sheet sampling the mid-frame of every spoken beat."""
    picks = []
    if beats and beats[0].get("is_hook"):
        # Frame 0 = what the feed shows before the viewer decides to stay
        rgb0 = render_multiseg_frame(story, acts, beats, meta, 0, fps, 0.0)
        picks.append(Image.fromarray(rgb0).resize((480, 270), Image.LANCZOS))
    for bm in meta["beats"]:
        mid_t = float(bm["start_s"]) + float(bm["duration_s"]) * 0.52
        fi = int(round(mid_t * fps))
        amp = 0.0 if meta.get("no_tts") else 0.35
        rgb = render_multiseg_frame(story, acts, beats, meta, fi, fps, amp)
        picks.append(Image.fromarray(rgb).resize((480, 270), Image.LANCZOS))

    cols = 4
    rows = max(1, (len(picks) + cols - 1) // cols)
    canvas = Image.new("RGB", (cols * 480, rows * 270), (14, 11, 9))
    for i, im in enumerate(picks):
        canvas.paste(im, ((i % cols) * 480, (i // cols) * 270))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)


def export_gif(mp4_path: str, gif_path: str, start_s: float = 0.6, dur_s: float = 6.5) -> None:
    Path(gif_path).parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"trim={start_s:.2f}:{start_s + dur_s:.2f},setpts=PTS-STARTPTS,fps=12,scale=480:-1:flags=lanczos,"
        "split[s0][s1];[s0]palettegen=max_colors=160:stats_mode=diff[p];"
        "[s1][p]paletteuse=dither=bayer:bayer_scale=3"
    )
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp4_path, "-vf", vf, "-loop", "0", gif_path], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Multi-Scene Synced Historical Biography Video (1920x1080)")
    parser.add_argument("--story", required=True, help="Path to story JSON config")
    parser.add_argument("--tts-dir", default="", help="Directory to store/read cached per-beat TTS MP3s & timeline")
    parser.add_argument("--tts-only", action="store_true", help="Only synthesize TTS tracks & timeline, skip render")
    parser.add_argument("--split-narration", action="store_true", help="Auto-split 8-scene narration into 1-line beats")
    parser.add_argument("--no-tts", action="store_true", help="Skip Edge-TTS; time beats by text length + pure BGM")
    parser.add_argument("--output", default="", help="Output MP4 path")
    parser.add_argument("--contact-sheet", default="", help="Optional per-beat contact sheet JPG path")
    parser.add_argument("--cover", default="", help="Optional 1920x1080 cover JPG path")
    parser.add_argument("--gif", default="", help="Optional preview GIF path")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-beats", type=int, default=0, help="Render only first N beats (0 = all)")
    parser.add_argument("--sheet-only", action="store_true", help="Only build timeline + contact sheet (fast preview, no MP4)")
    args = parser.parse_args()

    t0 = time.time()
    story_path = Path(args.story).resolve()
    story = json.loads(story_path.read_text(encoding="utf-8"))
    acts, beats = expand_story_to_beats(story, split_narration=args.split_narration)
    if args.max_beats and args.max_beats > 0:
        beats = beats[: args.max_beats]
    shots.assign_beat_shots(acts, beats, enabled=bool(story.get("shot_switch", True)))

    default_tts_name = "tts_multiseg_preview" if (args.max_beats and args.max_beats > 0) else "tts_multiseg"
    tts_dir = args.tts_dir or str(story_path.parent / "build" / default_tts_name)

    mode_label = "no-TTS reading timing" if args.no_tts else f"Edge-TTS ({story.get('tts_voice', 'zh-CN-YunjianNeural')})"
    print(f"[history-bio-multiseg] Preparing {len(beats)} beats across {len(acts)} visual acts ({mode_label})...", flush=True)
    meta = build_timeline(story, acts, beats, tts_dir, no_tts=args.no_tts)
    print(f"  Timeline ready: {len(meta['beats'])} beats | {len(meta['groups'])} acts | Total={meta['total_duration_s']:.2f}s", flush=True)

    if args.tts_only:
        return
    if args.sheet_only:
        if not args.contact_sheet:
            raise ValueError("--contact-sheet is required with --sheet-only")
        save_multiseg_contact_sheet(story, acts, beats, meta, args.fps, args.contact_sheet)
        print(f"  Contact sheet saved: {args.contact_sheet} ({time.time() - t0:.1f}s)", flush=True)
        return
    if not args.output:
        raise ValueError("--output is required when not using --tts-only")

    total_dur = float(meta["total_duration_s"])
    n_frames = int(math.ceil(total_dur * args.fps))
    print(f"[history-bio-multiseg] Rendering {W}x{H}@{args.fps}fps ({n_frames} frames, {total_dur:.2f}s) with {args.workers} workers...", flush=True)

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = str(Path(tmpdir) / "mixed.wav")
        env_path = str(Path(tmpdir) / "speech_env.npy")
        ffmpeg_log = str(Path(tmpdir) / "ffmpeg.log")

        speech_env, a_stats = mix_multiseg_audio(meta, wav_path, fps=args.fps, no_tts=args.no_tts)
        np.save(env_path, speech_env)
        print(f"  Audio mixed: RMS={a_stats['rms_db']} dBFS | Peak={a_stats['peak_db']} dBFS", flush=True)

        chunk_size = max(30, int(math.ceil(n_frames / (args.workers * 3))))
        chunks = []
        for ci, s_f in enumerate(range(0, n_frames, chunk_size)):
            e_f = min(n_frames, s_f + chunk_size)
            chunks.append((s_f, e_f, str(Path(tmpdir) / f"chunk_{ci:03d}.rgb")))

        story_json = json.dumps(story, ensure_ascii=False)
        acts_json = json.dumps(acts, ensure_ascii=False)
        beats_json = json.dumps(beats, ensure_ascii=False)
        meta_json = json.dumps(meta, ensure_ascii=False)

        completed: Dict[int, str] = {}
        with ProcessPoolExecutor(
            max_workers=args.workers,
            initializer=_init_worker,
            initargs=(story_json, acts_json, beats_json, meta_json, env_path, args.fps),
        ) as ex:
            futs = [ex.submit(_render_chunk, ch) for ch in chunks]
            done_c = 0
            for fut in as_completed(futs):
                s_f, cpath = fut.result()
                completed[s_f] = cpath
                done_c += 1
                if done_c % 4 == 0 or done_c == len(chunks):
                    print(f"  Rendered chunk {done_c}/{len(chunks)} ({time.time() - t0:.1f}s)", flush=True)

        cmd = [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-vcodec",
            "rawvideo",
            "-s",
            f"{W}x{H}",
            "-pix_fmt",
            "rgb24",
            "-r",
            str(args.fps),
            "-i",
            "-",
            "-i",
            wav_path,
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-level:v",
            "4.2",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "19",
            "-preset",
            "medium",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            args.output,
        ]
        with open(ffmpeg_log, "wb") as logf:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=logf)
            assert proc.stdin is not None
            for s_f in sorted(completed.keys()):
                cpath = Path(completed[s_f])
                with open(cpath, "rb") as cf:
                    while True:
                        block = cf.read(4 * 1024 * 1024)
                        if not block:
                            break
                        proc.stdin.write(block)
                cpath.unlink(missing_ok=True)
            proc.stdin.close()
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError(f"FFmpeg error (rc={rc}): {Path(ffmpeg_log).read_text(errors='ignore')}")

    size_mb = Path(args.output).stat().st_size / (1024 * 1024)
    print(f"  MP4 encoded: {args.output} ({size_mb:.2f} MB)", flush=True)

    if args.contact_sheet:
        save_multiseg_contact_sheet(story, acts, beats, meta, args.fps, args.contact_sheet)
        print(f"  Contact sheet saved: {args.contact_sheet}", flush=True)

    if args.cover:
        render_cover.generate_cover(story, args.cover)

    if args.gif:
        export_gif(args.output, args.gif, start_s=0.6, dur_s=6.5)
        gif_mb = Path(args.gif).stat().st_size / (1024 * 1024)
        print(f"  GIF saved: {args.gif} ({gif_mb:.2f} MB)", flush=True)

    print(f"[history-bio-multiseg] Done in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()

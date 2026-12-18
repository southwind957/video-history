"""
Multi-Core CLI Renderer for Second-Person Historical Biography Videos (1920x1080 @ 30fps).

Supports two clean workflows:
  1. Single-pass end-to-end:
       python render_history.py --story examples/huo_qubing/story.json --output docs/demo_huo_qubing.mp4
  2. Split TTS + offline render (ideal for sandboxed / air-gapped pipelines):
       python render_history.py --story examples/huo_qubing/story.json --tts-dir build/tts --tts-only
       python render_history.py --story examples/huo_qubing/story.json --tts-dir build/tts --output docs/demo_huo_qubing.mp4
"""

from __future__ import annotations

import os

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
import json
import math
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from history_audio import generate_tts_tracks, mix_narration_and_bgm
from history_scenes import H, W, render_video_frame


_W_STORY: Dict[str, Any] | None = None
_W_TIMELINE: List[Dict[str, Any]] | None = None
_W_ENV: np.ndarray | None = None
_W_FPS: int = 30


def _init_worker(story_json: str, timeline_json: str, env_path: str, fps: int) -> None:
    global _W_STORY, _W_TIMELINE, _W_ENV, _W_FPS
    _W_STORY = json.loads(story_json)
    _W_TIMELINE = json.loads(timeline_json)
    _W_ENV = np.load(env_path)
    _W_FPS = fps


def _render_chunk(args: Tuple[int, int, str]) -> Tuple[int, str]:
    start_f, end_f, chunk_path = args
    assert _W_STORY is not None and _W_TIMELINE is not None and _W_ENV is not None
    with open(chunk_path, "wb") as f:
        for fi in range(start_f, end_f):
            amp = float(_W_ENV[fi]) if fi < _W_ENV.size else 0.0
            rgb = render_video_frame(_W_STORY, _W_TIMELINE, fi, _W_FPS, amp)
            f.write(rgb.tobytes())
    return start_f, chunk_path


def save_contact_sheet(story: Dict[str, Any], timeline: List[Dict[str, Any]], fps: int, out_path: str) -> None:
    """Save a crisp 2x4 (or 3x4) contact sheet showing the hero mid-frame of every scene."""
    picks = []
    for tm in timeline:
        mid_t = float(tm["start_s"]) + float(tm["duration_s"]) * 0.58
        fi = int(round(mid_t * fps))
        rgb = render_video_frame(story, timeline, fi, fps, 0.35)
        picks.append(Image.fromarray(rgb).resize((480, 270), Image.LANCZOS))

    cols = 4
    rows = (len(picks) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * 480, rows * 270), (14, 11, 9))
    for i, im in enumerate(picks):
        canvas.paste(im, ((i % cols) * 480, (i // cols) * 270))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=92)


def export_gif(mp4_path: str, gif_path: str, start_s: float = 0.8, dur_s: float = 6.5) -> None:
    Path(gif_path).parent.mkdir(parents=True, exist_ok=True)
    vf = (
        f"trim={start_s:.2f}:{start_s + dur_s:.2f},setpts=PTS-STARTPTS,fps=12,scale=480:-1:flags=lanczos,"
        "split[s0][s1];[s0]palettegen=max_colors=160:stats_mode=diff[p];"
        "[s1][p]paletteuse=dither=bayer:bayer_scale=3"
    )
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp4_path, "-vf", vf, "-loop", "0", gif_path], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render Second-Person Historical Biography Video (1920x1080)")
    parser.add_argument("--story", required=True, help="Path to story JSON config")
    parser.add_argument("--tts-dir", default="", help="Directory to store/read cached per-scene TTS MP3s & timeline.json")
    parser.add_argument("--tts-only", action="store_true", help="Only synthesize TTS tracks & timeline.json, skip video render")
    parser.add_argument("--output", default="", help="Output MP4 path")
    parser.add_argument("--contact-sheet", default="", help="Optional scene contact sheet JPG path")
    parser.add_argument("--gif", default="", help="Optional README preview GIF path")
    parser.add_argument("--audio-preview", default="", help="Optional MP3 copy of mixed audio for QA")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--workers", type=int, default=max(1, min(8, (os.cpu_count() or 4) // 2)))
    args = parser.parse_args()

    t0 = time.time()
    story = json.loads(Path(args.story).read_text(encoding="utf-8"))
    tts_dir = args.tts_dir or str(Path(args.story).resolve().parent / "build" / "tts")
    timeline_path = Path(tts_dir) / "timeline.json"

    if args.tts_only or not timeline_path.exists():
        print(f"[history-bio] Synthesizing Chinese narration via Edge-TTS ({story.get('tts_voice','zh-CN-YunjianNeural')})...", flush=True)
        meta = generate_tts_tracks(story, tts_dir)
        print(f"  TTS done: {len(meta['scenes'])} scenes | Total duration = {meta['total_duration_s']:.2f}s", flush=True)
        if args.tts_only:
            return
    else:
        meta = json.loads(timeline_path.read_text(encoding="utf-8"))
        print(f"[history-bio] Loaded cached TTS timeline: {len(meta['scenes'])} scenes | {meta['total_duration_s']:.2f}s", flush=True)

    if not args.output:
        raise ValueError("--output is required when not using --tts-only")

    total_dur = float(meta["total_duration_s"])
    n_frames = int(math.ceil(total_dur * args.fps))
    print(f"[history-bio] Rendering {W}x{H}@{args.fps}fps ({n_frames} frames, {total_dur:.2f}s) with {args.workers} workers...", flush=True)

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        wav_path = str(Path(tmpdir) / "mixed.wav")
        env_path = str(Path(tmpdir) / "speech_env.npy")
        ffmpeg_log = str(Path(tmpdir) / "ffmpeg.log")

        speech_env, a_stats = mix_narration_and_bgm(meta, wav_path, fps=args.fps)
        np.save(env_path, speech_env)
        print(f"  Audio mixed: RMS={a_stats['rms_db']} dBFS | Peak={a_stats['peak_db']} dBFS", flush=True)

        if args.audio_preview:
            Path(args.audio_preview).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-c:a", "libmp3lame", "-b:a", "192k", args.audio_preview], check=True)

        # Split into contiguous frame chunks for high-throughput multi-core rendering
        chunk_size = max(30, int(math.ceil(n_frames / (args.workers * 3))))
        chunks = []
        for ci, s_f in enumerate(range(0, n_frames, chunk_size)):
            e_f = min(n_frames, s_f + chunk_size)
            chunks.append((s_f, e_f, str(Path(tmpdir) / f"chunk_{ci:03d}.rgb")))

        story_json = json.dumps(story, ensure_ascii=False)
        timeline_json = json.dumps(meta["scenes"], ensure_ascii=False)

        completed: Dict[int, str] = {}
        with ProcessPoolExecutor(
            max_workers=args.workers,
            initializer=_init_worker,
            initargs=(story_json, timeline_json, env_path, args.fps),
        ) as ex:
            futs = [ex.submit(_render_chunk, ch) for ch in chunks]
            done_c = 0
            for fut in as_completed(futs):
                s_f, cpath = fut.result()
                completed[s_f] = cpath
                done_c += 1
                if done_c % 4 == 0 or done_c == len(chunks):
                    print(f"  Rendered chunk {done_c}/{len(chunks)} ({time.time()-t0:.1f}s)", flush=True)

        # Pipe raw RGB chunks into FFmpeg H.264 High yuv420p + AAC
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
        save_contact_sheet(story, meta["scenes"], args.fps, args.contact_sheet)
        print(f"  Contact sheet saved: {args.contact_sheet}", flush=True)

    if args.gif:
        export_gif(args.output, args.gif, start_s=0.6, dur_s=6.5)
        gif_mb = Path(args.gif).stat().st_size / (1024 * 1024)
        print(f"  GIF saved: {args.gif} ({gif_mb:.2f} MB)", flush=True)

    print(f"[history-bio] Done in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()

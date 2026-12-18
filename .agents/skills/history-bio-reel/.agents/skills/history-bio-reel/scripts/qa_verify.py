"""
Automated QA Validator for Second-Person Historical Biography Videos (1920x1080 @ 30fps).
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np


def run_probe(mp4_path: str) -> dict:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", mp4_path],
        text=True,
    )
    return json.loads(out)


def measure_audio_stats(mp4_path: str) -> tuple[float, float]:
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", mp4_path, "-f", "f32le", "-ac", "2", "-ar", "44100", "-"]
    )
    arr = np.frombuffer(raw, dtype=np.float32)
    rms = float(np.sqrt(np.mean(arr * arr)) + 1e-12)
    peak = float(np.max(np.abs(arr)) + 1e-12)
    return 20.0 * math.log10(rms), 20.0 * math.log10(peak)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python qa_verify.py <video.mp4>")
        sys.exit(1)

    mp4 = sys.argv[1]
    info = run_probe(mp4)
    streams = info.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = float(info.get("format", {}).get("duration", 0.0))

    errors = []
    if not v:
        errors.append("Missing video stream")
    else:
        if (int(v["width"]), int(v["height"])) != (1920, 1080):
            errors.append(f"Expected 1920x1080, got {v['width']}x{v['height']}")
        if v.get("codec_name") != "h264":
            errors.append(f"Expected h264, got {v.get('codec_name')}")
        if v.get("pix_fmt") != "yuv420p":
            errors.append(f"Expected yuv420p, got {v.get('pix_fmt')}")

    rms_db, peak_db = -99.0, -99.0
    if not a:
        errors.append("Missing audio stream")
    else:
        if a.get("codec_name") != "aac":
            errors.append(f"Expected aac, got {a.get('codec_name')}")
        rms_db, peak_db = measure_audio_stats(mp4)
        if rms_db < -24.0 or rms_db > -10.0:
            errors.append(f"Audio RMS out of range [-24, -10]: {rms_db:.1f} dBFS")
        if peak_db > -0.3:
            errors.append(f"Audio peak too hot (> -0.3 dBFS): {peak_db:.1f} dBFS")

    print(f"=== QA VERIFY: {Path(mp4).name} ===")
    if v:
        print(f"  Video: {v['width']}x{v['height']} {v['codec_name']}/{v['pix_fmt']} @ {v['r_frame_rate']} | Dur={dur:.2f}s")
    if a:
        print(f"  Audio: {a['codec_name']} {a['sample_rate']}Hz {a['channels']}ch | RMS={rms_db:.1f} dBFS | Peak={peak_db:.1f} dBFS")

    if errors:
        print("RESULT: FAILED")
        for e in errors:
            print("  -", e)
        sys.exit(1)
    print("RESULT: PASSED (0 errors)")


if __name__ == "__main__":
    main()

"""Decoding of input files that libsndfile cannot read (video containers such as mp4 and m4v)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf

# Containers whose audio track is decoded with ffmpeg (Demucs does the same when separating).
VIDEO_EXTENSIONS = (".mp4", ".m4v")
DECODE_RATE = 44100
FFMPEG_HINT = (
    "ffmpeg is needed to read mp4/m4v files but was not found. Install it "
    "(Windows: `scoop install ffmpeg`, macOS: `brew install ffmpeg`, Linux: your package "
    "manager) or convert the file to wav, flac or mp3 first."
)


def is_video(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTENSIONS


def has_ffmpeg() -> bool:
    return shutil.which("ffmpeg") is not None


def read_audio(path: Path) -> tuple[np.ndarray, int]:
    """Read `path` as float32 frames x channels. mp4/m4v go through ffmpeg (44.1 kHz stereo)."""
    if not is_video(path):
        return sf.read(path, dtype="float32", always_2d=True)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError(FFMPEG_HINT)
    proc = subprocess.run(
        [ffmpeg, "-v", "error", "-i", str(path), "-vn", "-f", "f32le", "-ac", "2",
         "-ar", str(DECODE_RATE), "-"],
        capture_output=True,
        check=False,
    )  # fmt: skip
    if proc.returncode != 0 or not proc.stdout:
        detail = proc.stderr.decode(errors="replace").strip() or "no audio track"
        raise RuntimeError(f"ffmpeg could not read {path.name}: {detail}")
    data = np.frombuffer(proc.stdout, dtype=np.float32).reshape(-1, 2)
    return data, DECODE_RATE

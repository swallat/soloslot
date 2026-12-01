import stat
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from soloslot import media
from soloslot.config import Song
from soloslot.process import separate_only


def _fake_ffmpeg(tmp_path: Path, monkeypatch, *, ok: bool = True) -> None:
    """A stand-in `ffmpeg` that prints 0.5 s of silence (float32 stereo) or fails."""
    script = tmp_path / "bin" / "ffmpeg"
    script.parent.mkdir()
    body = (
        "import sys; sys.stdout.buffer.write(bytes(176400))"
        if ok
        else "import sys; sys.stderr.write('boom'); sys.exit(1)"
    )
    script.write_text(f"#!{sys.executable}\n{body}\n")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", str(script.parent))


def test_is_video():
    assert media.is_video(Path("a.MP4")) and media.is_video(Path("a.m4v"))
    assert not media.is_video(Path("a.mp3"))


def test_plain_audio_is_read_with_soundfile(tmp_path: Path):
    path = tmp_path / "a.wav"
    sf.write(path, np.zeros((100, 2), dtype="float32"), 22050)
    data, rate = media.read_audio(path)
    assert (data.shape, rate) == ((100, 2), 22050)


@pytest.mark.skipif(not Path("/bin/sh").exists(), reason="needs a POSIX shell")
def test_video_audio_is_decoded_with_ffmpeg(tmp_path: Path, monkeypatch):
    _fake_ffmpeg(tmp_path, monkeypatch)
    data, rate = media.read_audio(tmp_path / "clip.m4v")
    assert rate == media.DECODE_RATE and data.shape == (22050, 2)


@pytest.mark.skipif(not Path("/bin/sh").exists(), reason="needs a POSIX shell")
def test_ffmpeg_failure_is_reported(tmp_path: Path, monkeypatch):
    _fake_ffmpeg(tmp_path, monkeypatch, ok=False)
    with pytest.raises(RuntimeError, match="boom"):
        media.read_audio(tmp_path / "clip.mp4")


def test_missing_ffmpeg_explains_how_to_install(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(RuntimeError, match="ffmpeg is needed"):
        media.read_audio(tmp_path / "clip.mp4")


def test_separating_a_video_without_ffmpeg_stops_with_a_hint(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"x")
    song = Song(name="clip", folder=tmp_path / "s", output=tmp_path / "o", solos=(), input=clip)
    lines: list[str] = []
    assert separate_only(song, log=lines.append) is False
    assert any("ffmpeg is needed" in line for line in lines)

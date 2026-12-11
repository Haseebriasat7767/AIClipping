import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from worker.analysis import _metadata_from_probe
from worker.audio import audio_energy_score
from worker.pipeline import _write_clip_srt
from worker.transcription import _stamp


def test_srt_timestamp_format():
    assert _stamp(0) == "00:00:00,000"
    assert _stamp(61.234) == "00:01:01,234"
    assert _stamp(3661.5) == "01:01:01,500"


def test_clip_srt_is_shifted_and_has_real_line_breaks(tmp_path):
    target = tmp_path / "clip.srt"
    _write_clip_srt(
        [{"start": 12.0, "end": 14.5, "text": "السلام علیکم"},
         {"start": 19.0, "end": 21.0, "text": "خوش آمدید"}],
        13.0, 20.0, target,
    )
    content = target.read_text(encoding="utf-8")
    assert "00:00:00,000 --> 00:00:01,500" in content
    assert "00:00:06,000 --> 00:00:07,000" in content
    assert "\\n" not in content
    assert "السلام علیکم" in content

def test_audio_energy_score_prefers_audible_moments():
    quiet = [{"start": 0.0, "end": 1.0, "rms": 0.02}]
    lively = [{"start": 0.0, "end": 1.0, "rms": 0.35}]
    assert audio_energy_score(0, 1, lively) > audio_energy_score(0, 1, quiet)
    assert audio_energy_score(2, 3, quiet) == 0.0

def test_probe_metadata_requires_a_video_stream():
    try:
        _metadata_from_probe({"format": {"duration": "10"}, "streams": [{"codec_type": "audio"}]})
    except ValueError as exc:
        assert "video stream" in str(exc)
    else:
        raise AssertionError("Audio-only input should be rejected as a video")


def test_probe_metadata_reports_silent_video():
    metadata = _metadata_from_probe({
        "format": {"duration": "12.5"},
        "streams": [{"codec_type": "video", "width": 1920, "height": 1080}],
    })
    assert metadata["duration_seconds"] == 12.5
    assert metadata["has_audio"] is False


def test_ffmpeg_subtitle_path_escapes_filter_special_characters(tmp_path):
    from worker.render import _escape_filter_path

    path = tmp_path / "episode's, [final].srt"
    escaped = _escape_filter_path(path)
    assert "\\'" in escaped
    assert "\\," in escaped
    assert "\\[" in escaped
    assert "\\]" in escaped

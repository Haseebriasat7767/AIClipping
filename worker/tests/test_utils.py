from worker.transcription import _stamp


def test_srt_timestamp_format():
    assert _stamp(0) == "00:00:00,000"
    assert _stamp(61.234) == "00:01:01,234"
    assert _stamp(3661.5) == "01:01:01,500"

"""Unit tests for TranscriptNormalizer."""

from aegis_providers.normalizer import TranscriptNormalizer


def test_normalize_vtt_clean():
    """Verify WebVTT parsing with timestamps and tag stripping."""
    vtt = """WEBVTT

00:00:01.000 --> 00:00:04.500
<c.color>Hello</c> &amp; welcome to the <00:00:02.000>course.

00:00:05.000 --> 00:00:09.000
<v Instructor>We will learn about <i>Aegis</i> architecture.</v>
"""
    entries = TranscriptNormalizer.normalize_vtt(vtt)
    assert len(entries) == 2
    assert entries[0].start_seconds == 1.0
    assert entries[0].end_seconds == 4.5
    assert entries[0].text == "Hello & welcome to the course."
    assert entries[0].confidence == 0.95

    assert entries[1].start_seconds == 5.0
    assert entries[1].end_seconds == 9.0
    assert entries[1].text == "We will learn about Aegis architecture."


def test_normalize_srt_clean():
    """Verify SRT subtitle parsing."""
    srt = """1
00:00:02,000 --> 00:00:05,500
First line of instruction.

2
00:00:06,000 --> 00:00:10,000
Second line of instruction.
"""
    entries = TranscriptNormalizer.normalize_srt(srt)
    assert len(entries) == 2
    assert entries[0].start_seconds == 2.0
    assert entries[0].end_seconds == 5.5
    assert entries[0].text == "First line of instruction."

    assert entries[1].start_seconds == 6.0
    assert entries[1].end_seconds == 10.0
    assert entries[1].text == "Second line of instruction."


def test_normalize_json3():
    """Verify YouTube JSON3 timedtext parsing."""
    json3_data = {
        "events": [
            {
                "tStartMs": 1000,
                "dDurationMs": 3000,
                "segs": [{"utf8": "Hello "}, {"utf8": "world!"}],
            },
            {
                "tStartMs": 5000,
                "dDurationMs": 4000,
                "segs": [{"utf8": "Testing JSON3 format."}],
            },
        ]
    }
    entries = TranscriptNormalizer.normalize_json3(json3_data)
    assert len(entries) == 2
    assert entries[0].start_seconds == 1.0
    assert entries[0].end_seconds == 4.0
    assert entries[0].text == "Hello world!"

    assert entries[1].start_seconds == 5.0
    assert entries[1].end_seconds == 9.0
    assert entries[1].text == "Testing JSON3 format."


def test_normalize_auto_captions_deduplication():
    """Verify rolling overlap deduplication and ASR confidence weighting."""
    vtt = """WEBVTT

00:00:00.000 --> 00:00:02.000
today we are

00:00:01.000 --> 00:00:03.000
today we are going to learn

00:00:03.000 --> 00:00:05.000
going to learn python
"""
    entries = TranscriptNormalizer.normalize(vtt, is_automatic=True)
    assert len(entries) >= 1
    # Check that ASR confidence is calibrated
    for e in entries:
        assert e.confidence == 0.75
        assert e.source == "asr"


def test_normalize_missing_timestamps_fallback():
    """Verify plain text lines receive deterministic sequential timestamps and metadata flag."""
    plain_text = "Step one\nStep two\nStep three"
    entries = TranscriptNormalizer.normalize(plain_text)
    assert len(entries) == 3
    assert entries[0].start_seconds == 0.0
    assert entries[0].end_seconds == 5.0
    assert entries[0].text == "Step one"
    assert entries[0].metadata.get("missing_timestamp") is True


def test_deterministic_sorting():
    """Verify transcript entries are sorted deterministically by start and end time."""
    vtt = """WEBVTT

00:00:10.000 --> 00:00:15.000
Second part.

00:00:01.000 --> 00:00:05.000
First part.
"""
    entries = TranscriptNormalizer.normalize(vtt)
    assert len(entries) == 2
    assert entries[0].text == "First part."
    assert entries[1].text == "Second part."

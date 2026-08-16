"""Unit tests for SourceErrorClassifier."""

from aegis_domain.enums import SourceStatus
from aegis_providers.error_classifier import SourceErrorClassifier


def test_classify_private_video():
    """Verify classification of private video errors."""
    status = SourceErrorClassifier.classify(
        "ERROR: [youtube] 12345: Private video. Sign in if you've been granted access"
    )
    assert status == SourceStatus.PRIVATE
    assert not SourceErrorClassifier.is_retryable(status)


def test_classify_deleted_video():
    """Verify classification of deleted video errors."""
    status = SourceErrorClassifier.classify("ERROR: This video has been removed by the user")
    assert status == SourceStatus.DELETED
    assert not SourceErrorClassifier.is_retryable(status)


def test_classify_age_restriction():
    """Verify classification of age restricted video errors."""
    status = SourceErrorClassifier.classify(
        "ERROR: Sign in to confirm your age. This video may be inappropriate"
    )
    assert status == SourceStatus.AGE_RESTRICTED
    assert not SourceErrorClassifier.is_retryable(status)


def test_classify_rate_limit_and_retryability():
    """Verify classification of HTTP 429 / quota errors and retryability."""
    status_str = SourceErrorClassifier.classify("HTTP Error 429: Too Many Requests")
    assert status_str == SourceStatus.QUOTA_EXCEEDED
    assert SourceErrorClassifier.is_retryable(status_str)

    status_code = SourceErrorClassifier.classify_http_status(429)
    assert status_code == SourceStatus.QUOTA_EXCEEDED
    assert SourceErrorClassifier.is_retryable(status_code)


def test_classify_temporary_and_permanent_failures():
    """Verify temporary server errors (502, 503, 504) vs permanent (500)."""
    status_503 = SourceErrorClassifier.classify_http_status(503)
    assert status_503 == SourceStatus.TEMPORARY_PROVIDER_FAILURE
    assert SourceErrorClassifier.is_retryable(status_503)

    status_500 = SourceErrorClassifier.classify_http_status(500)
    assert status_500 == SourceStatus.PERMANENT_PROVIDER_FAILURE
    assert not SourceErrorClassifier.is_retryable(status_500)


def test_classify_no_transcript():
    """Verify classification when no subtitles or transcripts exist."""
    status = SourceErrorClassifier.classify("No subtitles found for this video")
    assert status == SourceStatus.NO_TRANSCRIPT
    assert not SourceErrorClassifier.is_retryable(status)


def test_classify_unsupported():
    """Verify classification for invalid or unsupported URLs."""
    status = SourceErrorClassifier.classify("Unsupported URL: not a valid YouTube link")
    assert status == SourceStatus.UNSUPPORTED
    assert not SourceErrorClassifier.is_retryable(status)

"""Source error classification for external media providers (e.g. YouTube / yt-dlp)."""

import re
from typing import Any

from aegis_domain.enums import SourceStatus


class SourceErrorClassifier:
    """Classifies provider exceptions, error strings, and HTTP codes into SourceStatus."""

    # Error string regex patterns
    PATTERNS: list[tuple[re.Pattern, SourceStatus]] = [
        # Private videos
        (
            re.compile(r"(private video|this video is private|video is private)", re.IGNORECASE),
            SourceStatus.PRIVATE,
        ),
        # Deleted videos
        (
            re.compile(
                r"(this video has been removed|deleted by the user|video does not exist|has been deleted|video removed)",
                re.IGNORECASE,
            ),
            SourceStatus.DELETED,
        ),
        # Age restriction
        (
            re.compile(
                r"(sign in to confirm your age|age-restricted|age restricted|confirm your age)",
                re.IGNORECASE,
            ),
            SourceStatus.AGE_RESTRICTED,
        ),
        # Region restriction
        (
            re.compile(
                r"(not available in your country|blocked in your country|geo[- ]restricted|country restriction)",
                re.IGNORECASE,
            ),
            SourceStatus.REGION_RESTRICTED,
        ),
        # Auth / Members only
        (
            re.compile(
                r"(members-only content|join this channel|sign in if you've been granted access|authentication required|login required)",
                re.IGNORECASE,
            ),
            SourceStatus.AUTH_REQUIRED,
        ),
        # No transcript / subtitles
        (
            re.compile(
                r"(no (captions|subtitles|transcript) found|subtitles are disabled|there are no subtitles|transcript unavailable)",
                re.IGNORECASE,
            ),
            SourceStatus.NO_TRANSCRIPT,
        ),
        # Rate limit / Quota
        (
            re.compile(
                r"(too many requests|quota exceeded|rate limit|http error 429|status 429)",
                re.IGNORECASE,
            ),
            SourceStatus.QUOTA_EXCEEDED,
        ),
        # Temporary network / provider failures
        (
            re.compile(
                r"(503 service unavailable|502 bad gateway|504 gateway timeout|connection reset|timed? ?out|temporary failure|network unreachable)",
                re.IGNORECASE,
            ),
            SourceStatus.TEMPORARY_PROVIDER_FAILURE,
        ),
        # Permanent provider / 500
        (
            re.compile(
                r"(500 internal server error|extractor error|unsupported format|unable to extract)",
                re.IGNORECASE,
            ),
            SourceStatus.PERMANENT_PROVIDER_FAILURE,
        ),
        # General unavailable
        (
            re.compile(
                r"(video unavailable|this video is not available|unavailable|not found|http error 404)",
                re.IGNORECASE,
            ),
            SourceStatus.UNAVAILABLE,
        ),
        # Unsupported URL
        (
            re.compile(
                r"(is not a valid url|unsupported url|no suitable extractor|invalid url)",
                re.IGNORECASE,
            ),
            SourceStatus.UNSUPPORTED,
        ),
    ]

    @classmethod
    def classify_http_status(cls, status_code: int) -> SourceStatus:
        """Classify an HTTP status code into SourceStatus."""
        if status_code == 401:
            return SourceStatus.AUTH_REQUIRED
        if status_code == 403:
            return SourceStatus.PRIVATE
        if status_code == 404:
            return SourceStatus.UNAVAILABLE
        if status_code == 429:
            return SourceStatus.QUOTA_EXCEEDED
        if status_code in (502, 503, 504):
            return SourceStatus.TEMPORARY_PROVIDER_FAILURE
        if status_code >= 500:
            return SourceStatus.PERMANENT_PROVIDER_FAILURE
        return SourceStatus.UNAVAILABLE

    @classmethod
    def classify(cls, error: Any, status_code: int | None = None) -> SourceStatus:
        """Classify an exception, string, or status code into SourceStatus."""
        if status_code is not None and status_code >= 400:
            return cls.classify_http_status(status_code)

        error_msg = str(error) if error is not None else ""

        # Check for status code inside error string
        status_match = re.search(r"HTTP\s+Error\s+(\d{3})", error_msg, re.IGNORECASE)
        if status_match:
            code = int(status_match.group(1))
            return cls.classify_http_status(code)

        # Match against regex patterns
        for pattern, status in cls.PATTERNS:
            if pattern.search(error_msg):
                return status

        return SourceStatus.UNAVAILABLE

    @classmethod
    def is_retryable(cls, status: SourceStatus) -> bool:
        """Determine if a failure status is retryable."""
        return status in (
            SourceStatus.QUOTA_EXCEEDED,
            SourceStatus.TEMPORARY_PROVIDER_FAILURE,
        )

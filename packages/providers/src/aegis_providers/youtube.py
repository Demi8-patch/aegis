"""Real yt-dlp implementation of SourceProvider with deterministic offline test mode."""

import asyncio
import logging
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

from aegis_providers.error_classifier import SourceErrorClassifier
from aegis_providers.interfaces import (
    DiscoveredPlaylistMetadata,
    DiscoveredVideoMetadata,
)

logger = logging.getLogger(__name__)


def extract_youtube_video_id(url: str) -> str:
    """Extract YouTube video ID from various URL formats."""
    parsed = urlparse(url)
    if "youtu.be" in parsed.netloc:
        return parsed.path.lstrip("/").split("?")[0]
    if "youtube.com" in parsed.netloc:
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            return qs["v"][0]
        match = re.search(r"/(?:embed|v|shorts)/([a-zA-Z0-9_-]{11})", parsed.path)
        if match:
            return match.group(1)
    # Direct video ID
    if re.fullmatch(r"[a-zA-Z0-9_-]{11}", url):
        return url
    return url.split("/")[-1].split("?")[0]


def extract_youtube_playlist_id(url: str) -> str:
    """Extract YouTube playlist ID from playlist URL."""
    parsed = urlparse(url)
    qs = parse_qs(parsed.query)
    if "list" in qs and qs["list"]:
        return qs["list"][0]
    match = re.search(r"list=([a-zA-Z0-9_-]+)", url)
    if match:
        return match.group(1)
    if url.startswith("PL") or url.startswith("UU") or url.startswith("FL"):
        return url
    return url.split("/")[-1].split("?")[0]


class YtDlpSourceProvider:
    """Source provider for YouTube playlists and videos using yt-dlp."""

    def __init__(
        self,
        mock_mode: bool = False,
        mock_data: dict[str, Any] | None = None,
        ydl_opts: dict[str, Any] | None = None,
    ) -> None:
        self.mock_mode = mock_mode
        self.mock_data = mock_data or {}
        self.ydl_opts = ydl_opts or {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitlesformat": "vtt/json3/best",
        }

    async def discover_playlist(self, playlist_url: str) -> DiscoveredPlaylistMetadata:
        """Discover a YouTube playlist and list all its videos."""
        playlist_id = extract_youtube_playlist_id(playlist_url)

        if self.mock_mode or playlist_id in self.mock_data:
            mock = self.mock_data.get(playlist_id, {})
            videos_raw = mock.get("videos", [])
            if not videos_raw and not mock:
                # Synthetic mock playlist
                videos = [
                    DiscoveredVideoMetadata(
                        external_video_id=f"{playlist_id}_vid_{i}",
                        url=f"https://www.youtube.com/watch?v={playlist_id}_vid_{i}",
                        title=f"Lesson {i + 1}: Core Concepts",
                        duration_seconds=300 + i * 60,
                        published_at="2026-01-01T00:00:00Z",
                        language="en",
                        raw_metadata={"mock": True, "index": i},
                    )
                    for i in range(3)
                ]
                return DiscoveredPlaylistMetadata(
                    external_playlist_id=playlist_id,
                    url=playlist_url,
                    title=f"Course Playlist {playlist_id}",
                    description="Comprehensive instructional playlist on agent architecture.",
                    channel_id="channel_123",
                    channel_title="Aegis Academy",
                    videos=videos,
                    raw_metadata={"mock": True, "playlist_id": playlist_id},
                )

            videos = [
                DiscoveredVideoMetadata(
                    external_video_id=v.get("id", f"{playlist_id}_vid_{idx}"),
                    url=v.get("url", f"https://www.youtube.com/watch?v={v.get('id')}"),
                    title=v.get("title", f"Video {idx + 1}"),
                    duration_seconds=v.get("duration", 300),
                    published_at=v.get("upload_date"),
                    language=v.get("language", "en"),
                    raw_metadata=v,
                )
                for idx, v in enumerate(videos_raw)
            ]
            return DiscoveredPlaylistMetadata(
                external_playlist_id=playlist_id,
                url=playlist_url,
                title=mock.get("title", f"Playlist {playlist_id}"),
                description=mock.get("description", "Mock playlist description"),
                channel_id=mock.get("channel_id", "channel_123"),
                channel_title=mock.get("channel_title", "Mock Channel"),
                videos=videos,
                raw_metadata=mock,
            )

        # Real yt-dlp call
        def _extract() -> dict[str, Any]:
            import yt_dlp

            opts = dict(self.ydl_opts)
            opts["extract_flat"] = "in_playlist"
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(playlist_url, download=False)

        try:
            info = await asyncio.to_thread(_extract)
        except Exception as ex:
            status = SourceErrorClassifier.classify(ex)
            logger.error(f"Failed to discover playlist {playlist_url}: {ex} (status={status})")
            raise

        entries = info.get("entries") or []
        videos = []
        for entry in entries:
            if not entry:
                continue
            vid_id = entry.get("id") or extract_youtube_video_id(entry.get("url", ""))
            v_url = entry.get("url") or f"https://www.youtube.com/watch?v={vid_id}"
            videos.append(
                DiscoveredVideoMetadata(
                    external_video_id=vid_id,
                    url=v_url,
                    title=entry.get("title"),
                    duration_seconds=entry.get("duration"),
                    published_at=entry.get("upload_date"),
                    language=entry.get("language", "en"),
                    raw_metadata=entry,
                )
            )

        return DiscoveredPlaylistMetadata(
            external_playlist_id=info.get("id", playlist_id),
            url=playlist_url,
            title=info.get("title"),
            description=info.get("description"),
            channel_id=info.get("channel_id") or info.get("uploader_id"),
            channel_title=info.get("channel") or info.get("uploader"),
            videos=videos,
            raw_metadata=info,
        )

    async def discover_video(self, video_url: str) -> DiscoveredVideoMetadata:
        """Discover a single YouTube video and extract its metadata."""
        video_id = extract_youtube_video_id(video_url)

        if self.mock_mode or video_id in self.mock_data:
            mock = self.mock_data.get(video_id, {})
            return DiscoveredVideoMetadata(
                external_video_id=video_id,
                url=video_url,
                title=mock.get("title", f"Video {video_id}"),
                duration_seconds=mock.get("duration", 360),
                published_at=mock.get("upload_date", "2026-01-01T00:00:00Z"),
                language=mock.get("language", "en"),
                raw_metadata=mock or {"mock": True, "video_id": video_id},
            )

        def _extract() -> dict[str, Any]:
            import yt_dlp

            opts = dict(self.ydl_opts)
            opts["extract_flat"] = False
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(video_url, download=False)

        try:
            info = await asyncio.to_thread(_extract)
        except Exception as ex:
            status = SourceErrorClassifier.classify(ex)
            logger.error(f"Failed to discover video {video_url}: {ex} (status={status})")
            raise

        return DiscoveredVideoMetadata(
            external_video_id=info.get("id", video_id),
            url=video_url,
            title=info.get("title"),
            duration_seconds=info.get("duration"),
            published_at=info.get("upload_date"),
            language=info.get("language", "en"),
            raw_metadata=info,
        )

    async def acquire_captions(self, video_url: str) -> dict[str, Any]:
        """Acquire subtitles/transcripts for a video."""
        video_id = extract_youtube_video_id(video_url)

        if self.mock_mode or video_id in self.mock_data:
            mock = self.mock_data.get(video_id, {})
            if "captions" in mock:
                return mock["captions"]
            # Synthetic default captions in VTT and json3 format
            vtt_sample = (
                "WEBVTT\n\n"
                "00:00:00.000 --> 00:00:05.000\n"
                "Welcome to the architectural overview of Aegis.\n\n"
                "00:00:05.000 --> 00:00:10.000\n"
                "In this lesson we cover deterministic knowledge compilation.\n\n"
                "00:00:10.000 --> 00:00:16.000\n"
                "Every claim requires evidence binding to source timestamps.\n"
            )
            return {
                "format": "vtt",
                "language": "en",
                "is_automatic": False,
                "subtitles": vtt_sample,
                "raw_metadata": {"video_id": video_id, "mock": True},
            }

        def _extract_captions() -> dict[str, Any]:
            import yt_dlp

            opts = dict(self.ydl_opts)
            opts["extract_flat"] = False
            opts["writesubtitles"] = True
            opts["writeautomaticsub"] = True
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                subtitles = info.get("subtitles") or {}
                auto_subtitles = info.get("automatic_captions") or {}

                # Check manual subtitles first, then automatic
                selected_format = None
                is_auto = False

                for lang in ["en", "en-US", "en-GB"] + list(subtitles.keys()):
                    if lang in subtitles:
                        for fmt in subtitles[lang]:
                            if fmt.get("ext") in ("vtt", "json3", "srv3", "ttml"):
                                selected_format = fmt
                                break
                    if selected_format:
                        break

                if not selected_format:
                    for lang in ["en", "en-US", "en-GB"] + list(auto_subtitles.keys()):
                        if lang in auto_subtitles:
                            for fmt in auto_subtitles[lang]:
                                if fmt.get("ext") in ("vtt", "json3", "srv3", "ttml"):
                                    selected_format = fmt
                                    is_auto = True
                                    break
                        if selected_format:
                            break

                subtitles_content = None
                if selected_format and selected_format.get("url"):
                    import urllib.request

                    try:
                        req = urllib.request.Request(
                            selected_format["url"], headers={"User-Agent": "Mozilla/5.0"}
                        )
                        with urllib.request.urlopen(req, timeout=15) as resp:
                            subtitles_content = resp.read().decode("utf-8", errors="replace")
                    except Exception as sub_err:
                        logger.warning(
                            f"Failed to download subtitles from url {selected_format.get('url')}: {sub_err}"
                        )

                return {
                    "video_id": info.get("id", video_id),
                    "title": info.get("title"),
                    "duration": info.get("duration"),
                    "chapters": info.get("chapters", []),
                    "format": selected_format.get("ext") if selected_format else "vtt",
                    "subtitles": subtitles_content or "",
                    "subtitles_info": selected_format,
                    "is_automatic": is_auto,
                    "raw_metadata": info,
                }

        try:
            return await asyncio.to_thread(_extract_captions)
        except Exception as ex:
            status = SourceErrorClassifier.classify(ex)
            logger.error(f"Failed to acquire captions for {video_url}: {ex} (status={status})")
            raise

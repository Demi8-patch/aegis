"""Transcript normalizer converting heterogeneous caption formats to deterministic timeline entries."""

import html
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class NormalizedTranscriptEntry:
    """A normalized timeline entry with deterministic ordering."""

    start_seconds: float
    end_seconds: float
    text: str
    source: str = "transcript"
    confidence: float = 0.95
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert entry to dictionary."""
        return asdict(self)


class TranscriptNormalizer:
    """Normalizes raw YouTube transcripts/captions (VTT, SRT, JSON3, TimedText)."""

    TAG_REGEX = re.compile(r"<[^>]+>")
    VTT_TIME_REGEX = re.compile(
        r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s+-->\s+(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
    )
    SRT_TIME_REGEX = re.compile(
        r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s+-->\s+(\d{2}):(\d{2}):(\d{2})[.,](\d{3})"
    )

    @classmethod
    def clean_text(cls, raw_text: str) -> str:
        """Strip tags, unescape HTML entities, and collapse whitespace."""
        if not raw_text:
            return ""
        # Remove tags like <c.color>, <00:00:00.000>, <v Speaker>, etc.
        cleaned = cls.TAG_REGEX.sub("", raw_text)
        # Unescape HTML entities (&amp;, &#39;, &quot;, etc.)
        cleaned = html.unescape(cleaned)
        # Remove any residual \r or extra whitespace
        cleaned = " ".join(cleaned.replace("\n", " ").split())
        return cleaned.strip()

    @classmethod
    def _parse_timestamp(
        cls,
        hours_str: str | None,
        minutes_str: str,
        seconds_str: str,
        millis_str: str,
    ) -> float:
        """Convert hours, minutes, seconds, milliseconds strings to float seconds."""
        hours = float(hours_str) if hours_str is not None else 0.0
        minutes = float(minutes_str)
        seconds = float(seconds_str)
        millis = float(millis_str) / 1000.0
        return round(hours * 3600.0 + minutes * 60.0 + seconds + millis, 3)

    @classmethod
    def normalize_vtt(
        cls,
        vtt_content: str,
        source: str = "vtt",
        confidence: float = 0.95,
    ) -> list[NormalizedTranscriptEntry]:
        """Parse WebVTT content into normalized entries."""
        entries: list[NormalizedTranscriptEntry] = []
        lines = vtt_content.replace("\r\n", "\n").replace("\r", "\n").split("\n")

        current_start: float | None = None
        current_end: float | None = None
        current_text_lines: list[str] = []

        for line in lines:
            line_str = line.strip()
            if not line_str:
                if current_start is not None and current_end is not None and current_text_lines:
                    combined_text = cls.clean_text(" ".join(current_text_lines))
                    if combined_text:
                        entries.append(
                            NormalizedTranscriptEntry(
                                start_seconds=current_start,
                                end_seconds=current_end,
                                text=combined_text,
                                source=source,
                                confidence=confidence,
                            )
                        )
                current_start = None
                current_end = None
                current_text_lines = []
                continue

            # Check if line is WEBVTT header, NOTE, or numeric identifier
            if (
                line_str.startswith("WEBVTT")
                or line_str.startswith("NOTE")
                or line_str.startswith("STYLE")
            ):
                continue

            time_match = cls.VTT_TIME_REGEX.search(line_str)
            if time_match:
                # Flush previous cue if any
                if current_start is not None and current_end is not None and current_text_lines:
                    combined_text = cls.clean_text(" ".join(current_text_lines))
                    if combined_text:
                        entries.append(
                            NormalizedTranscriptEntry(
                                start_seconds=current_start,
                                end_seconds=current_end,
                                text=combined_text,
                                source=source,
                                confidence=confidence,
                            )
                        )
                    current_text_lines = []

                h1, m1, s1, ms1, h2, m2, s2, ms2 = time_match.groups()
                current_start = cls._parse_timestamp(h1, m1, s1, ms1)
                current_end = cls._parse_timestamp(h2, m2, s2, ms2)
            elif current_start is not None:
                current_text_lines.append(line_str)

        # Flush final cue
        if current_start is not None and current_end is not None and current_text_lines:
            combined_text = cls.clean_text(" ".join(current_text_lines))
            if combined_text:
                entries.append(
                    NormalizedTranscriptEntry(
                        start_seconds=current_start,
                        end_seconds=current_end,
                        text=combined_text,
                        source=source,
                        confidence=confidence,
                    )
                )

        return cls._deduplicate_and_sort(entries)

    @classmethod
    def normalize_srt(
        cls,
        srt_content: str,
        source: str = "srt",
        confidence: float = 0.95,
    ) -> list[NormalizedTranscriptEntry]:
        """Parse SRT content into normalized entries."""
        entries: list[NormalizedTranscriptEntry] = []
        blocks = re.split(r"\n\s*\n", srt_content.replace("\r\n", "\n").replace("\r", "\n").strip())

        for block in blocks:
            lines = [b.strip() for b in block.split("\n") if b.strip()]
            if not lines:
                continue

            time_idx = -1
            time_match = None
            for idx, line in enumerate(lines):
                m = cls.SRT_TIME_REGEX.search(line)
                if m:
                    time_idx = idx
                    time_match = m
                    break

            if time_match is None or time_idx == -1:
                continue

            h1, m1, s1, ms1, h2, m2, s2, ms2 = time_match.groups()
            start_sec = cls._parse_timestamp(h1, m1, s1, ms1)
            end_sec = cls._parse_timestamp(h2, m2, s2, ms2)

            text_lines = lines[time_idx + 1 :]
            combined_text = cls.clean_text(" ".join(text_lines))
            if combined_text:
                entries.append(
                    NormalizedTranscriptEntry(
                        start_seconds=start_sec,
                        end_seconds=end_sec,
                        text=combined_text,
                        source=source,
                        confidence=confidence,
                    )
                )

        return cls._deduplicate_and_sort(entries)

    @classmethod
    def normalize_json3(
        cls,
        json3_data: dict | list | str,
        source: str = "json3",
        confidence: float = 0.85,
    ) -> list[NormalizedTranscriptEntry]:
        """Parse YouTube json3 / timedtext format into normalized entries."""
        if isinstance(json3_data, str):
            try:
                data = json.loads(json3_data)
            except Exception:
                return []
        else:
            data = json3_data

        entries: list[NormalizedTranscriptEntry] = []

        if isinstance(data, dict) and "events" in data:
            events = data.get("events", [])
            for ev in events:
                if not isinstance(ev, dict):
                    continue
                start_ms = ev.get("tStartMs", 0)
                dur_ms = ev.get("dDurationMs", 0)
                segs = ev.get("segs", [])
                text_parts = []
                for s in segs:
                    if isinstance(s, dict) and "utf8" in s:
                        text_parts.append(s["utf8"])
                text = cls.clean_text("".join(text_parts))
                if text and text != "\n":
                    start_sec = round(start_ms / 1000.0, 3)
                    end_sec = round((start_ms + dur_ms) / 1000.0, 3)
                    if end_sec < start_sec:
                        end_sec = start_sec
                    entries.append(
                        NormalizedTranscriptEntry(
                            start_seconds=start_sec,
                            end_seconds=end_sec,
                            text=text,
                            source=source,
                            confidence=confidence,
                        )
                    )
        elif isinstance(data, list):
            # Generic list of cue objects: [{"start": 0.0, "duration": 2.0, "text": "foo"}, ...]
            for item in data:
                if not isinstance(item, dict):
                    continue
                start_sec = float(item.get("start", item.get("start_seconds", 0.0)))
                duration = float(item.get("duration", item.get("duration_seconds", 0.0)))
                end_sec = float(item.get("end", item.get("end_seconds", start_sec + duration)))
                text = cls.clean_text(str(item.get("text", "")))
                conf = float(item.get("confidence", confidence))
                if text:
                    entries.append(
                        NormalizedTranscriptEntry(
                            start_seconds=start_sec,
                            end_seconds=max(start_sec, end_sec),
                            text=text,
                            source=str(item.get("source", source)),
                            confidence=conf,
                        )
                    )

        return cls._deduplicate_and_sort(entries)

    @classmethod
    def normalize(
        cls,
        raw_data: str | dict | list,
        format_hint: str | None = None,
        is_automatic: bool = False,
    ) -> list[NormalizedTranscriptEntry]:
        """Automatically detect format and normalize raw captions/transcript."""
        confidence = 0.75 if is_automatic else 0.95
        source_name = "asr" if is_automatic else "manual"

        if isinstance(raw_data, (dict, list)):
            return cls.normalize_json3(raw_data, source=source_name, confidence=confidence)

        if not isinstance(raw_data, str) or not raw_data.strip():
            return []

        raw_str = raw_data.strip()

        # Check JSON format
        if (raw_str.startswith("{") and raw_str.endswith("}")) or (
            raw_str.startswith("[") and raw_str.endswith("]")
        ):
            try:
                parsed = json.loads(raw_str)
                return cls.normalize_json3(parsed, source=source_name, confidence=confidence)
            except Exception:
                pass

        # Check WebVTT
        if "WEBVTT" in raw_str or (format_hint and "vtt" in format_hint.lower()):
            return cls.normalize_vtt(raw_str, source=source_name, confidence=confidence)

        # Check SRT
        if cls.SRT_TIME_REGEX.search(raw_str) or (format_hint and "srt" in format_hint.lower()):
            return cls.normalize_srt(raw_str, source=source_name, confidence=confidence)

        # Fallback to plain text lines
        lines = [cls.clean_text(line) for line in raw_str.split("\n") if cls.clean_text(line)]
        entries = []
        for idx, line in enumerate(lines):
            entries.append(
                NormalizedTranscriptEntry(
                    start_seconds=float(idx * 5),
                    end_seconds=float((idx + 1) * 5),
                    text=line,
                    source=f"{source_name}_plain",
                    confidence=confidence * 0.8,
                    metadata={"missing_timestamp": True},
                )
            )
        return cls._deduplicate_and_sort(entries)

    @classmethod
    def _deduplicate_and_sort(
        cls, entries: list[NormalizedTranscriptEntry]
    ) -> list[NormalizedTranscriptEntry]:
        """Deduplicate rolling consecutive entries and sort deterministically."""
        if not entries:
            return []

        # Sort by start_seconds, end_seconds, text
        sorted_entries = sorted(
            entries,
            key=lambda e: (e.start_seconds, e.end_seconds, e.text),
        )

        deduped: list[NormalizedTranscriptEntry] = []
        for entry in sorted_entries:
            if not entry.text:
                continue
            if deduped:
                prev = deduped[-1]
                # If exact identical text in same or adjacent time window, skip or merge
                if prev.text == entry.text:
                    if abs(entry.start_seconds - prev.start_seconds) < 2.0:
                        # Update end time
                        deduped[-1] = NormalizedTranscriptEntry(
                            start_seconds=prev.start_seconds,
                            end_seconds=max(prev.end_seconds, entry.end_seconds),
                            text=prev.text,
                            source=prev.source,
                            confidence=max(prev.confidence, entry.confidence),
                            metadata=prev.metadata,
                        )
                        continue

                # Remove rolling suffix repetition (common in YouTube auto captions)
                if prev.text in entry.text and entry.start_seconds <= prev.end_seconds:
                    # Replace previous with the more complete entry if contiguous
                    deduped[-1] = entry
                    continue

            deduped.append(entry)

        return deduped

"""ASS/SSA -> SRT conversion engine.

Why
---
The plugin always writes SRT for the subtitles it produces, but a lot of media
only ships ASS/SSA subtitles (external sidecars or text tracks muxed into the
container).  Several players - notably some Android TV builds - cannot render
ASS styling at all, so those viewers see no usable subtitles.  Converting the
ASS dialogue lines to a plain SRT sidecar gives such players a compatible file.

What is kept
------------
* timing (ASS ``h:mm:ss.cc`` -> SRT ``HH:MM:SS,mmm``) and cue order;
* every readable dialogue line, including multi-line cues (``\\N`` / ``\\n``)
  and hard spaces (``\\h``);
* nothing else: ASS override blocks (styling, positioning, karaoke, vector
  drawings, ``Comment`` lines) are dropped because SRT cannot express them.
  ffmpeg's own ASS->SRT conversion is intentionally *not* used here: it keeps
  leftover tags such as ``{\\an8}``, drawing payloads and ``<font>`` wrappers,
  which some players then display literally.

Standard library only, so the engine can be unit-tested (and reused by the
standalone tooling) without MoviePilot or ffmpeg.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any, List, Optional, Sequence, Tuple

from .srt_engine import read_text_file

#: Subtitle codecs ffprobe reports for text-based ASS/SSA streams.
ASS_CODECS = frozenset({"ass", "ssa"})

#: File extensions handled as ASS/SSA sidecars.
ASS_EXTENSIONS: Tuple[str, ...] = (".ass", ".ssa")

#: ``h:mm:ss.cc`` (ASS/Script) timestamps.  The fraction is usually
#: centiseconds, but some tools write milliseconds; both are accepted.
_TIMESTAMP_RE = re.compile(
    r"^\s*(?P<hours>\d+):(?P<minutes>\d{1,2}):(?P<seconds>\d{1,2})"
    r"[.:](?P<fraction>\d{1,3})\s*$"
)

#: ASS override blocks: ``{\an8}``, ``{\i1}``, ``{\pos(1,2)}`` ...
_OVERRIDE_BLOCK_RE = re.compile(r"\{([^}]*)\}")

#: Drawing mode switch inside an override block (``\p1`` .. ``\p9``, ``\p0``).
_DRAWING_TAG_RE = re.compile(r"\\p(\d+)")

#: Invisible characters Aegisub inserts for line breaking / script control.
_ZERO_WIDTH_CHARS: Tuple[str, ...] = ("\u200b", "\u200c", "\u200d", "\u200e", "\u200f", "\ufeff", "\u00ad")

#: Sidecar name tokens that are flags, not language tags.
_SIDECAR_METADATA_TOKENS = frozenset(
    {"default", "forced", "foreign", "sdh", "cc", "hi", "机翻"}
)

#: Language tags as they usually appear in sidecar file names (``en``, ``eng``,
#: ``zh-cn`` ...).  Chinese word tags are handled separately below.
_LANGUAGE_TOKEN_RE = re.compile(r"^[a-z]{2,3}(?:-[a-z0-9]{2,8})?$")

#: Chinese language words that are not ISO codes but still tag the language.
_CHINESE_LANGUAGE_WORDS = frozenset({"简体", "繁体", "中文"})

#: Event fields used when a file has no usable ``Format:`` line.
_DEFAULT_EVENT_FORMAT: Tuple[str, ...] = (
    "layer",
    "start",
    "end",
    "style",
    "name",
    "marginl",
    "marginr",
    "marginv",
    "effect",
    "text",
)


class AssError(Exception):
    """Raised when an ASS/SSA file cannot be converted."""


@dataclass(frozen=True)
class AssCue:
    """One converted subtitle cue (start/end in milliseconds)."""

    start_ms: int
    end_ms: int
    text: str


@dataclass(frozen=True)
class AssEvent:
    """One ``Dialogue:`` event as found in the file.

    ``raw_line`` is kept verbatim so a subset of events (e.g. only the drawing
    events) can be rendered by writing a filtered ASS file.  ``has_drawing`` is
    set when the event switches ASS drawing mode (``\\p1`` ... ``\\p9``).
    """

    start_ms: int
    end_ms: int
    text: str
    raw_line: str
    has_drawing: bool = False


@dataclass
class AssDocument:
    """Parsed ASS/SSA file: header, event format line and events."""

    header: str = ""
    format_line: str = ""
    events: List[AssEvent] = field(default_factory=list)


@dataclass(frozen=True)
class AssSidecar:
    """An external ASS/SSA sidecar file and the SRT target next to it.

    ``language`` is the raw language token found in the file name (``eng``,
    ``chs`` ...), ``""`` when the name carries none.  ``forced`` marks
    ``*.forced.*`` sidecars: they are converted for playback but must never be
    mistaken for a complete subtitle source.
    """

    source: str
    target: str
    language: str = ""
    forced: bool = False


@dataclass(frozen=True)
class EmbeddedAssStream:
    """An ASS/SSA subtitle stream found in ffprobe metadata.

    ``index`` is the ffmpeg subtitle stream index (``-map 0:s:<index>``), i.e.
    the position among **all** subtitle streams, including image-based ones.
    """

    index: int
    language: str
    title: str
    is_default: bool = False
    is_forced: bool = False


# ---------------------------------------------------------------------------
# Timestamps
# ---------------------------------------------------------------------------


def _parse_timestamp(value: str) -> Optional[int]:
    """Parse an ASS timestamp into milliseconds, ``None`` when malformed."""
    if not isinstance(value, str):
        return None
    match = _TIMESTAMP_RE.match(value)
    if not match:
        return None
    fraction = match.group("fraction")
    if len(fraction) == 1:
        millis = int(fraction) * 100
    elif len(fraction) == 2:
        millis = int(fraction) * 10
    else:
        millis = int(fraction[:3])
    try:
        total_seconds = (
            int(match.group("hours")) * 3600
            + int(match.group("minutes")) * 60
            + int(match.group("seconds"))
        )
    except (TypeError, ValueError):  # pragma: no cover - regex guarantees digits
        return None
    return total_seconds * 1000 + millis


def format_timestamp(milliseconds: int) -> str:
    """Format milliseconds as the SRT ``HH:MM:SS,mmm`` timestamp."""
    try:
        total = max(0, int(milliseconds))
    except (TypeError, ValueError):  # pragma: no cover - defensive
        total = 0
    hours, remainder = divmod(total, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    seconds, millis = divmod(remainder, 1_000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


# ---------------------------------------------------------------------------
# Text cleanup
# ---------------------------------------------------------------------------


def clean_ass_text(raw: str) -> str:
    """Turn one ASS dialogue text into plain SRT cue text.

    Override blocks are removed, ``\\N`` / ``\\n`` become line breaks, ``\\h``
    becomes a space and vector-drawing payloads (``{\\p1}m 0 0 ...``) are
    discarded entirely.  Empty lines are dropped.
    """
    if not raw:
        return ""
    pieces: List[str] = []
    drawing = False
    position = 0
    for match in _OVERRIDE_BLOCK_RE.finditer(raw):
        if not drawing:
            pieces.append(raw[position:match.start()])
        for tag in _DRAWING_TAG_RE.finditer(match.group(1)):
            drawing = int(tag.group(1)) > 0
        position = match.end()
    if not drawing:
        pieces.append(raw[position:])

    text = "".join(pieces)
    text = text.replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ")
    for char in _ZERO_WIDTH_CHARS:
        text = text.replace(char, "")
    lines = [line.strip() for line in text.split("\n")]
    return "\n".join(line for line in lines if line)


# ---------------------------------------------------------------------------
# ASS/SSA parsing
# ---------------------------------------------------------------------------


def _event_field_indexes(fields: Sequence[str], field_count: int) -> Tuple[int, int, int]:
    """Return the ``(start, end, text)`` indexes of an event ``Format`` line."""
    try:
        return fields.index("start"), fields.index("end"), fields.index("text")
    except ValueError:
        # Unknown format: fall back to the layout shared by ASS v4+ and SSA v4
        # (``Marked/Layer, Start, End, ..., Text``).
        start = 1 if field_count > 1 else 0
        end = 2 if field_count > 2 else 0
        return start, end, field_count - 1


def _has_drawing(raw_text: str) -> bool:
    """Return ``True`` when an event contains ASS drawing commands (``\\p1``)."""
    for match in _OVERRIDE_BLOCK_RE.finditer(raw_text or ""):
        if _DRAWING_TAG_RE.search(match.group(1)):
            return True
    return False


def parse_ass_document(text: str) -> AssDocument:
    """Parse ASS/SSA text into header + events, covering drawing events too."""
    document = AssDocument()
    if not text:
        return document
    if text.startswith("\ufeff"):
        text = text[1:]
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")

    header_lines: List[str] = []
    in_events = False
    fields: Optional[List[str]] = None

    for raw_line in normalized.split("\n"):
        line = raw_line.strip()
        if line.startswith("[") and line.endswith("]"):
            section_name = line[1:-1].strip().lower()
            if section_name == "events" and not in_events:
                document.header = "\n".join(header_lines).strip("\n")
            in_events = section_name == "events"
            fields = None
            if not in_events:
                header_lines.append(raw_line)
            continue
        if not in_events:
            if raw_line or header_lines:
                header_lines.append(raw_line)
            continue
        if not line:
            continue

        lowered = line.lower()
        if lowered.startswith("format:"):
            document.format_line = raw_line
            declared = line.split(":", 1)[1]
            fields = [part.strip().lower() for part in declared.split(",")]
            continue
        if not lowered.startswith("dialogue:"):
            # ``Comment:``/``Picture:``/``Sound:``/unknown lines are ignored.
            continue

        payload = line.split(":", 1)[1].strip()
        if not payload:
            continue
        event_format = fields or list(_DEFAULT_EVENT_FORMAT)
        parts = [part.strip() for part in payload.split(",", len(event_format) - 1)]
        if len(parts) < len(event_format):
            parts.extend([""] * (len(event_format) - len(parts)))
        start_index, end_index, text_index = _event_field_indexes(event_format, len(parts))

        start_ms = _parse_timestamp(parts[start_index])
        end_ms = _parse_timestamp(parts[end_index])
        if start_ms is None or end_ms is None or end_ms <= start_ms:
            continue

        raw_text = parts[text_index]
        document.events.append(
            AssEvent(
                start_ms=start_ms,
                end_ms=end_ms,
                text=clean_ass_text(raw_text),
                raw_line=raw_line.rstrip("\r\n"),
                has_drawing=_has_drawing(raw_text),
            )
        )

    if not document.header and not in_events:
        document.header = "\n".join(header_lines).strip("\n")
    return document


def parse_ass(text: str) -> List[AssCue]:
    """Parse ASS/SSA text into text cues, following the file's own event format."""
    cues = [
        AssCue(start_ms=event.start_ms, end_ms=event.end_ms, text=event.text)
        for event in parse_ass_document(text).events
        if event.text
    ]
    # ASS events are usually ordered already; sorting keeps SRT players happy
    # with the rare out-of-order file.
    cues.sort(key=lambda cue: (cue.start_ms, cue.end_ms))
    return cues


def compose_srt(cues: Sequence[AssCue]) -> str:
    """Serialize cues as SRT text (``\n`` line endings, trailing newline)."""
    blocks: List[str] = []
    for index, cue in enumerate(cues, start=1):
        blocks.append(
            f"{index}\n"
            f"{format_timestamp(cue.start_ms)} --> {format_timestamp(cue.end_ms)}\n"
            f"{cue.text}"
        )
    if not blocks:
        return ""
    return "\n\n".join(blocks) + "\n"


def convert_ass_text(text: str) -> str:
    """Convert ASS/SSA text to SRT text."""
    return compose_srt(parse_ass(text))


def convert_ass_file(source_path: str, target_path: str) -> int:
    """Convert an ASS/SSA file to SRT; return the number of written cues.

    The target is written atomically (temporary file + ``os.replace``) so a
    crash never leaves a truncated SRT behind.  Raises :class:`AssError` when
    no readable cue could be parsed.
    """
    cues = parse_ass(read_text_file(source_path))
    if not cues:
        raise AssError(f"未从 ASS/SSA 字幕中解析到有效字幕：{source_path}")
    payload = compose_srt(cues)
    temporary_path = f"{target_path}.tmp"
    try:
        with open(temporary_path, "w", encoding="utf-8", newline="") as fh:
            fh.write(payload)
        os.replace(temporary_path, target_path)
    except Exception:
        try:
            os.remove(temporary_path)
        except OSError:
            pass
        raise
    return len(cues)


# ---------------------------------------------------------------------------
# Discovery helpers
# ---------------------------------------------------------------------------


def find_external_ass_subtitles(video_file: str) -> List[AssSidecar]:
    """Find ASS/SSA sidecar subtitles belonging to *video_file*.

    Only files whose name is the video stem or ``<stem>.<props>.<ass|ssa>`` are
    considered.  The conversion target keeps the very same name and only swaps
    the extension, so release tags such as ``.chs`` / ``.eng`` / ``.forced``
    stay intact and the SRT sits next to the file the player expects.
    """
    directory, filename = os.path.split(video_file)
    stem, _extension = os.path.splitext(filename)
    if not stem:
        return []
    base_dir = directory or "."
    try:
        entries = sorted(os.listdir(base_dir))
    except OSError:
        return []

    prefix = stem + "."
    sidecars: List[AssSidecar] = []
    for name in entries:
        name_stem, extension = os.path.splitext(name)
        if extension.lower() not in ASS_EXTENSIONS:
            continue
        if name_stem == stem:
            props = ""
        elif name_stem.startswith(prefix):
            props = name_stem[len(prefix):]
        else:
            continue
        if not props and name_stem != stem:
            # ``Movie..ass``: an empty props segment is not a real sidecar tag.
            continue
        tokens = [part.strip().lower() for part in props.split(".") if part.strip()]
        if "机翻" in tokens:
            # Defensive: never touch files that look like the plugin's output.
            continue
        source = os.path.join(base_dir, name)
        if not os.path.isfile(source):
            continue
        sidecars.append(
            AssSidecar(
                source=source,
                target=os.path.join(base_dir, name_stem + ".srt"),
                language=_sidecar_language(tokens),
                forced="forced" in tokens,
            )
        )
    return sidecars


def _sidecar_language(tokens: Sequence[str]) -> str:
    """Extract the language token from sidecar name props (``["eng"]`` -> ``eng``).

    Metadata flags (``forced``/``sdh`` ...) and non-language tokens such as
    ``2160p`` are skipped; Chinese word tags (``简体`` ...) are returned as-is.
    """
    for token in reversed(tokens):
        if token in _SIDECAR_METADATA_TOKENS:
            continue
        if token in _CHINESE_LANGUAGE_WORDS or _LANGUAGE_TOKEN_RE.match(token):
            return token
    return ""


def find_embedded_ass_streams(video_meta: Any) -> List[EmbeddedAssStream]:
    """Return text ASS/SSA subtitle streams from ffprobe metadata.

    Image-based streams are skipped; forced streams are returned with
    ``is_forced`` set (they are still worth converting for playback, but the
    caller must not treat them as a complete subtitle source).  ``index``
    counts *all* subtitle streams (image and text) so it can be passed straight
    to ``ffmpeg -map 0:s:<index>``.  Non-forced default streams come first so
    that the default untagged track wins the ``<video>.srt`` name.
    """
    if not isinstance(video_meta, dict):
        return []
    streams = video_meta.get("streams") or []
    if not isinstance(streams, (list, tuple)):
        return []

    subtitle_index = 0
    found: List[EmbeddedAssStream] = []
    for stream in streams:
        if not isinstance(stream, dict):
            continue
        if stream.get("codec_type") != "subtitle":
            continue
        index = subtitle_index
        subtitle_index += 1
        if "width" in stream:
            continue
        codec = str(stream.get("codec_name") or "").strip().lower()
        if codec not in ASS_CODECS:
            continue
        disposition = stream.get("disposition")
        if not isinstance(disposition, dict):
            disposition = {}
        tags = stream.get("tags")
        if not isinstance(tags, dict):
            tags = {}
        language = tags.get("language")
        title = tags.get("title")
        found.append(
            EmbeddedAssStream(
                index=index,
                language=language if isinstance(language, str) else "",
                title=title if isinstance(title, str) else "",
                is_default=bool(disposition.get("default")),
                is_forced=bool(disposition.get("forced")),
            )
        )

    # Non-forced tracks first (default before others), forced tracks last: the
    # full dialog track should win a plain ``<video>.srt`` name.
    found.sort(
        key=lambda item: (
            1 if item.is_forced else 0,
            0 if item.is_default else 1,
            item.index,
        )
    )
    return found


__all__ = [
    "ASS_CODECS",
    "ASS_EXTENSIONS",
    "AssCue",
    "AssDocument",
    "AssError",
    "AssEvent",
    "AssSidecar",
    "EmbeddedAssStream",
    "clean_ass_text",
    "compose_srt",
    "convert_ass_file",
    "convert_ass_text",
    "find_embedded_ass_streams",
    "find_external_ass_subtitles",
    "format_timestamp",
    "parse_ass",
    "parse_ass_document",
]

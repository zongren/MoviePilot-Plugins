"""视频元数据探测与展示格式化（纯标准库）。

通过 ``ffprobe`` 读取容器、视频/音频/字幕流信息，供任务校验、编码方案选择与
前端展示使用。本模块不执行转码，也不依赖 MoviePilot。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# 可安全复制到 MP4 的音频编码；其余在 MP4 目标下需要转码
MP4_SAFE_AUDIO_CODECS = frozenset({"aac", "ac3", "eac3", "mp3", "alac"})

# 可安全复制到 MP4 的视频编码；复制视频流时用于提示容器兼容性
MP4_SAFE_VIDEO_CODECS = frozenset({"h264", "hevc", "av1", "mpeg4", "mjpeg"})

TEXT_SUBTITLE_CODECS = frozenset(
    {"subrip", "srt", "ass", "ssa", "mov_text", "webvtt", "text", "ttml", "vtt"}
)
BITMAP_SUBTITLE_CODECS = frozenset(
    {"hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub", "pgssub"}
)


def format_size(value: Any) -> str:
    try:
        size = float(value)
    except (TypeError, ValueError):
        return "-"
    if size <= 0:
        return "-"
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    unit = 0
    while size >= 1024 and unit < len(units) - 1:
        size /= 1024
        unit += 1
    return f"{size:.1f} {units[unit]}" if unit else f"{int(size)} B"


def format_duration(value: Any) -> str:
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return "-"
    if seconds <= 0:
        return "-"
    total = int(round(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_bitrate(value: Any) -> str:
    try:
        bitrate = float(value)
    except (TypeError, ValueError):
        return "-"
    if bitrate <= 0:
        return "-"
    if bitrate >= 1_000_000:
        return f"{bitrate / 1_000_000:.1f} Mbps"
    return f"{bitrate / 1000:.0f} kbps"


def _fps_fraction(text: Any) -> Optional[Fraction]:
    raw = str(text or "").strip()
    if not raw or raw in {"0/0", "N/A"}:
        return None
    try:
        if "/" in raw:
            numerator, denominator = raw.split("/", 1)
            fraction = Fraction(int(numerator), int(denominator))
        else:
            fraction = Fraction(raw)
    except (ValueError, ZeroDivisionError, TypeError):
        return None
    if fraction <= 0 or fraction > 240:
        return None
    return fraction


def fps_text(fraction: Optional[Fraction]) -> str:
    if not fraction:
        return "-"
    if fraction.denominator == 1:
        return str(fraction.numerator)
    value = float(fraction)
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text or "-"


def bit_depth_from_pix_fmt(pix_fmt: Any) -> int:
    """从像素格式推断位深；无法识别时按 8-bit 处理。"""
    text = str(pix_fmt or "").lower()
    if not text:
        return 8
    if any(token in text for token in ("p016", "p216")):
        return 16
    if any(token in text for token in ("p010", "p210")):
        return 10
    match = re.search(r"(?:yuv|gbr|gray|ya|yuva)[a-z0-9]*?p?(\d{2})(?:le|be)?$", text)
    if match:
        try:
            depth = int(match.group(1))
            if depth in {9, 10, 12, 16}:
                return depth
        except ValueError:
            pass
    match = re.search(r"(\d{2})(?:le|be)$", text)
    if match:
        try:
            depth = int(match.group(1))
            if depth in {9, 10, 12, 16}:
                return depth
        except ValueError:
            pass
    if any(token in text for token in ("10le", "10be", "12le", "12be")):
        return 10
    return 8


def is_text_subtitle(codec: Any) -> bool:
    return str(codec or "").lower() in TEXT_SUBTITLE_CODECS


def is_bitmap_subtitle(codec: Any) -> bool:
    return str(codec or "").lower() in BITMAP_SUBTITLE_CODECS


def _float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if result == result else default


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _tags(stream: Dict[str, Any]) -> Dict[str, str]:
    tags = stream.get("tags")
    return tags if isinstance(tags, dict) else {}


def _side_data(stream: Dict[str, Any]) -> List[Dict[str, Any]]:
    items = stream.get("side_data_list")
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def _rotation(stream: Dict[str, Any]) -> int:
    tags = _tags(stream)
    if "rotate" in tags:
        try:
            return int(float(tags["rotate"]))
        except (TypeError, ValueError):
            pass
    for item in _side_data(stream):
        if "rotation" in item:
            try:
                return int(float(item["rotation"]))
            except (TypeError, ValueError):
                pass
        if str(item.get("side_data_type", "")).lower() == "display matrix":
            try:
                return int(float(item.get("rotation", 0)))
            except (TypeError, ValueError):
                pass
    return 0


def _is_dolby_vision(stream: Dict[str, Any]) -> bool:
    if str(stream.get("codec_tag_string", "")).lower() in {"dvh1", "dvhe", "dvav", "dva1"}:
        return True
    for item in _side_data(stream):
        text = f"{item.get('side_data_type', '')} {item.get('dv_profile', '')}".lower()
        if "dovi" in text or "dolby vision" in text or "dv_profile" in text:
            return True
    return False


@dataclass
class VideoStream:
    index: int = 0
    codec: str = ""
    profile: str = ""
    width: int = 0
    height: int = 0
    pix_fmt: str = ""
    bit_depth: int = 8
    fps: Optional[float] = None
    fps_text: str = "-"
    bit_rate: int = 0
    color_transfer: str = ""
    color_primaries: str = ""
    color_space: str = ""
    hdr: bool = False
    dolby_vision: bool = False
    rotation: int = 0

    @property
    def resolution(self) -> str:
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return "-"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "codec": self.codec,
            "profile": self.profile,
            "width": self.width,
            "height": self.height,
            "resolution": self.resolution,
            "pix_fmt": self.pix_fmt,
            "bit_depth": self.bit_depth,
            "fps": self.fps,
            "fps_text": self.fps_text,
            "bit_rate": self.bit_rate,
            "bit_rate_text": format_bitrate(self.bit_rate),
            "color_transfer": self.color_transfer,
            "color_primaries": self.color_primaries,
            "color_space": self.color_space,
            "hdr": self.hdr,
            "dolby_vision": self.dolby_vision,
            "rotation": self.rotation,
        }


@dataclass
class AudioStream:
    index: int = 0
    codec: str = ""
    channels: int = 0
    channel_layout: str = ""
    language: str = ""
    title: str = ""
    bit_rate: int = 0

    @property
    def label(self) -> str:
        parts = [self.codec or "audio"]
        if self.channels:
            parts.append(f"{self.channels}ch")
        if self.language:
            parts.append(self.language)
        if self.title:
            parts.append(self.title)
        return " / ".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "codec": self.codec,
            "channels": self.channels,
            "channel_layout": self.channel_layout,
            "language": self.language,
            "title": self.title,
            "bit_rate": self.bit_rate,
            "label": self.label,
        }


@dataclass
class SubtitleStream:
    index: int = 0
    codec: str = ""
    language: str = ""
    title: str = ""
    text_based: bool = False

    @property
    def label(self) -> str:
        parts = [self.codec or "subtitle"]
        if self.language:
            parts.append(self.language)
        if self.title:
            parts.append(self.title)
        return " / ".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "index": self.index,
            "codec": self.codec,
            "language": self.language,
            "title": self.title,
            "text_based": self.text_based,
            "bitmap": not self.text_based,
            "label": self.label,
        }


@dataclass
class MediaInfo:
    path: str
    container: str = "unknown"
    format_name: str = ""
    duration: float = 0.0
    size: int = 0
    bit_rate: int = 0
    video: Optional[VideoStream] = None
    audio: List[AudioStream] = field(default_factory=list)
    subtitles: List[SubtitleStream] = field(default_factory=list)
    attachments: int = 0
    chapters: int = 0
    warnings: List[str] = field(default_factory=list)

    # 便捷属性 -----------------------------------------------------------
    @property
    def name(self) -> str:
        return os.path.basename(self.path)

    @property
    def hdr(self) -> bool:
        return bool(self.video and self.video.hdr)

    @property
    def dolby_vision(self) -> bool:
        return bool(self.video and self.video.dolby_vision)

    @property
    def bit_depth(self) -> int:
        return self.video.bit_depth if self.video else 8

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "name": self.name,
            "container": self.container,
            "format_name": self.format_name,
            "duration": round(self.duration, 3),
            "duration_text": format_duration(self.duration),
            "size": self.size,
            "size_text": format_size(self.size),
            "bit_rate": self.bit_rate,
            "bit_rate_text": format_bitrate(self.bit_rate),
            "video": self.video.to_dict() if self.video else None,
            "audio": [item.to_dict() for item in self.audio],
            "subtitles": [item.to_dict() for item in self.subtitles],
            "attachments": self.attachments,
            "chapters": self.chapters,
            "hdr": self.hdr,
            "dolby_vision": self.dolby_vision,
            "bit_depth": self.bit_depth,
            "warnings": list(self.warnings),
        }


def _container_from_format(format_name: str, path: str) -> str:
    text = str(format_name or "").lower()
    if "matroska" in text or "webm" in text:
        return "mkv"
    if "mp4" in text or "mov" in text or "3gp" in text or "m4a" in text:
        return "mp4"
    suffix = Path(path).suffix.lower().lstrip(".")
    if suffix in {"mkv", "webm"}:
        return "mkv"
    if suffix in {"mp4", "m4v", "mov"}:
        return "mp4"
    return suffix or "unknown"


@dataclass
class MediaSummary:
    """媒体库扫描用的轻量媒体摘要（只包含筛选/列表展示需要的字段）。"""

    path: str = ""
    width: int = 0
    height: int = 0
    codec: str = ""
    fps: Optional[float] = None
    fps_text: str = "-"
    bit_rate: int = 0        # 整体码率：优先 format.bit_rate，缺失时回退视频流 bit_rate
    video_bit_rate: int = 0  # 视频流 bit_rate（可能为 0）
    size: int = 0
    duration: float = 0.0
    bit_depth: int = 8
    hdr: bool = False
    container: str = ""

    @property
    def resolution(self) -> str:
        if self.width and self.height:
            return f"{self.width}x{self.height}"
        return "-"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "path": self.path,
            "width": self.width,
            "height": self.height,
            "resolution": self.resolution,
            "codec": self.codec,
            "fps": self.fps,
            "fps_text": self.fps_text,
            "bit_rate": self.bit_rate,
            "video_bit_rate": self.video_bit_rate,
            "size": self.size,
            "duration": round(self.duration, 3),
            "bit_depth": self.bit_depth,
            "hdr": self.hdr,
            "container": self.container,
        }


# 轻量 ffprobe 汇总探测只请求筛选需要的字段，避免 -show_streams/-show_chapters 的开销
SUMMARY_SHOW_ENTRIES = (
    "format=duration,size,bit_rate,format_name:"
    "stream=index,codec_type,codec_name,width,height,pix_fmt,avg_frame_rate,"
    "r_frame_rate,bit_rate,color_transfer,color_primaries"
)


def build_summary_command(ffprobe_path: str, path: str) -> List[str]:
    """构造轻量 ffprobe 摘要探测命令（``--`` 防止文件名以 ``-`` 开头）。"""
    return [
        ffprobe_path or "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_entries",
        SUMMARY_SHOW_ENTRIES,
        "--",
        str(path),
    ]


def parse_summary_json(payload: Dict[str, Any], path: str = "") -> MediaSummary:
    """把轻量 ffprobe JSON 转成 :class:`MediaSummary`（便于单元测试）。"""
    if not isinstance(payload, dict):
        raise ValueError("ffprobe 返回数据格式无效")
    streams = payload.get("streams")
    streams = streams if isinstance(streams, list) else []
    format_info = payload.get("format")
    format_info = format_info if isinstance(format_info, dict) else {}

    video_stream = next(
        (item for item in streams if item.get("codec_type") == "video"), None
    )
    if not video_stream:
        raise ValueError("文件中未找到视频流")

    fps_fraction = _fps_fraction(video_stream.get("avg_frame_rate")) or _fps_fraction(
        video_stream.get("r_frame_rate")
    )
    pix_fmt = str(video_stream.get("pix_fmt") or "")
    transfer = str(video_stream.get("color_transfer") or "").lower()
    primaries = str(video_stream.get("color_primaries") or "").lower()

    video_bit_rate = _int(video_stream.get("bit_rate"))
    bit_rate = _int(format_info.get("bit_rate"))
    if bit_rate <= 0:
        bit_rate = video_bit_rate

    size = _int(format_info.get("size"))
    if size <= 0 and path:
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0

    duration = _float(format_info.get("duration"))
    if duration <= 0:
        duration = _float(video_stream.get("duration"))

    return MediaSummary(
        path=path,
        width=_int(video_stream.get("width")),
        height=_int(video_stream.get("height")),
        codec=str(video_stream.get("codec_name") or ""),
        fps=float(fps_fraction) if fps_fraction else None,
        fps_text=fps_text(fps_fraction),
        bit_rate=bit_rate,
        video_bit_rate=video_bit_rate,
        size=size,
        duration=duration,
        bit_depth=bit_depth_from_pix_fmt(pix_fmt),
        hdr=transfer in {"smpte2084", "arib-std-b67"} or primaries == "bt2020",
        container=_container_from_format(str(format_info.get("format_name") or ""), path),
    )


def probe_summary(
    ffprobe_path: str,
    path: str,
    timeout: float = 20.0,
    log: Any = None,
) -> Tuple[Optional[MediaSummary], str]:
    """调用 ffprobe 读取轻量媒体摘要；返回 ``(summary, error)``。"""
    source = Path(str(path)).expanduser()
    if not source.is_file():
        return None, f"文件不存在：{source}"
    command = build_summary_command(ffprobe_path, str(source))
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            text=True,
            errors="replace",
        )
    except FileNotFoundError:
        return None, f"未找到 ffprobe：{ffprobe_path}"
    except subprocess.TimeoutExpired:
        return None, f"ffprobe 超时（{timeout:.0f} 秒）：{source}"
    except OSError as err:
        return None, f"执行 ffprobe 失败：{err}"
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        detail = message[-1] if message else f"退出码 {result.returncode}"
        return None, f"读取媒体信息失败：{detail}"
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as err:
        return None, f"解析 ffprobe 输出失败：{err}"
    try:
        return parse_summary_json(payload, str(source)), ""
    except ValueError as err:
        return None, str(err)


def parse_ffprobe_json(payload: Dict[str, Any], path: str = "") -> MediaInfo:
    """把 ffprobe JSON 转成 :class:`MediaInfo`（便于单元测试）。"""
    if not isinstance(payload, dict):
        raise ValueError("ffprobe 返回数据格式无效")
    streams = payload.get("streams")
    streams = streams if isinstance(streams, list) else []
    format_info = payload.get("format")
    format_info = format_info if isinstance(format_info, dict) else {}

    video_stream = next(
        (item for item in streams if item.get("codec_type") == "video"), None
    )
    if not video_stream:
        raise ValueError("文件中未找到视频流")

    fps_fraction = _fps_fraction(video_stream.get("avg_frame_rate")) or _fps_fraction(
        video_stream.get("r_frame_rate")
    )
    pix_fmt = str(video_stream.get("pix_fmt") or "")
    transfer = str(video_stream.get("color_transfer") or "").lower()
    primaries = str(video_stream.get("color_primaries") or "").lower()
    color_space = str(video_stream.get("color_space") or "").lower()
    video = VideoStream(
        index=_int(video_stream.get("index")),
        codec=str(video_stream.get("codec_name") or ""),
        profile=str(video_stream.get("profile") or ""),
        width=_int(video_stream.get("width")),
        height=_int(video_stream.get("height")),
        pix_fmt=pix_fmt,
        bit_depth=bit_depth_from_pix_fmt(pix_fmt),
        fps=float(fps_fraction) if fps_fraction else None,
        fps_text=fps_text(fps_fraction),
        bit_rate=_int(video_stream.get("bit_rate")),
        color_transfer=transfer,
        color_primaries=primaries,
        color_space=color_space,
        hdr=transfer in {"smpte2084", "arib-std-b67"} or primaries == "bt2020",
        dolby_vision=_is_dolby_vision(video_stream),
        rotation=_rotation(video_stream),
    )

    audio: List[AudioStream] = []
    subtitles: List[SubtitleStream] = []
    attachments = 0
    for item in streams:
        codec_type = item.get("codec_type")
        tags = _tags(item)
        if codec_type == "audio":
            audio.append(
                AudioStream(
                    index=_int(item.get("index")),
                    codec=str(item.get("codec_name") or ""),
                    channels=_int(item.get("channels")),
                    channel_layout=str(item.get("channel_layout") or ""),
                    language=str(tags.get("language") or ""),
                    title=str(tags.get("title") or ""),
                    bit_rate=_int(item.get("bit_rate")),
                )
            )
        elif codec_type == "subtitle":
            codec = str(item.get("codec_name") or "")
            subtitles.append(
                SubtitleStream(
                    index=_int(item.get("index")),
                    codec=codec,
                    language=str(tags.get("language") or ""),
                    title=str(tags.get("title") or ""),
                    text_based=is_text_subtitle(codec),
                )
            )
        elif codec_type == "attachment":
            attachments += 1

    duration = _float(format_info.get("duration"))
    if duration <= 0:
        duration = _float(video_stream.get("duration"))
    size = _int(format_info.get("size"))
    if size <= 0 and path:
        try:
            size = os.path.getsize(path)
        except OSError:
            size = 0
    chapters = payload.get("chapters")
    chapter_count = len(chapters) if isinstance(chapters, list) else 0
    info = MediaInfo(
        path=path,
        container=_container_from_format(str(format_info.get("format_name") or ""), path),
        format_name=str(format_info.get("format_name") or ""),
        duration=duration,
        size=size,
        bit_rate=_int(format_info.get("bit_rate")),
        video=video,
        audio=audio,
        subtitles=subtitles,
        attachments=attachments,
        chapters=chapter_count,
    )
    if not audio:
        info.warnings.append("未检测到音频流，输出将不含音频")
    if duration <= 0:
        info.warnings.append("无法读取视频时长，进度可能无法准确显示")
    if video.dolby_vision:
        info.warnings.append("检测到 Dolby Vision，重新编码会丢失杜比视界动态元数据")
    if video.hdr:
        info.warnings.append(
            f"检测到 HDR（{video.color_transfer or 'HDR'}，{video.bit_depth}-bit）；"
            "保留 HDR 需要 10-bit 编码，NVENC 位数支持取决于显卡"
        )
    if sum(1 for item in streams if item.get("codec_type") == "video") > 1:
        info.warnings.append("检测到多条视频流，仅处理第一条")
    return info


def probe(
    ffprobe_path: str,
    path: str,
    timeout: float = 30.0,
    log: Any = None,
) -> Tuple[Optional[MediaInfo], str]:
    """调用 ffprobe 读取媒体信息；返回 ``(info, error)``。"""
    source = Path(str(path)).expanduser()
    if not source.is_file():
        return None, f"文件不存在：{source}"
    command = [
        ffprobe_path or "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        "-show_chapters",
        str(source),
    ]
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            text=True,
            errors="replace",
        )
    except FileNotFoundError:
        return None, f"未找到 ffprobe：{ffprobe_path}"
    except subprocess.TimeoutExpired:
        return None, f"ffprobe 超时（{timeout:.0f} 秒）：{source}"
    except OSError as err:
        return None, f"执行 ffprobe 失败：{err}"
    if result.returncode != 0:
        message = (result.stderr or "").strip().splitlines()
        detail = message[-1] if message else f"退出码 {result.returncode}"
        return None, f"读取媒体信息失败：{detail}"
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as err:
        return None, f"解析 ffprobe 输出失败：{err}"
    try:
        return parse_ffprobe_json(payload, str(source)), ""
    except ValueError as err:
        return None, str(err)

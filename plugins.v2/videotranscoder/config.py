"""VideoTranscoder 配置模型与路径工具（纯标准库，不依赖 MoviePilot）。

本模块只负责：

- 插件配置（``PluginConfig``）与单次任务参数（``JobOptions``）的解析/校验；
- 视频后缀、容器/编码/质量等枚举常量；
- 源文件与输出目录的安全校验（允许根目录、路径段边界、输出重名处理）。

具体的编码器选择、ffmpeg 参数与任务执行分别位于 :mod:`plan`、:mod:`hardware`
与 :mod:`transcoder`。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

# 与 MoviePilot / 常见媒体库一致的视频后缀
VIDEO_EXTENSIONS = frozenset(
    {
        "mp4", "mkv", "ts", "m2ts", "mts", "iso", "rmvb", "rm", "avi", "mov",
        "wmv", "flv", "webm", "mpg", "mpeg", "m4v", "3gp", "divx", "vob",
        "f4v", "asf", "ogm", "ogv", "tp", "trp", "mxf", "m2v", "mts",
    }
)

CONTAINERS = ("mkv", "mp4")
CODECS = ("h264", "hevc", "av1", "vp9")
# 视频处理方式：重新编码 / 直接复制源视频流（仅转码音频、字幕或换容器）
VIDEO_MODES = ("encode", "copy")
QUALITY_MODES = ("crf", "bitrate")
PRESETS = ("veryfast", "fast", "medium", "slow", "veryslow")
RESOLUTIONS = ("keep", "2160p", "1440p", "1080p", "720p", "480p", "custom")
# 目标分辨率采用「不放大」的等比适配框
RESOLUTION_BOXES = {
    "2160p": (3840, 2160),
    "1440p": (2560, 1440),
    "1080p": (1920, 1080),
    "720p": (1280, 720),
    "480p": (854, 480),
}
FPS_CHOICES = (
    "keep", "60", "59.94", "50", "30", "29.97", "25", "24", "23.976", "custom",
)
AUDIO_CODECS = ("copy", "aac", "ac3", "eac3", "opus", "flac")
SUBTITLE_MODES = ("copy", "drop")
PIXEL_FORMATS = ("auto", "8bit", "10bit")
HDR_MODES = ("keep", "tonemap")
AUDIO_STREAM_MODES = ("all", "first")
ACCELERATIONS = ("auto", "nvenc", "cpu")
HW_DECODES = ("auto", "cpu")
OUTPUT_MODES = ("sibling", "directory")

CODEC_LABELS = {
    "h264": "H.264 / AVC",
    "hevc": "H.265 / HEVC",
    "av1": "AV1",
    "vp9": "VP9",
}
QUALITY_DEFAULTS = {"h264": 21, "hevc": 23, "av1": 30, "vp9": 32}
QUALITY_LIMITS = {"h264": (0, 51), "hevc": (0, 51), "av1": (0, 63), "vp9": (0, 63)}
BITRATE_LIMITS = (100, 100000)
AUDIO_BITRATE_LIMITS = (32, 640)
CUSTOM_WIDTH_LIMITS = (320, 7680)
MAX_PATH_ITEMS = 200
# 单次批量转码/解析的最大文件数；选择文件夹时会递归展开后再按此上限截断
MAX_BATCH_JOBS = 200

# 媒体库扫描（scan）相关常量
SCAN_RESOLUTIONS = ("any", "480p", "720p", "1080p", "1440p", "2160p")
SCAN_CODECS = ("h264", "hevc", "av1", "vp9", "other")
SCAN_MAX_FILES = 20000        # 单次扫描最多探测的文件数
SCAN_MAX_RESULTS = 2000       # 单次扫描最多返回的匹配数（达到后提前结束扫描）
SCAN_WORKERS = 4              # ffprobe 并发数
SCAN_PROBE_TIMEOUT = 20.0     # 单个文件 ffprobe 超时秒数

# 帧率的精确分数表示，避免 23.976 被舍入成 23.98
FPS_FRACTIONS = {
    "60": "60",
    "59.94": "60000/1001",
    "50": "50",
    "30": "30",
    "29.97": "30000/1001",
    "25": "25",
    "24": "24",
    "23.976": "24000/1001",
}


# ---------------------------------------------------------------------------
# 解析辅助
# ---------------------------------------------------------------------------

def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in {"1", "true", "yes", "on", "开启", "是"}:
            return True
        if text in {"0", "false", "no", "off", "关闭", "否", ""}:
            return False
    return default


def _as_int(
    value: Any,
    default: int,
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
) -> int:
    try:
        result = int(float(value))
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result


def _as_choice(value: Any, choices: Iterable[str], default: str) -> str:
    text = str(value or "").strip().lower()
    return text if text in choices else default


def _as_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    return str(value).strip()


def _as_str_list(value: Any, default: Optional[List[str]] = None) -> List[str]:
    """把列表或逗号/换行分隔的字符串统一成去重后的字符串列表。"""
    if value is None:
        return list(default or [])
    if isinstance(value, str):
        raw = value.replace("\r", "\n").replace("\n", ",").split(",")
    elif isinstance(value, (list, tuple, set)):
        raw = []
        for item in value:
            if isinstance(item, str):
                raw.extend(item.replace("\r", "\n").replace("\n", ",").split(","))
            elif item is not None:
                raw.append(str(item))
    else:
        raw = [str(value)]
    result: List[str] = []
    for item in raw:
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return result


def normalize_path_list(value: Any, limit: int = MAX_PATH_ITEMS) -> List[str]:
    """把 API 传入的路径列表统一成去重、去空行的绝对/相对路径文本。"""
    if value is None:
        return []
    if isinstance(value, str):
        raw = value.replace("\r", "\n").split("\n")
    elif isinstance(value, (list, tuple, set)):
        raw = [str(item) for item in value]
    else:
        raw = [str(value)]
    result: List[str] = []
    for item in raw:
        text = str(item).strip().strip('"').strip("'")
        if text and text not in result:
            result.append(text)
        if len(result) >= limit:
            break
    return result


def parse_fps(value: Any) -> Optional[Fraction]:
    """解析 ``30`` / ``23.976`` / ``24000/1001`` 形式的帧率。"""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        if "/" in text:
            numerator, denominator = text.split("/", 1)
            fraction = Fraction(int(numerator.strip()), int(denominator.strip()))
        else:
            fraction = Fraction(text)
    except (ValueError, ZeroDivisionError, TypeError):
        return None
    if fraction <= 0 or fraction > 240:
        return None
    return fraction


def filter_expression_fps(value: Any) -> Optional[str]:
    """返回可直接用于 ffmpeg ``fps`` 滤镜的帧率表达式。"""
    text = str(value or "").strip()
    if not text:
        return None
    if text in FPS_FRACTIONS:
        return FPS_FRACTIONS[text]
    fraction = parse_fps(text)
    if not fraction:
        return None
    if fraction.denominator == 1:
        return str(fraction.numerator)
    return f"{fraction.numerator}/{fraction.denominator}"


def is_video_file(name: str) -> bool:
    text = str(name or "")
    index = text.rfind(".")
    if index < 0:
        return False
    return text[index + 1:].lower() in VIDEO_EXTENSIONS


def sanitize_suffix(value: Any) -> str:
    """移除路径分隔符与空字符，避免后缀改变输出目录。"""
    text = str(value or "").replace("\x00", "").replace("/", "").replace("\\", "")
    return text.strip()


# ---------------------------------------------------------------------------
# 单次任务参数
# ---------------------------------------------------------------------------

@dataclass
class JobOptions:
    """一次转码任务的输出参数，可由插件默认值 + 管理页覆盖组合而来。"""

    container: str = "mkv"
    codec: str = "hevc"
    video_mode: str = "encode"
    quality_mode: str = "crf"
    quality: int = 23
    preset: str = "medium"
    resolution: str = "keep"
    custom_width: int = 0
    fps: str = "keep"
    fps_custom: str = ""
    audio_codec: str = "copy"
    audio_bitrate: int = 192
    audio_streams: str = "all"
    subtitle_mode: str = "copy"
    pixel_format: str = "auto"
    hdr: str = "keep"
    acceleration: str = "auto"
    hw_decode: str = "auto"
    output_mode: str = "sibling"
    output_dir: str = ""
    filename_suffix: str = ".transcoded"
    remove_source: bool = False
    overwrite_existing: bool = False

    # ------------------------------------------------------------------
    # 构造
    # ------------------------------------------------------------------
    @classmethod
    def from_dict(
        cls,
        data: Optional[Dict[str, Any]],
        fallback: Optional["JobOptions"] = None,
    ) -> "JobOptions":
        data = data or {}
        base = fallback or cls()

        def pick(key: str) -> Any:
            return data[key] if key in data else getattr(base, key)

        raw_fps = _as_text(pick("fps")) or "keep"
        fps = raw_fps.lower()
        fps_custom = _as_text(pick("fps_custom"))
        if fps not in FPS_CHOICES:
            # 允许直接把 23.976 / 24000/1001 填到 fps 字段
            if parse_fps(raw_fps):
                fps_custom = raw_fps
                fps = "custom"
            else:
                fps = "keep"

        options = cls(
            container=_as_choice(pick("container"), CONTAINERS, base.container),
            codec=_as_choice(pick("codec"), CODECS, base.codec),
            video_mode=_as_choice(pick("video_mode"), VIDEO_MODES, base.video_mode),
            quality_mode=_as_choice(pick("quality_mode"), QUALITY_MODES, base.quality_mode),
            quality=_as_int(pick("quality"), base.quality),
            preset=_as_choice(pick("preset"), PRESETS, base.preset),
            resolution=_as_choice(pick("resolution"), RESOLUTIONS, base.resolution),
            custom_width=_as_int(pick("custom_width"), base.custom_width, 0, 10000),
            fps=fps,
            fps_custom=fps_custom,
            audio_codec=_as_choice(pick("audio_codec"), AUDIO_CODECS, base.audio_codec),
            audio_bitrate=_as_int(
                pick("audio_bitrate"), base.audio_bitrate, *AUDIO_BITRATE_LIMITS
            ),
            audio_streams=_as_choice(pick("audio_streams"), AUDIO_STREAM_MODES, base.audio_streams),
            subtitle_mode=_as_choice(pick("subtitle_mode"), SUBTITLE_MODES, base.subtitle_mode),
            pixel_format=_as_choice(pick("pixel_format"), PIXEL_FORMATS, base.pixel_format),
            hdr=_as_choice(pick("hdr"), HDR_MODES, base.hdr),
            acceleration=_as_choice(pick("acceleration"), ACCELERATIONS, base.acceleration),
            hw_decode=_as_choice(pick("hw_decode"), HW_DECODES, base.hw_decode),
            output_mode=_as_choice(pick("output_mode"), OUTPUT_MODES, base.output_mode),
            output_dir=_as_text(pick("output_dir")),
            filename_suffix=sanitize_suffix(pick("filename_suffix")),
            remove_source=_as_bool(pick("remove_source"), base.remove_source),
            overwrite_existing=_as_bool(pick("overwrite_existing"), base.overwrite_existing),
        )
        return options.normalized()

    def to_dict(self) -> Dict[str, Any]:
        return {item.name: getattr(self, item.name) for item in fields(self)}

    def merged(self, **overrides: Any) -> "JobOptions":
        data = self.to_dict()
        data.update(overrides)
        return JobOptions.from_dict(data, fallback=self)

    # ------------------------------------------------------------------
    # 归一化与校验
    # ------------------------------------------------------------------
    def normalized(self) -> "JobOptions":
        result = JobOptions(**self.to_dict())
        result.container = _as_choice(result.container, CONTAINERS, "mkv")
        result.codec = _as_choice(result.codec, CODECS, "hevc")
        result.video_mode = _as_choice(result.video_mode, VIDEO_MODES, "encode")
        result.quality_mode = _as_choice(result.quality_mode, QUALITY_MODES, "crf")
        result.preset = _as_choice(result.preset, PRESETS, "medium")
        result.resolution = _as_choice(result.resolution, RESOLUTIONS, "keep")
        result.custom_width = _as_int(result.custom_width, 0, 0, 10000)
        if result.custom_width:
            # 编码器普遍要求偶数尺寸
            result.custom_width = max(2, (result.custom_width // 2) * 2)
        result.fps = _as_choice(result.fps, FPS_CHOICES, "keep")
        result.fps_custom = _as_text(result.fps_custom)
        result.audio_codec = _as_choice(result.audio_codec, AUDIO_CODECS, "copy")
        result.audio_bitrate = _as_int(
            result.audio_bitrate, 192, *AUDIO_BITRATE_LIMITS
        )
        result.audio_streams = _as_choice(result.audio_streams, AUDIO_STREAM_MODES, "all")
        result.subtitle_mode = _as_choice(result.subtitle_mode, SUBTITLE_MODES, "copy")
        result.pixel_format = _as_choice(result.pixel_format, PIXEL_FORMATS, "auto")
        result.hdr = _as_choice(result.hdr, HDR_MODES, "keep")
        result.acceleration = _as_choice(result.acceleration, ACCELERATIONS, "auto")
        result.hw_decode = _as_choice(result.hw_decode, HW_DECODES, "auto")
        result.output_mode = _as_choice(result.output_mode, OUTPUT_MODES, "sibling")
        result.output_dir = _as_text(result.output_dir)
        result.filename_suffix = sanitize_suffix(result.filename_suffix)
        if result.quality_mode == "crf":
            minimum, maximum = QUALITY_LIMITS.get(result.codec, (0, 63))
            if not minimum <= result.quality <= maximum:
                default_quality = QUALITY_DEFAULTS.get(result.codec, 23)
                result.quality = (
                    default_quality if not minimum <= result.quality <= maximum else result.quality
                )
        else:
            result.quality = _as_int(result.quality, 4000, *BITRATE_LIMITS)
        if result.audio_codec == "opus":
            result.audio_bitrate = min(result.audio_bitrate, 512)
        return result

    def validate(self) -> List[str]:
        """返回阻断性问题列表；媒体相关的问题由 plan 进一步校验。"""
        errors: List[str] = []
        copy_video = self.video_mode == "copy"
        if not copy_video and self.container == "mp4" and self.codec == "vp9":
            errors.append("VP9 视频建议使用 MKV 容器（MP4 对 VP9 支持不完整）")
        if self.container == "mp4" and self.audio_codec == "flac":
            errors.append("FLAC 音频不支持 MP4 容器，请选择 AAC/AC3/EAC3 或改用 MKV")
        if self.quality_mode == "bitrate":
            if not BITRATE_LIMITS[0] <= self.quality <= BITRATE_LIMITS[1]:
                errors.append(f"平均码率需在 {BITRATE_LIMITS[0]}~{BITRATE_LIMITS[1]} kbps 之间")
        else:
            minimum, maximum = QUALITY_LIMITS.get(self.codec, (0, 63))
            if not minimum <= self.quality <= maximum:
                errors.append(f"{CODEC_LABELS.get(self.codec, self.codec)} 质量值需在 {minimum}~{maximum} 之间")
        if not copy_video and self.resolution == "custom":
            if not CUSTOM_WIDTH_LIMITS[0] <= self.custom_width <= CUSTOM_WIDTH_LIMITS[1]:
                errors.append(
                    f"自定义宽度需在 {CUSTOM_WIDTH_LIMITS[0]}~{CUSTOM_WIDTH_LIMITS[1]} 之间"
                )
        if not copy_video and self.fps == "custom":
            if not parse_fps(self.fps_custom):
                errors.append("自定义帧率无效，请填写 23.976 或 24000/1001 这样的值")
        if self.output_mode == "directory":
            if not self.output_dir:
                errors.append("输出到指定目录时必须填写输出目录")
            elif not os.path.isabs(self.output_dir):
                errors.append("输出目录必须是绝对路径")
        elif not self.filename_suffix and not self.remove_source:
            errors.append(
                "同目录输出时文件名后缀不能为空（会覆盖源文件）；"
                "如需原地替换源文件，请同时开启“成功后删除源文件”"
            )
        if not self.filename_suffix and self.output_mode == "directory" and not self.output_dir:
            errors.append("文件名后缀为空时必须指定不同的输出目录")
        if any(char in self.filename_suffix for char in ("/", "\\", "\x00")):
            errors.append("文件名后缀不能包含路径分隔符")
        return errors

    # ------------------------------------------------------------------
    # 派生属性
    # ------------------------------------------------------------------
    @property
    def target_fps(self) -> Optional[Fraction]:
        if self.fps == "keep":
            return None
        if self.fps == "custom":
            return parse_fps(self.fps_custom)
        return parse_fps(FPS_FRACTIONS.get(self.fps, self.fps))

    @property
    def target_box(self) -> Optional[Tuple[int, int]]:
        if self.resolution in RESOLUTION_BOXES:
            return RESOLUTION_BOXES[self.resolution]
        return None

    @property
    def frame_rate_filter(self) -> Optional[str]:
        if self.fps == "keep":
            return None
        if self.fps == "custom":
            return filter_expression_fps(self.fps_custom)
        return FPS_FRACTIONS.get(self.fps)


# ---------------------------------------------------------------------------
# 插件配置
# ---------------------------------------------------------------------------

@dataclass
class PluginConfig:
    """插件级默认配置与运行参数。"""

    # 基础
    enabled: bool = False
    notify: bool = True
    concurrency: int = 1

    # 工具
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    acceleration: str = "auto"
    hw_decode: str = "auto"

    # 默认转码参数
    default_container: str = "mkv"
    default_codec: str = "hevc"
    default_video_mode: str = "encode"
    default_quality_mode: str = "crf"
    default_quality: int = 23
    default_preset: str = "medium"
    default_resolution: str = "keep"
    default_custom_width: int = 0
    default_fps: str = "keep"
    default_audio_codec: str = "copy"
    default_audio_bitrate: int = 192
    default_audio_streams: str = "all"
    default_subtitle_mode: str = "copy"
    default_pixel_format: str = "auto"
    default_hdr: str = "keep"

    # 输出
    output_mode: str = "sibling"
    output_dir: str = ""
    filename_suffix: str = ".transcoded"
    remove_source: bool = False
    overwrite_existing: bool = False

    # 队列与安全
    keep_history: int = 100
    allowed_roots: List[str] = field(default_factory=lambda: ["/medias"])
    # 媒体库扫描的根目录；为空时自动读取 MoviePilot 媒体库目录
    scan_roots: List[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "PluginConfig":
        data = data or {}
        config = cls(
            enabled=_as_bool(data.get("enabled"), False),
            notify=_as_bool(data.get("notify"), True),
            concurrency=_as_int(data.get("concurrency"), 1, 1, 4),
            ffmpeg_path=_as_text(data.get("ffmpeg_path"), "ffmpeg") or "ffmpeg",
            ffprobe_path=_as_text(data.get("ffprobe_path"), "ffprobe") or "ffprobe",
            acceleration=_as_choice(data.get("acceleration"), ACCELERATIONS, "auto"),
            hw_decode=_as_choice(data.get("hw_decode"), HW_DECODES, "auto"),
            default_container=_as_choice(data.get("default_container"), CONTAINERS, "mkv"),
            default_codec=_as_choice(data.get("default_codec"), CODECS, "hevc"),
            default_video_mode=_as_choice(
                data.get("default_video_mode"), VIDEO_MODES, "encode"
            ),
            default_quality_mode=_as_choice(
                data.get("default_quality_mode"), QUALITY_MODES, "crf"
            ),
            default_quality=_as_int(data.get("default_quality"), 23, 0, 100000),
            default_preset=_as_choice(data.get("default_preset"), PRESETS, "medium"),
            default_resolution=_as_choice(data.get("default_resolution"), RESOLUTIONS, "keep"),
            default_custom_width=_as_int(data.get("default_custom_width"), 0, 0, 10000),
            default_fps=_as_choice(data.get("default_fps"), FPS_CHOICES, "keep"),
            default_audio_codec=_as_choice(
                data.get("default_audio_codec"), AUDIO_CODECS, "copy"
            ),
            default_audio_bitrate=_as_int(
                data.get("default_audio_bitrate"), 192, *AUDIO_BITRATE_LIMITS
            ),
            default_audio_streams=_as_choice(
                data.get("default_audio_streams"), AUDIO_STREAM_MODES, "all"
            ),
            default_subtitle_mode=_as_choice(
                data.get("default_subtitle_mode"), SUBTITLE_MODES, "copy"
            ),
            default_pixel_format=_as_choice(
                data.get("default_pixel_format"), PIXEL_FORMATS, "auto"
            ),
            default_hdr=_as_choice(data.get("default_hdr"), HDR_MODES, "keep"),
            output_mode=_as_choice(data.get("output_mode"), OUTPUT_MODES, "sibling"),
            output_dir=_as_text(data.get("output_dir")),
            filename_suffix=sanitize_suffix(data.get("filename_suffix", ".transcoded")),
            remove_source=_as_bool(data.get("remove_source"), False),
            overwrite_existing=_as_bool(data.get("overwrite_existing"), False),
            keep_history=_as_int(data.get("keep_history"), 100, 10, 1000),
            allowed_roots=_as_str_list(data.get("allowed_roots")) or ["/medias"],
            scan_roots=_as_str_list(data.get("scan_roots")),
        )
        if (
            not config.filename_suffix
            and config.output_mode == "sibling"
            and not config.remove_source
        ):
            # 同目录输出必须有后缀；只有开启“成功后删除源文件”才允许空后缀（原地替换）
            config.filename_suffix = ".transcoded"
        return config

    def to_dict(self) -> Dict[str, Any]:
        return {item.name: getattr(self, item.name) for item in fields(self)}

    def merged(self, **overrides: Any) -> "PluginConfig":
        data = self.to_dict()
        data.update(overrides)
        return PluginConfig.from_dict(data)

    # ------------------------------------------------------------------
    @property
    def effective_ffmpeg(self) -> str:
        return self.ffmpeg_path or "ffmpeg"

    @property
    def effective_ffprobe(self) -> str:
        return self.ffprobe_path or "ffprobe"

    @property
    def effective_concurrency(self) -> int:
        return _as_int(self.concurrency, 1, 1, 4)

    @property
    def effective_allowed_roots(self) -> List[str]:
        return _as_str_list(self.allowed_roots) or ["/medias"]

    def path_within_roots(
        self, path: str, roots: Optional[Iterable[str]] = None
    ) -> bool:
        """判断路径是否位于允许的根目录内；默认使用本配置的允许根目录。"""
        return path_within_roots(path, self.effective_allowed_roots if roots is None else roots)

    def default_options(self) -> JobOptions:
        """把插件默认值转换成一次任务参数。"""
        quality = self.default_quality
        if self.default_quality_mode == "crf":
            minimum, maximum = QUALITY_LIMITS.get(self.default_codec, (0, 63))
            if not minimum <= quality <= maximum:
                quality = QUALITY_DEFAULTS.get(self.default_codec, 23)
        return JobOptions(
            container=self.default_container,
            codec=self.default_codec,
            video_mode=self.default_video_mode,
            quality_mode=self.default_quality_mode,
            quality=quality,
            preset=self.default_preset,
            resolution=self.default_resolution,
            custom_width=self.default_custom_width,
            fps=self.default_fps,
            audio_codec=self.default_audio_codec,
            audio_bitrate=self.default_audio_bitrate,
            audio_streams=self.default_audio_streams,
            subtitle_mode=self.default_subtitle_mode,
            pixel_format=self.default_pixel_format,
            hdr=self.default_hdr,
            acceleration=self.acceleration,
            hw_decode=self.hw_decode,
            output_mode=self.output_mode,
            output_dir=self.output_dir,
            filename_suffix=self.filename_suffix,
            remove_source=self.remove_source,
            overwrite_existing=self.overwrite_existing,
        ).normalized()


# ---------------------------------------------------------------------------
# 路径安全
# ---------------------------------------------------------------------------

def _candidate_paths(path: Path) -> List[Path]:
    """同时校验原始绝对路径与 realpath，兼容媒体库中的符号链接。"""
    raw = Path(os.path.abspath(str(path)))
    real = Path(os.path.realpath(str(path)))
    return [raw] if raw == real else [raw, real]


def path_within_roots(path: str, roots: Iterable[str]) -> bool:
    """按完整路径段判断路径是否位于允许的根目录内。"""
    candidates = _candidate_paths(Path(str(path)))
    root_paths: List[Path] = []
    for root in roots or []:
        text = str(root or "").strip()
        if not text:
            continue
        root_paths.extend(_candidate_paths(Path(text)))
    for candidate in candidates:
        for root in root_paths:
            if candidate == root or root in candidate.parents:
                return True
    return False


def validate_source_path(path: str, allowed_roots: Iterable[str]) -> Optional[str]:
    """校验源文件；返回错误文本，合法时返回 ``None``。"""
    text = str(path or "").strip()
    if not text:
        return "路径为空"
    source = Path(text).expanduser()
    if not source.is_absolute():
        return f"路径必须是绝对路径：{text}"
    if not is_video_file(source.name):
        return f"不是常见的视频文件：{source.name}"
    if not path_within_roots(str(source), allowed_roots):
        roots = "、".join(str(root) for root in allowed_roots)
        return f"路径不在允许的根目录内（{roots}）：{source}"
    if not source.exists():
        return f"文件不存在：{source}"
    if not source.is_file():
        return f"不是普通文件：{source}"
    try:
        if source.stat().st_size <= 0:
            return f"文件为空：{source}"
    except OSError as err:
        return f"无法读取文件信息：{err}"
    return None


def _source_key(path: str) -> Tuple[str, str]:
    """用于去重的路径键，兼容符号链接（同时比较原始路径与 realpath）。"""
    text = str(path)
    return (
        os.path.normpath(os.path.abspath(text)),
        os.path.normpath(os.path.realpath(text)),
    )


def transcoded_output_base(name: str, suffix: str) -> Optional[str]:
    """如果文件名是插件生成的转码输出，返回对应的原始文件主干，否则返回 ``None``。

    例如后缀为 ``.transcoded`` 时：

    - ``movie.transcoded.mkv`` → ``movie``
    - ``movie.transcoded (2).mkv`` → ``movie``（重名时自动追加的序号）
    """
    text = sanitize_suffix(suffix)
    if not text:
        return None
    stem = Path(str(name or "")).stem
    if stem.endswith(text):
        base = stem[: -len(text)]
        return base or None
    # 兼容重名时自动追加的序号：movie.transcoded (2).mkv
    base, separator, tail = stem.rpartition(" (")
    if (
        separator
        and tail.endswith(")")
        and tail[:-1].isdigit()
        and base.endswith(text)
    ):
        return base[: -len(text)] or None
    return None


def is_transcoded_output(name: str, suffix: str) -> bool:
    """判断文件名是否像插件自己生成的转码输出（如 ``movie.transcoded.mkv``）。"""
    return transcoded_output_base(name, suffix) is not None


def iter_video_files(directory: str, *, exclude_suffix: str = "") -> Iterator[str]:
    """递归产出目录内的视频文件绝对路径（排序稳定）。

    跳过逻辑与 :func:`collect_video_files` 一致：

    - 按目录名、文件名排序，保证不同文件系统的枚举顺序一致；
    - ``exclude_suffix`` 用于避免对插件生成的转码输出重复转码，但只在**同目录内
      仍存在原片**时跳过该输出：原片已被删除（例如开启了“成功后删除源文件”）时，
      ``*.transcoded.mkv`` 就是当前唯一的媒体文件，应作为普通视频参与转码。
    """
    target = Path(str(directory)).expanduser()
    if not target.is_dir():
        return
    for root, dirs, names in os.walk(str(target)):
        dirs.sort()
        video_names = sorted(name for name in names if is_video_file(name))
        source_stems = set()
        if exclude_suffix:
            source_stems = {
                Path(name).stem
                for name in video_names
                if transcoded_output_base(name, exclude_suffix) is None
            }
        for name in video_names:
            if exclude_suffix:
                output_base = transcoded_output_base(name, exclude_suffix)
                if output_base and output_base in source_stems:
                    continue
            yield str(Path(root) / name)


def collect_video_files(
    directory: str,
    *,
    exclude_suffix: str = "",
    limit: int = MAX_BATCH_JOBS,
) -> Tuple[List[str], bool]:
    """递归收集目录内的视频文件。

    返回 ``(files, truncated)``；``truncated`` 表示视频数量超过 ``limit`` 被截断。
    结果按路径排序以保证稳定的队列顺序；跳过逻辑见 :func:`iter_video_files`。
    """
    target = Path(str(directory)).expanduser()
    if not target.is_dir():
        return [], False
    files: List[str] = []
    truncated = False
    for path in iter_video_files(str(target), exclude_suffix=exclude_suffix):
        if len(files) >= limit:
            truncated = True
            break
        files.append(path)
    return files, truncated


def expand_video_sources(
    paths: Any,
    allowed_roots: Iterable[str],
    *,
    limit: int = MAX_BATCH_JOBS,
    exclude_suffix: str = "",
) -> Tuple[List[str], List[Dict[str, str]], bool]:
    """把用户输入的视频文件/目录展开成视频文件列表。

    目录会递归扫描其中的视频文件；目录与目录内文件同时选择、或同一文件通过不同
    路径重复选择时只保留一次。返回 ``(files, errors, truncated)``：

    - ``errors``：``[{"path": 原始输入, "message": 原因}]``，对应无法处理的输入；
    - ``truncated``：展开后的视频文件数超过 ``limit``，列表已截断。
    """
    roots = [str(root) for root in (allowed_roots or [])]
    roots_text = "、".join(roots)
    result: List[str] = []
    errors: List[Dict[str, str]] = []
    seen: set = set()
    truncated = False
    for raw in normalize_path_list(paths):
        text = str(raw or "").strip()
        if not text:
            errors.append({"path": text, "message": "路径为空"})
            continue
        source = Path(text).expanduser()
        if not source.is_absolute():
            errors.append({"path": text, "message": f"路径必须是绝对路径：{text}"})
            continue
        if not path_within_roots(str(source), roots):
            errors.append(
                {"path": text, "message": f"路径不在允许的根目录内（{roots_text}）：{source}"}
            )
            continue
        if not source.exists():
            errors.append({"path": text, "message": f"路径不存在：{source}"})
            continue
        if source.is_dir():
            candidates, directory_truncated = collect_video_files(
                str(source), exclude_suffix=exclude_suffix, limit=limit
            )
            truncated = truncated or directory_truncated
            if not candidates and not directory_truncated:
                errors.append({"path": text, "message": f"目录内没有找到视频文件：{source}"})
                continue
        elif source.is_file():
            if not is_video_file(source.name):
                errors.append(
                    {"path": text, "message": f"不是常见的视频文件：{source.name}"}
                )
                continue
            candidates = [str(source)]
        else:
            errors.append({"path": text, "message": f"既不是文件也不是目录：{source}"})
            continue
        for candidate in candidates:
            key = _source_key(candidate)
            if key in seen:
                continue
            if len(result) >= limit:
                truncated = True
                break
            seen.add(key)
            result.append(candidate)
        if truncated and len(result) >= limit:
            break
    return result, errors, truncated


def ensure_directory(path: Path, allowed_roots: Iterable[str]) -> Tuple[bool, str]:
    """确保输出目录存在且可写；目录必须位于允许的根目录内。"""
    text = str(path)
    if not path.is_absolute():
        return False, f"目录必须是绝对路径：{text}"
    if not path_within_roots(text, allowed_roots):
        roots = "、".join(str(root) for root in allowed_roots)
        return False, f"输出目录不在允许的根目录内（{roots}）：{text}"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        return False, f"创建输出目录失败：{err}"
    if not path.is_dir():
        return False, f"输出路径不是目录：{text}"
    if not os.access(str(path), os.W_OK | os.X_OK):
        return False, f"输出目录不可写：{text}"
    return True, ""


def output_directory(source: str, options: JobOptions) -> Path:
    if options.output_mode == "directory":
        return Path(options.output_dir).expanduser()
    return Path(source).expanduser().parent


def build_output_path(
    source: str,
    options: JobOptions,
    config: PluginConfig,
    reserved: Optional[Iterable[str]] = None,
) -> Tuple[Optional[Path], Optional[str]]:
    """计算输出路径；重名时追加 `` (2)`` 等序号。

    文件名后缀为空且开启“成功后删除源文件”时表示**原地替换源文件**：
    输出名与源文件同名，流程会先写临时文件、校验通过后再原子替换源文件。
    """
    source_path = Path(source).expanduser()
    source_real = os.path.realpath(str(source_path))
    suffix = sanitize_suffix(options.filename_suffix)
    if options.output_mode == "sibling" and not suffix and not options.remove_source:
        return None, (
            "同目录输出时文件名后缀不能为空（会覆盖源文件）；"
            "如需原地替换源文件，请同时开启“成功后删除源文件”"
        )
    directory = output_directory(str(source_path), options)
    if not directory.is_absolute():
        return None, f"输出目录必须是绝对路径：{directory}"
    if not path_within_roots(str(directory), config.effective_allowed_roots):
        roots = "、".join(config.effective_allowed_roots)
        return None, f"输出目录不在允许的根目录内（{roots}）：{directory}"
    extension = options.container
    base = f"{source_path.stem}{suffix}"
    candidate = directory / f"{base}.{extension}"
    same_as_source = False
    try:
        same_as_source = os.path.realpath(str(candidate)) == source_real
    except OSError:
        pass
    if same_as_source and not options.remove_source:
        return None, "输出文件与源文件相同，请修改文件名后缀或输出目录"
    reserved_set = {str(item) for item in (reserved or []) if item}

    def conflicts(path: Path) -> bool:
        if str(path) in reserved_set:
            return True
        try:
            if os.path.realpath(str(path)) == source_real:
                # 原地替换源文件时，源文件本身不是需要避让的重名文件
                return False
        except OSError:
            pass
        if not options.overwrite_existing and path.exists():
            return True
        return False

    if conflicts(candidate):
        counter = 2
        while counter < 10000:
            candidate = directory / f"{base} ({counter}).{extension}"
            if not conflicts(candidate):
                break
            counter += 1
        else:
            return None, "无法生成不重复的输出文件名"
    return candidate, None


def default_form_options() -> Dict[str, Any]:
    """配置页/API 空配置时的默认值。"""
    return PluginConfig().to_dict()

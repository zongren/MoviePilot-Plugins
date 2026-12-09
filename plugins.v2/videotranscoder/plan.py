"""编码方案选择与 ffmpeg 命令构建。

核心原则：

- **能硬则硬、硬不了自动软**：``acceleration=auto`` 时优先 NVENC，显卡不支持目标
  编码（例如 Pascal 的 AV1/VP9/10-bit HEVC）时自动回退 CPU 软编码；
- 解码与编码分开决策：NVDEC 不可用或源编码不支持时退回 CPU 解码，仍可继续用
  NVENC 编码；
- 每个方案都给出可读的警告/回退原因，前端与任务记录直接展示。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:  # 作为插件包导入
    from .config import (
        CODEC_LABELS,
        QUALITY_DEFAULTS,
        JobOptions,
        PluginConfig,
        filter_expression_fps,
    )
    from .hardware import Capabilities
    from .media import MP4_SAFE_AUDIO_CODECS, MP4_SAFE_VIDEO_CODECS, MediaInfo
except ImportError:  # 单元测试直接以顶层模块导入
    from config import (  # type: ignore
        CODEC_LABELS,
        QUALITY_DEFAULTS,
        JobOptions,
        PluginConfig,
        filter_expression_fps,
    )
    from hardware import Capabilities  # type: ignore
    from media import MP4_SAFE_AUDIO_CODECS, MP4_SAFE_VIDEO_CODECS, MediaInfo  # type: ignore


class PlanError(Exception):
    """无法构建可执行的编码方案。"""


ENCODER_LABELS = {
    "h264_nvenc": "H.264 NVENC（GPU）",
    "hevc_nvenc": "H.265 NVENC（GPU）",
    "av1_nvenc": "AV1 NVENC（GPU）",
    "libx264": "x264（CPU）",
    "libx265": "x265（CPU）",
    "libsvtav1": "SVT-AV1（CPU）",
    "libaom-av1": "libaom AV1（CPU）",
    "libvpx-vp9": "VP9（CPU）",
}

NVENC_PRESETS = {
    "veryfast": "p2",
    "fast": "p4",
    "medium": "p5",
    "slow": "p6",
    "veryslow": "p7",
}
SVT_PRESETS = {"veryfast": "10", "fast": "8", "medium": "6", "slow": "4", "veryslow": "2"}
VP9_PRESETS = {"veryfast": "5", "fast": "4", "medium": "2", "slow": "1", "veryslow": "0"}
AOM_PRESETS = {"veryfast": "8", "fast": "6", "medium": "4", "slow": "2", "veryslow": "0"}

HDR_TONEMAP_CHAIN = [
    "zscale=t=linear:npl=100",
    "format=gbrpf32le",
    "zscale=p=bt709",
    "tonemap=tonemap=hable:desat=0",
    "zscale=t=bt709:m=bt709:r=tv",
    "format=yuv420p",
]

# Matroska 可直接复制的字幕编码；其余文本字幕转 SRT，位图字幕不兼容时跳过。
# 典型场景：MP4 的 mov_text 字幕无法复制进 MKV（muxer 报 "Subtitle codec 94213
# is not supported"），必须显式转成 SRT 再封装。
MKV_COPY_SUBTITLE_CODECS = frozenset({
    "subrip", "srt", "ass", "ssa", "webvtt",
    "hdmv_pgs_subtitle", "pgssub", "dvd_subtitle", "dvb_subtitle",
})
MKV_CONVERT_SUBTITLE_CODEC = "srt"


@dataclass
class EncodePlan:
    """一次尝试的完整输出方案。"""

    container: str = "mkv"
    codec: str = "hevc"
    video_mode: str = "encode"  # encode / copy
    source_codec: str = ""  # 复制视频流时的源编码，仅用于展示
    encoder: str = ""
    encoder_kind: str = "cpu"  # cpu / nvenc / copy
    hw_decode: bool = False
    bit_depth: int = 8
    pix_fmt: Optional[str] = None
    video_filters: List[str] = field(default_factory=list)
    quality_args: List[str] = field(default_factory=list)
    preset_args: List[str] = field(default_factory=list)
    audio_codec: str = "copy"
    audio_args: List[str] = field(default_factory=list)
    audio_mode: str = "copy"  # copy / encode / none
    audio_streams: str = "all"
    subtitle_mode: str = "copy"  # copy / drop / none
    subtitle_codec: str = ""
    subtitle_indices: List[int] = field(default_factory=list)
    # 与 subtitle_indices 一一对应的输出字幕编码（copy / srt），顺序即映射顺序
    subtitle_codecs: List[str] = field(default_factory=list)
    map_attachments: bool = False
    color_args: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    fallback_reason: str = ""
    attempt_label: str = ""

    @property
    def copy_video(self) -> bool:
        return self.video_mode == "copy"

    @property
    def codec_label(self) -> str:
        if self.copy_video:
            return "复制原视频流"
        return CODEC_LABELS.get(self.codec, self.codec)

    @property
    def encoder_label(self) -> str:
        if self.copy_video:
            return "复制原视频流（不重新编码）"
        return ENCODER_LABELS.get(self.encoder, self.encoder or "未知编码器")

    @property
    def hw_decode_label(self) -> str:
        if self.copy_video:
            return "无需视频解码"
        return "NVDEC（自动，失败回退）" if self.hw_decode else "CPU 解码"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "container": self.container,
            "codec": self.codec,
            "codec_label": self.codec_label,
            "video_mode": self.video_mode,
            "copy_video": self.copy_video,
            "source_codec": self.source_codec,
            "encoder": self.encoder,
            "encoder_kind": self.encoder_kind,
            "encoder_label": self.encoder_label,
            "hw_decode": self.hw_decode,
            "hw_decode_label": self.hw_decode_label,
            "bit_depth": self.bit_depth,
            "pix_fmt": self.pix_fmt,
            "audio_codec": self.audio_codec,
            "audio_streams": self.audio_streams,
            "subtitle_mode": self.subtitle_mode,
            "subtitle_codec": self.subtitle_codec,
            "subtitle_indices": list(self.subtitle_indices),
            "subtitle_codecs": list(self.subtitle_codecs),
            "attachments": self.map_attachments,
            "warnings": list(self.warnings),
            "fallback_reason": self.fallback_reason,
            "attempt_label": self.attempt_label,
            "summary": self.summary(),
        }

    def summary(self) -> str:
        if self.copy_video:
            source = str(self.source_codec or "").strip()
            stream = f"复制原视频流（{source.upper()}）" if source else "复制原视频流"
            text = " / ".join([self.container.upper(), stream, f"{self.bit_depth}-bit"])
        else:
            parts = [
                self.container.upper(),
                CODEC_LABELS.get(self.codec, self.codec),
                self.encoder_label,
                self.hw_decode_label,
                f"{self.bit_depth}-bit",
            ]
            text = " / ".join(parts)
        if MKV_CONVERT_SUBTITLE_CODEC in self.subtitle_codecs:
            text += " / 字幕转 SRT"
        return text


def _unique_messages(items: Iterable[str]) -> List[str]:
    result: List[str] = []
    for item in items:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _target_bit_depth(media: MediaInfo, options: JobOptions) -> Tuple[int, List[str]]:
    warnings: List[str] = []
    source_depth = media.bit_depth
    if options.codec in {"h264", "vp9"}:
        if options.pixel_format == "10bit":
            warnings.append(
                f"{CODEC_LABELS.get(options.codec, options.codec)} 不支持 10-bit 输出，已按 8-bit 处理"
            )
        return 8, warnings
    if options.pixel_format == "10bit":
        return 10, warnings
    if options.pixel_format == "8bit":
        if source_depth >= 10 and not (options.hdr == "tonemap" and media.hdr):
            warnings.append("源为 10-bit/HDR，指定 8-bit 输出且未做色调映射，可能出现色带或偏色")
        return 8, warnings
    # auto：保持源位深（仅 HEVC/AV1 支持 10-bit）
    return (10 if source_depth >= 10 else 8), warnings


def _nvenc_quality_args(mode: str, quality: int) -> List[str]:
    if mode == "bitrate":
        maxrate = max(quality + 1, int(round(quality * 1.5)))
        bufsize = max(maxrate + 1, int(round(quality * 3)))
        return [
            "-rc", "vbr",
            "-b:v", f"{quality}k",
            "-maxrate", f"{maxrate}k",
            "-bufsize", f"{bufsize}k",
        ]
    return ["-rc", "vbr", "-cq", str(quality), "-b:v", "0"]


def _cpu_quality_args(encoder: str, mode: str, quality: int) -> List[str]:
    if encoder == "libvpx-vp9":
        if mode == "bitrate":
            return ["-b:v", f"{quality}k"]
        return ["-crf", str(quality), "-b:v", "0"]
    if encoder in {"libsvtav1", "libaom-av1"}:
        if mode == "bitrate":
            return ["-b:v", f"{quality}k"]
        args = ["-crf", str(quality)]
        if encoder == "libaom-av1":
            args += ["-b:v", "0"]
        return args
    if mode == "bitrate":
        return ["-b:v", f"{quality}k"]
    return ["-crf", str(quality)]


def _preset_args(encoder: str, preset: str) -> List[str]:
    if encoder == "h264_nvenc" or encoder == "hevc_nvenc" or encoder == "av1_nvenc":
        args = ["-preset", NVENC_PRESETS.get(preset, "p5")]
        if encoder != "av1_nvenc":
            args += ["-tune", "hq"]
        return args
    if encoder == "libsvtav1":
        return ["-preset", SVT_PRESETS.get(preset, "6")]
    if encoder == "libvpx-vp9":
        return ["-row-mt", "1", "-cpu-used", VP9_PRESETS.get(preset, "2")]
    if encoder == "libaom-av1":
        return ["-row-mt", "1", "-cpu-used", AOM_PRESETS.get(preset, "4")]
    return ["-preset", preset]


def _video_pix_fmt(encoder: str, codec: str, bit_depth: int) -> Optional[str]:
    if bit_depth >= 10:
        if encoder in {"hevc_nvenc", "av1_nvenc"}:
            return "p010le"
        if encoder in {"libx265", "libsvtav1", "libaom-av1"}:
            return "yuv420p10le"
        return "yuv420p"
    return "yuv420p"


def _scale_filter(media: MediaInfo, options: JobOptions) -> Optional[str]:
    if options.resolution == "keep":
        return None
    # 过滤器参数里的逗号需要转义，否则会被当作 filterchain 分隔符
    if options.resolution == "custom":
        width = max(2, options.custom_width)
        return (
            f"scale=w=min({width}\\,iw):h=ih:"
            "force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos"
        )
    box = options.target_box
    if not box:
        return None
    width, height = box
    return (
        f"scale=w=min({width}\\,iw):h=min({height}\\,ih):"
        "force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos"
    )


def _fps_filter(options: JobOptions) -> Optional[str]:
    expression = filter_expression_fps(options.fps_custom) if options.fps == "custom" else options.frame_rate_filter
    if not expression:
        return None
    return f"fps={expression}"


def _tonemap_enabled(media: MediaInfo, options: JobOptions) -> Tuple[bool, List[str]]:
    if options.hdr != "tonemap":
        return False, []
    if not media.hdr:
        return False, ["源视频不是 HDR，忽略“HDR 转 SDR”选项"]
    return True, []


def _choose_encoder(
    media: MediaInfo,
    options: JobOptions,
    caps: Capabilities,
    target_depth: int,
    force_cpu: bool,
) -> Tuple[str, str, str, List[str]]:
    """返回 ``(encoder, kind, fallback_reason, warnings)``。"""
    warnings: List[str] = []
    need_10bit = target_depth >= 10
    cpu_encoder = caps.cpu_encoder(options.codec)
    codec_label = CODEC_LABELS.get(options.codec, options.codec)

    if options.codec == "vp9" and options.acceleration == "nvenc":
        raise PlanError("VP9 没有 NVENC 硬件编码器，请选择 auto 或 cpu 加速策略")

    if force_cpu or options.acceleration == "cpu":
        if not cpu_encoder:
            raise PlanError(f"当前 ffmpeg 没有可用的 {codec_label} CPU 编码器")
        reason = "已按回退方案改用 CPU 编码" if force_cpu else ""
        return cpu_encoder, "cpu", reason, warnings

    support = caps.nvenc.get(options.codec)
    if options.acceleration == "nvenc":
        if not support or not support.available:
            reason = caps.nvenc_reason(options.codec, need_10bit)
            raise PlanError(
                f"无法使用 NVENC：{codec_label} 的 NVENC 不可用（{reason}）。"
                "如需自动回退 CPU，请把加速策略改为 auto"
            )
        if need_10bit and not support.ten_bit:
            raise PlanError(
                f"无法使用 NVENC：{codec_label} 不支持 10-bit（{support.ten_bit_reason}）。"
                "如需自动回退 CPU，请把加速策略改为 auto"
            )
        return support.name, "nvenc", "", warnings

    # auto：优先 NVENC，不满足条件时回退 CPU
    if options.codec != "vp9" and support and support.available:
        if need_10bit and not support.ten_bit:
            if not cpu_encoder:
                raise PlanError(
                    f"显卡不支持 10-bit NVENC（{support.ten_bit_reason}），"
                    f"且当前 ffmpeg 没有可用的 {codec_label} CPU 编码器"
                )
            warnings.append(
                f"显卡不支持 {codec_label} 10-bit NVENC（{support.ten_bit_reason}），"
                "已回退 CPU 编码以保留位深"
            )
            return cpu_encoder, "cpu", "10-bit NVENC 不受支持，回退 CPU", warnings
        return support.name, "nvenc", "", warnings

    if not cpu_encoder:
        reason = caps.nvenc_reason(options.codec, need_10bit) if support else "没有对应的 NVENC 编码器"
        raise PlanError(f"没有可用的 {codec_label} 编码器（{reason}）")
    if options.codec == "vp9":
        reason = "VP9 没有 NVENC 硬件编码器，使用 CPU 编码"
    else:
        reason = caps.nvenc_reason(options.codec, need_10bit) or "NVENC 不可用"
        reason = (
            f"{CODEC_LABELS.get(options.codec, options.codec)} 的 NVENC 不可用"
            f"（{reason}），使用 CPU 编码"
        )
    return cpu_encoder, "cpu", reason, warnings


def _audio_plan(
    media: MediaInfo,
    options: JobOptions,
) -> Tuple[str, str, List[str], List[str]]:
    """返回 ``(audio_codec, audio_mode, audio_args, warnings)``。"""
    warnings: List[str] = []
    if not media.audio:
        return "none", "none", ["-an"], warnings

    codec = options.audio_codec
    if codec == "copy" and options.container == "mp4":
        unsafe = sorted({item.codec for item in media.audio if item.codec not in MP4_SAFE_AUDIO_CODECS})
        if unsafe:
            warnings.append(
                f"MP4 容器不支持复制音频编码 {'、'.join(unsafe)}，已自动转码为 AAC {options.audio_bitrate}kbps"
            )
            codec = "aac"
    if codec == "copy":
        return "copy", "copy", ["-c:a", "copy"], warnings

    bitrate = max(32, int(options.audio_bitrate))
    if codec == "aac":
        args = ["-c:a", "aac", "-b:a", f"{bitrate}k"]
    elif codec == "ac3":
        args = ["-c:a", "ac3", "-b:a", f"{bitrate}k"]
    elif codec == "eac3":
        args = ["-c:a", "eac3", "-b:a", f"{bitrate}k"]
    elif codec == "opus":
        args = ["-c:a", "libopus", "-b:a", f"{bitrate}k", "-ar", "48000"]
    elif codec == "flac":
        args = ["-c:a", "flac"]
    else:
        args = ["-c:a", "copy"]
        codec = "copy"
    if codec in {"opus", "flac"} and options.container == "mp4":
        warnings.append("Opus/FLAC 在 MP4 容器中的播放器兼容性较差，建议改用 MKV 容器")
    return codec, "encode" if codec != "copy" else "copy", args, warnings


def _count_codecs(codecs: Iterable[str]) -> List[Tuple[str, int]]:
    """按出现顺序统计字幕编码条数，用于合并同类 warning。"""
    counts: Dict[str, int] = {}
    order: List[str] = []
    for codec in codecs:
        if codec not in counts:
            counts[codec] = 0
            order.append(codec)
        counts[codec] += 1
    return [(codec, counts[codec]) for codec in order]


def _subtitle_plan(
    media: MediaInfo,
    options: JobOptions,
) -> Tuple[str, str, List[int], List[str], bool, List[str]]:
    """返回 ``(mode, codec, indices, codecs, map_attachments, warnings)``。

    ``indices``/``codecs`` 一一对应，表示需要显式映射的字幕流绝对索引与输出编码
    （``copy`` 或 ``srt``）；两者都为空时沿用 ``-map 0:s? -c:s copy`` 通配映射。
    """
    warnings: List[str] = []
    if options.subtitle_mode == "drop":
        return "drop", "", [], [], False, warnings
    if not media.subtitles:
        return "none", "", [], [], bool(options.container == "mkv" and media.attachments), warnings

    if options.container == "mkv":
        indices: List[int] = []
        codecs: List[str] = []
        converted: List[str] = []
        skipped: List[str] = []
        for item in media.subtitles:
            codec = str(item.codec or "").strip().lower()
            if codec in MKV_COPY_SUBTITLE_CODECS:
                indices.append(item.index)
                codecs.append("copy")
            elif item.text_based:
                # mov_text / ttml 等文本字幕 Matroska 不支持复制，显式转成 SRT
                indices.append(item.index)
                codecs.append(MKV_CONVERT_SUBTITLE_CODEC)
                converted.append(codec or "未知编码")
            else:
                skipped.append(codec or "未知编码")
        for codec, count in _count_codecs(converted):
            extra = f"（共 {count} 条）" if count > 1 else ""
            warnings.append(
                f"检测到 {codec} 字幕不兼容 MKV 容器，已转换为 SRT 字幕{extra}"
            )
        for codec, count in _count_codecs(skipped):
            warnings.append(f"MKV 容器不支持 {codec} 字幕，已跳过 {count} 条")
        if not indices:
            # 所有字幕都无法映射进 MKV，直接不输出字幕流
            return "none", "", [], [], bool(media.attachments), warnings
        if not converted and not skipped:
            # 全部可直接复制：保持既有通配映射行为，减少无谓变化
            return "copy", "copy", [], [], bool(media.attachments), warnings
        return "copy", "copy", indices, codecs, bool(media.attachments), warnings

    # MP4：只保留文本字幕并转成 mov_text；位图字幕无法转换
    text_items = [item for item in media.subtitles if item.text_based]
    bitmap_items = [item for item in media.subtitles if not item.text_based]
    if bitmap_items:
        warnings.append(
            f"MP4 容器不支持位图字幕，已跳过 {len(bitmap_items)} 条（如 PGS）；"
            "如需保留请改用 MKV 容器"
        )
    if not text_items:
        return "none", "", [], [], False, warnings
    if any(str(item.codec).lower() == "ass" for item in text_items):
        warnings.append("ASS/SSA 字幕转换为 MP4 文本字幕时会丢失样式")
    return "copy", "mov_text", [item.index for item in text_items], [], False, warnings


def _copy_video_notes(media: MediaInfo, options: JobOptions) -> List[str]:
    """复制视频流时提示不会生效的编码参数与容器兼容性。"""
    warnings: List[str] = []
    ignored: List[str] = []
    if options.resolution != "keep":
        ignored.append("分辨率")
    if options.fps != "keep":
        ignored.append("帧率")
    if options.pixel_format != "auto":
        ignored.append("位深")
    if options.hdr == "tonemap":
        ignored.append("HDR→SDR 色调映射")
    default_quality = QUALITY_DEFAULTS.get(options.codec, 23)
    if (
        options.quality_mode != "crf"
        or options.quality != default_quality
        or options.preset != "medium"
    ):
        ignored.append("质量/码率与速度预设")
    if ignored:
        warnings.append(f"已选择复制视频流，以下设置不会生效：{'、'.join(ignored)}")
    if options.container == "mp4":
        codec = str(media.video.codec if media.video else "").lower()
        if codec and codec not in MP4_SAFE_VIDEO_CODECS:
            warnings.append(
                f"MP4 容器复制 {CODEC_LABELS.get(codec, codec)} 视频流的兼容性较差，"
                "建议改用 MKV 容器"
            )
    return warnings


def build_plan(
    media: MediaInfo,
    options: JobOptions,
    config: PluginConfig,
    caps: Capabilities,
    *,
    force_cpu: bool = False,
    force_software_decode: bool = False,
) -> EncodePlan:
    """根据源文件、参数与硬件能力生成一个可执行方案。"""
    if not caps.ffmpeg_available:
        raise PlanError(f"ffmpeg 不可用：{caps.ffmpeg_error or caps.ffmpeg_path}")
    if not media.video:
        raise PlanError("源文件中没有视频流")
    options = options.normalized()
    errors = options.validate()
    if errors:
        raise PlanError("；".join(errors))

    warnings: List[str] = []
    copy_video = options.video_mode == "copy"

    if copy_video:
        # 复制视频流：不做编码决策，也不解码/缩放/色调映射，只按音频、字幕与容器封装
        warnings.extend(_copy_video_notes(media, options))
        target_depth = media.bit_depth
        encoder = "copy"
        encoder_kind = "copy"
        fallback_reason = ""
        hw_decode = False
        filters: List[str] = []
        quality_args: List[str] = []
        preset_args: List[str] = []
        pix_fmt: Optional[str] = None
        color_args: List[str] = []
    else:
        tonemap, tonemap_warnings = _tonemap_enabled(media, options)
        warnings.extend(tonemap_warnings)
        if tonemap:
            missing = [name for name in ("zscale", "tonemap", "format") if not caps.has_filter(name)]
            if missing:
                raise PlanError(
                    f"当前 ffmpeg 缺少 HDR→SDR 所需的滤镜（{'、'.join(missing)}），请改用保留 HDR 或更换 ffmpeg"
                )

        if tonemap:
            target_depth = 8
            if options.pixel_format == "10bit":
                warnings.append("HDR 转 SDR 输出为 8-bit，已忽略 10-bit 选项")
        else:
            target_depth, depth_warnings = _target_bit_depth(media, options)
            warnings.extend(depth_warnings)

        encoder, encoder_kind, fallback_reason, encoder_warnings = _choose_encoder(
            media, options, caps, target_depth, force_cpu
        )
        warnings.extend(encoder_warnings)

        if options.hw_decode == "cpu":
            hw_decode = False
        elif force_software_decode:
            hw_decode = False
            if not force_cpu:
                warnings.append("已关闭 NVDEC 硬件解码，改用 CPU 解码")
        elif "cuda" in caps.hwaccels:
            hw_decode = True
        else:
            hw_decode = False

        filters = []
        if tonemap:
            filters.extend(HDR_TONEMAP_CHAIN)
            warnings.append("HDR→SDR 色调映射在 CPU 上执行，速度会明显慢于纯硬件流程")
        scale = _scale_filter(media, options)
        if scale:
            filters.append(scale)
        fps_filter = _fps_filter(options)
        if fps_filter:
            filters.append(fps_filter)

        pix_fmt = _video_pix_fmt(encoder, options.codec, target_depth)
        if encoder_kind == "nvenc":
            quality_args = _nvenc_quality_args(options.quality_mode, options.quality)
            preset_args = _preset_args(encoder, options.preset)
            if target_depth >= 10 and encoder == "hevc_nvenc":
                preset_args += ["-profile:v", "main10"]
            elif encoder == "hevc_nvenc":
                preset_args += ["-profile:v", "main"]
            elif encoder == "h264_nvenc":
                preset_args += ["-profile:v", "high"]
        else:
            quality_args = _cpu_quality_args(encoder, options.quality_mode, options.quality)
            preset_args = _preset_args(encoder, options.preset)
            if encoder == "libx265":
                preset_args += ["-x265-params", "log-level=error"]

        color_args: List[str] = []
        if tonemap:
            color_args = [
                "-color_primaries", "bt709",
                "-color_trc", "bt709",
                "-colorspace", "bt709",
            ]
        elif media.hdr and target_depth >= 10:
            video = media.video
            if video.color_primaries and video.color_primaries not in {"unknown", "reserved"}:
                color_args += ["-color_primaries", video.color_primaries]
            if video.color_transfer and video.color_transfer not in {"unknown", "reserved"}:
                color_args += ["-color_trc", video.color_transfer]
            if video.color_space and video.color_space not in {"unknown", "reserved"}:
                color_args += ["-colorspace", video.color_space]

        if options.codec == "h264" and media.hdr:
            warnings.append("H.264 不支持 HDR，输出会丢失 HDR 信息；HDR 内容建议使用 HEVC/AV1")
        if media.dolby_vision:
            warnings.append("Dolby Vision 动态元数据无法通过普通重编码保留")
        if media.video.rotation:
            warnings.append("检测到旋转元数据，转码时会自动应用旋转并清除旋转标记")

    audio_codec, audio_mode, audio_args, audio_warnings = _audio_plan(media, options)
    warnings.extend(audio_warnings)
    (
        subtitle_mode,
        subtitle_codec,
        subtitle_indices,
        subtitle_codecs,
        map_attachments,
        subtitle_warnings,
    ) = _subtitle_plan(media, options)
    warnings.extend(subtitle_warnings)

    return EncodePlan(
        container=options.container,
        codec=options.codec,
        video_mode=options.video_mode,
        source_codec=str(media.video.codec or ""),
        encoder=encoder,
        encoder_kind=encoder_kind,
        hw_decode=hw_decode,
        bit_depth=target_depth,
        pix_fmt=pix_fmt,
        video_filters=filters,
        quality_args=quality_args,
        preset_args=preset_args,
        audio_codec=audio_codec,
        audio_args=audio_args,
        audio_mode=audio_mode,
        audio_streams=options.audio_streams,
        subtitle_mode=subtitle_mode,
        subtitle_codec=subtitle_codec,
        subtitle_indices=subtitle_indices,
        subtitle_codecs=subtitle_codecs,
        map_attachments=map_attachments,
        color_args=color_args,
        warnings=_unique_messages(warnings),
        fallback_reason=fallback_reason,
        attempt_label="首选方案",
    )


def build_attempts(
    media: MediaInfo,
    options: JobOptions,
    config: PluginConfig,
    caps: Capabilities,
) -> List[EncodePlan]:
    """按“首选 → 关闭 NVDEC → 回退 CPU”的顺序生成最多三次尝试。"""
    options = options.normalized()
    primary = build_plan(media, options, config, caps)
    attempts = [primary]
    if primary.hw_decode:
        try:
            fallback = build_plan(media, options, config, caps, force_software_decode=True)
            fallback.attempt_label = "关闭 NVDEC 后重试"
            attempts.append(fallback)
        except PlanError:
            pass
    if primary.encoder_kind == "nvenc" and options.acceleration == "auto":
        try:
            fallback = build_plan(
                media, options, config, caps, force_cpu=True, force_software_decode=True
            )
            fallback.attempt_label = "NVENC 失败，回退 CPU"
            if fallback.encoder_kind != "nvenc":
                attempts.append(fallback)
        except PlanError:
            pass

    unique: List[EncodePlan] = []
    seen: set = set()
    for item in attempts:
        key = (item.encoder, item.hw_decode, item.pix_fmt)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


# ---------------------------------------------------------------------------
# ffmpeg 命令构建
# ---------------------------------------------------------------------------

def build_command(
    plan: EncodePlan,
    media: MediaInfo,
    options: JobOptions,
    config: PluginConfig,
    output_path: str,
) -> List[str]:
    """把方案转换成 ffmpeg 参数列表（不经过 shell，路径无需转义）。"""
    options = options.normalized()
    ffmpeg = config.effective_ffmpeg
    command: List[str] = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-y",
        "-loglevel",
        "warning",
        "-stats_period",
        "0.5",
        "-progress",
        "pipe:1",
        "-nostats",
    ]
    if plan.hw_decode:
        command.extend(["-hwaccel", "cuda"])
    command.extend(["-i", media.path])

    command.extend(["-map", "0:v:0"])
    if plan.audio_mode == "none":
        command.append("-an")
    else:
        command.extend(["-map", "0:a:0?" if plan.audio_streams == "first" else "0:a?"])
        command.extend(plan.audio_args)

    if plan.subtitle_mode == "copy" and plan.container == "mkv":
        if plan.subtitle_indices and plan.subtitle_codecs:
            # 逐流显式映射：字幕流在 MP4 等容器中的绝对索引不固定，必须按 index
            # 映射；输出编码逐条指定（copy 原样复制，srt 表示转成 SRT 字幕）
            for index in plan.subtitle_indices:
                command.extend(["-map", f"0:{index}"])
            for output_index, codec in enumerate(plan.subtitle_codecs):
                command.extend([f"-c:s:{output_index}", codec])
        else:
            command.extend(["-map", "0:s?", "-c:s", "copy"])
    elif plan.subtitle_mode == "copy" and plan.subtitle_indices:
        for index in plan.subtitle_indices:
            command.extend(["-map", f"0:{index}"])
        command.extend(["-c:s", plan.subtitle_codec or "mov_text"])
    elif plan.subtitle_mode == "drop":
        command.extend(["-sn"])

    if plan.container == "mkv" and plan.map_attachments:
        command.extend(["-map", "0:t?", "-c:t", "copy"])

    command.extend(["-map_metadata", "0", "-map_chapters", "0"])
    # 复制视频流时保留源旋转标记；重新编码时才应用旋转并清除标记
    if not plan.copy_video and media.video and media.video.rotation:
        command.extend(["-metadata:s:v:0", "rotate=0"])

    if plan.video_filters:
        command.extend(["-vf", ",".join(plan.video_filters)])

    if plan.copy_video:
        command.extend(["-c:v", "copy"])
    else:
        command.extend(["-c:v", plan.encoder])
        command.extend(plan.quality_args)
        command.extend(plan.preset_args)
        if plan.pix_fmt:
            command.extend(["-pix_fmt", plan.pix_fmt])
        command.extend(plan.color_args)

    command.extend(["-max_muxing_queue_size", "4096"])
    if plan.container == "mp4":
        command.extend(["-movflags", "+faststart"])
        command.extend(["-f", "mp4"])
    else:
        command.extend(["-f", "matroska"])
    command.append(output_path)
    return command


def build_plan_preview(
    media: MediaInfo,
    options: JobOptions,
    config: PluginConfig,
    caps: Capabilities,
) -> Dict[str, Any]:
    """给前端/API 的方案预览；失败时返回错误而不是抛异常。"""
    try:
        attempts = build_attempts(media, options, config, caps)
        primary = attempts[0]
        return {
            "success": True,
            "plan": primary.to_dict(),
            "attempts": [item.to_dict() for item in attempts],
        }
    except PlanError as err:
        return {"success": False, "message": str(err)}

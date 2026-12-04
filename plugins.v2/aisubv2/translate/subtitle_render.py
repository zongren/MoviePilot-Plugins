"""把字幕图层渲染成图片，供视觉大模型识别/翻译。

只渲染字幕本身（黑底），不包含视频画面，因此：

* 位图字幕（PGS / DVD VobSub / DVB）用 ffmpeg 的 sub2video overlay 解码到黑底画布上；
* ASS/SSA 的矢量绘图事件（``\\p1`` ...）用 libass 渲染到黑底画布上；
* 通过 ``select=eq(n,...)`` 只输出每条字幕对应的关键帧，避免掏出整部电影的帧序列；
* 时间轴来自 ASS 事件本身或 ffprobe 的 subtitle frame pts，模型无法改动时间戳。

模块只依赖 ffmpeg/ffprobe 与标准库；命令行执行器可注入，方便离线单测。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from . import ass_engine
from .srt_engine import read_text_file

#: 渲染帧率：决定时间轴精度（1/N 秒）。
RENDER_FPS = 10

#: 输出图片最大宽度（控制视觉 token 用量；高度按比例）。
MAX_RENDER_WIDTH = 1280

#: 单部视频最多渲染的字幕条数，防止异常文件产生海量请求。
MAX_RENDERED_CUES = 4000

#: 位图字幕最后一帧没有 duration 时，默认显示时长（毫秒）。
DEFAULT_LAST_CUE_MS = 3000

_TIMESTAMP_RE = re.compile(
    r"^\s*(?P<hours>\d+):(?P<minutes>\d{1,2}):(?P<seconds>\d{1,2})"
    r"[.:](?P<fraction>\d{1,3})\s*$"
)
_FRAME_FILE_RE = re.compile(r"^frame_(-?\d+)\.png$")
_PLAY_RES_RE = re.compile(r"PlayResX\s*:\s*(\d+)", re.IGNORECASE)
_PLAY_RES_Y_RE = re.compile(r"PlayResY\s*:\s*(\d+)", re.IGNORECASE)

DEFAULT_EVENT_FORMAT_LINE = (
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
)


class RenderError(Exception):
    """字幕渲染失败（ffmpeg/ffprobe 异常或没有可用的字幕内容）。"""


@dataclass(frozen=True)
class RenderedCue:
    """一条渲染好的字幕：时间轴 + 图片路径。"""

    start_ms: int
    end_ms: int
    image_path: str


# ---------------------------------------------------------------------------
# ffmpeg / ffprobe helpers
# ---------------------------------------------------------------------------


def _run(command: Sequence[str], runner: Optional[Callable[..., Any]] = None) -> Any:
    runner = runner or subprocess.run
    result = runner(list(command), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if getattr(result, "returncode", 1) != 0:
        stderr = getattr(result, "stderr", b"") or b""
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        raise RenderError(f"命令执行失败：{' '.join(command)}\n{str(stderr)[-500:]}")
    return result


def _parse_timestamp_ms(value: str) -> Optional[int]:
    match = _TIMESTAMP_RE.match(value or "")
    if not match:
        return None
    fraction = match.group("fraction")
    if len(fraction) == 1:
        millis = int(fraction) * 100
    elif len(fraction) == 2:
        millis = int(fraction) * 10
    else:
        millis = int(fraction[:3])
    seconds = (
        int(match.group("hours")) * 3600
        + int(match.group("minutes")) * 60
        + int(match.group("seconds"))
    )
    return seconds * 1000 + millis


def _escape_filter_path(path: str) -> str:
    """转义 filtergraph 中的文件路径（``\\`` / ``:`` / ``'`` / ``,``）。"""
    return (
        path.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace(",", "\\,")
    )


def _probe_subtitle_frames(
    video_file: str, subtitle_index: int, runner: Optional[Callable[..., Any]] = None
) -> List[dict]:
    """用 ffprobe 读取位图字幕流的每一帧（含 pts/duration），失败返回空列表。"""
    command = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_frames",
        "-select_streams",
        f"s:{subtitle_index}",
        video_file,
    ]
    try:
        result = _run(command, runner=runner)
    except RenderError:
        return []
    stdout = getattr(result, "stdout", b"") or b""
    if isinstance(stdout, bytes):
        stdout = stdout.decode("utf-8", "replace")
    try:
        payload = json.loads(stdout)
    except (TypeError, ValueError):
        return []
    frames = payload.get("frames") if isinstance(payload, dict) else None
    return frames if isinstance(frames, list) else []


def _frame_float(frame: dict, key: str) -> Optional[float]:
    value = frame.get(key)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def frames_to_intervals(
    frames: Sequence[dict], duration_ms: Optional[int] = None
) -> List[Tuple[int, int]]:
    """把 ffprobe 的 subtitle frames 转换为 ``(start_ms, end_ms)`` 列表。

    结束时间优先使用 ffprobe 的 ``duration_time``；缺失时用下一帧的 pts，
    最后一帧用 ``duration_ms`` 兜底。
    """
    starts: List[Tuple[int, int]] = []
    for frame in frames:
        if not isinstance(frame, dict):
            continue
        start = _frame_float(frame, "pts_time")
        if start is None:
            start = _frame_float(frame, "best_effort_timestamp_time")
        if start is None:
            continue
        duration = _frame_float(frame, "duration_time")
        starts.append((int(round(start * 1000)), int(round((duration or 0) * 1000))))
    starts.sort(key=lambda item: item[0])

    intervals: List[Tuple[int, int]] = []
    for index, (start_ms, duration_ms_value) in enumerate(starts):
        if duration_ms_value > 0:
            end_ms = start_ms + duration_ms_value
        elif index + 1 < len(starts):
            end_ms = starts[index + 1][0]
        else:
            end_ms = start_ms + DEFAULT_LAST_CUE_MS
        if duration_ms is not None and duration_ms > 0:
            end_ms = min(end_ms, int(duration_ms))
        if end_ms <= start_ms:
            end_ms = start_ms + 500
        intervals.append((max(0, start_ms), end_ms))
    return intervals


def _select_expression(frame_indexes: Sequence[int]) -> str:
    """构造 ``select=eq(n,k)+eq(n,m)+...`` 表达式（帧序号去重升序）。"""
    unique = sorted({int(index) for index in frame_indexes if int(index) >= 0})
    if not unique:
        raise RenderError("没有可渲染的字幕帧")
    return "+".join(f"eq(n,{index})" for index in unique)


def _frame_indexes(start_ms: int, end_ms: int, fps: int, duration_ms: Optional[int]) -> int:
    """取一条字幕的时间中点对应的帧序号。"""
    midpoint = (start_ms + end_ms) // 2
    if duration_ms is not None and duration_ms > 0:
        midpoint = min(midpoint, max(0, duration_ms - 100))
    return max(0, int(round(midpoint * fps / 1000.0)))


def _collect_images(work_dir: str) -> Dict[int, str]:
    """把 image2 输出文件按文件名中的 pts 映射回帧序号。"""
    mapping: Dict[int, str] = {}
    try:
        entries = os.listdir(work_dir)
    except OSError:
        return mapping
    for name in entries:
        match = _FRAME_FILE_RE.match(name)
        if not match:
            continue
        mapping[int(match.group(1))] = os.path.join(work_dir, name)
    return mapping


def _scale_filter(width: int) -> str:
    return f"scale={MAX_RENDER_WIDTH}:-2" if width > MAX_RENDER_WIDTH else ""


def _cleanup_unused(work_dir: str, used: Sequence[str]) -> None:
    used_set = {os.path.abspath(path) for path in used if path}
    try:
        entries = os.listdir(work_dir)
    except OSError:
        return
    for name in entries:
        if not _FRAME_FILE_RE.match(name):
            continue
        path = os.path.join(work_dir, name)
        if os.path.abspath(path) not in used_set:
            try:
                os.remove(path)
            except OSError:
                pass


# ---------------------------------------------------------------------------
# ASS / SSA drawing events
# ---------------------------------------------------------------------------


def _play_res(header: str) -> Tuple[int, int]:
    x_match = _PLAY_RES_RE.search(header or "")
    y_match = _PLAY_RES_Y_RE.search(header or "")
    width = int(x_match.group(1)) if x_match else 1280
    height = int(y_match.group(1)) if y_match else 720
    return max(2, width), max(2, height)


def write_filtered_ass(document: ass_engine.AssDocument, events: Sequence[ass_engine.AssEvent], path: str) -> None:
    """把选中的 ASS 事件写成一个只含这些事件的 ASS 文件（保留样式头）。"""
    header = document.header.strip("\n") if document.header else ""
    if "[Script Info]" not in header:
        header = "[Script Info]\nScriptType: v4.00+\n\n" + header
    format_line = document.format_line.strip() or DEFAULT_EVENT_FORMAT_LINE
    lines: List[str] = [header, "", "[Events]", format_line]
    lines.extend(event.raw_line for event in events)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write("\n".join(lines) + "\n")


def render_ass_drawings(
    ass_path: str,
    work_dir: str,
    fps: int = RENDER_FPS,
    runner: Optional[Callable[..., Any]] = None,
    logger: Any = None,
) -> List[RenderedCue]:
    """渲染 ASS/SSA 中的矢量绘图事件，每条事件得到一张图片。"""
    text = read_text_file(ass_path)
    document = ass_engine.parse_ass_document(text)
    drawing_events = [event for event in document.events if event.has_drawing]
    if not drawing_events:
        return []
    drawing_events.sort(key=lambda event: (event.start_ms, event.end_ms))
    if len(drawing_events) > MAX_RENDERED_CUES:
        drawing_events = drawing_events[:MAX_RENDERED_CUES]

    duration_ms = max(event.end_ms for event in drawing_events) + 500
    width, height = _play_res(document.header)
    filtered_path = os.path.join(work_dir, "drawings.ass")
    write_filtered_ass(document, drawing_events, filtered_path)

    frame_indexes = [
        _frame_indexes(event.start_ms, event.end_ms, fps, duration_ms)
        for event in drawing_events
    ]
    expression = _select_expression(frame_indexes)
    scale = _scale_filter(width)
    filters = f"select='{expression}',ass={_escape_filter_path(filtered_path)}"
    if scale:
        filters += "," + scale
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=black:s={width}x{height}:r={fps}:d={duration_ms / 1000.0:.3f}",
        "-vf",
        filters,
        "-fps_mode",
        "passthrough",
        "-f",
        "image2",
        "-frame_pts",
        "1",
        os.path.join(work_dir, "frame_%d.png"),
    ]
    _run(command, runner=runner)
    mapping = _collect_images(work_dir)
    if not mapping:
        raise RenderError("ASS 绘图事件渲染失败：没有输出图片")

    cues: List[RenderedCue] = []
    for event, frame_index in zip(drawing_events, frame_indexes):
        image_path = mapping.get(frame_index)
        if not image_path:
            if logger is not None:
                logger.warning(f"ASS 绘图事件缺少渲染图片：{event.start_ms} - {event.end_ms}")
            continue
        cues.append(RenderedCue(event.start_ms, event.end_ms, image_path))
    _cleanup_unused(work_dir, [cue.image_path for cue in cues])
    return cues


# ---------------------------------------------------------------------------
# Bitmap subtitle streams (PGS / VobSub / DVB)
# ---------------------------------------------------------------------------


def _video_size(video_meta: dict) -> Tuple[int, int]:
    for stream in video_meta.get("streams", []):
        if stream.get("codec_type") != "video":
            continue
        width = stream.get("width")
        height = stream.get("height")
        if isinstance(width, int) and isinstance(height, int) and width > 0 and height > 0:
            return width, height
    return 1920, 1080


def _video_duration_ms(video_meta: dict) -> Optional[int]:
    duration = (video_meta.get("format") or {}).get("duration")
    try:
        if duration is not None:
            return int(round(float(duration) * 1000))
    except (TypeError, ValueError):
        pass
    for stream in video_meta.get("streams", []):
        duration = stream.get("duration")
        try:
            if duration is not None:
                return int(round(float(duration) * 1000))
        except (TypeError, ValueError):
            continue
    return None


def render_bitmap_track(
    video_file: str,
    subtitle_index: int,
    video_meta: dict,
    work_dir: str,
    fps: int = RENDER_FPS,
    runner: Optional[Callable[..., Any]] = None,
    logger: Any = None,
) -> List[RenderedCue]:
    """把内嵌的位图字幕流渲染成逐条图片。

    时间轴取自 ffprobe 的 subtitle frame pts；渲染时把字幕流 overlay 到黑底
    画布上，并且只吐出每条字幕中点对应的帧。
    """
    duration_ms = _video_duration_ms(video_meta)
    frames = _probe_subtitle_frames(video_file, subtitle_index, runner=runner)
    if not frames:
        raise RenderError(f"未能读取位图字幕流的时间轴：{video_file} 字幕流 {subtitle_index}")
    intervals = frames_to_intervals(frames, duration_ms)
    if not intervals:
        raise RenderError(f"位图字幕流没有解析到字幕帧：{video_file} 字幕流 {subtitle_index}")
    if len(intervals) > MAX_RENDERED_CUES:
        if logger is not None:
            logger.warning(
                f"位图字幕帧数过多（{len(intervals)}），只处理前 {MAX_RENDERED_CUES} 条"
            )
        intervals = intervals[:MAX_RENDERED_CUES]

    width, height = _video_size(video_meta)
    frame_indexes = [
        _frame_indexes(start_ms, end_ms, fps, duration_ms)
        for start_ms, end_ms in intervals
    ]
    expression = _select_expression(frame_indexes)
    scale = _scale_filter(width)
    overlay_chain = (
        f"[1:v]select='{expression}'[bg];"
        f"[bg][0:s:{subtitle_index}]overlay=eof_action=pass:format=auto[ov]"
    )
    if scale:
        overlay_chain += f";[ov]{scale}[out]"
    else:
        overlay_chain += ";[ov]null[out]"
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        video_file,
        "-f",
        "lavfi",
        "-i",
        f"color=c=black:s={width}x{height}:r={fps}:d={(duration_ms or 0) / 1000.0:.3f}",
        "-filter_complex",
        overlay_chain,
        "-map",
        "[out]",
        "-fps_mode",
        "passthrough",
        "-f",
        "image2",
        "-frame_pts",
        "1",
        os.path.join(work_dir, "frame_%d.png"),
    ]
    _run(command, runner=runner)
    mapping = _collect_images(work_dir)
    if not mapping:
        raise RenderError("位图字幕渲染失败：没有输出图片")

    cues: List[RenderedCue] = []
    for (start_ms, end_ms), frame_index in zip(intervals, frame_indexes):
        image_path = mapping.get(frame_index)
        if not image_path:
            continue
        cues.append(RenderedCue(start_ms, end_ms, image_path))
    _cleanup_unused(work_dir, [cue.image_path for cue in cues])
    return cues


__all__ = [
    "DEFAULT_LAST_CUE_MS",
    "MAX_RENDERED_CUES",
    "MAX_RENDER_WIDTH",
    "RENDER_FPS",
    "RenderedCue",
    "RenderError",
    "frames_to_intervals",
    "render_ass_drawings",
    "render_bitmap_track",
    "write_filtered_ass",
]

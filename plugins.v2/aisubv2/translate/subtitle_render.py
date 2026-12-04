"""把字幕图层渲染成图片，供视觉大模型识别/翻译。

只渲染字幕本身（黑底），不包含视频画面，因此：

* 位图字幕（PGS / DVD VobSub / DVB）用 ffmpeg 的 sub2video overlay 解码到黑底画布上；
* ASS/SSA 的矢量绘图事件（``\\p1`` ...）用 libass 渲染到黑底画布上；
* 通过 ``select=eq(n,...)`` 只输出每条字幕对应的关键帧，避免掏出整部电影的帧序列；
* 时间轴来自 ASS 事件本身或位图字幕状态帧的 PTS，模型无法改动时间戳。

模块只依赖 ffmpeg/ffprobe 与标准库；命令行执行器可注入，方便离线单测。
"""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from . import ass_engine
from .srt_engine import read_text_file

#: ASS 绘图事件渲染帧率（select 帧序号精度，1/N 秒）。
RENDER_FPS = 10

#: 位图字幕渲染帧率：mpdecimate 按画面状态取帧，5fps 即 0.2 秒时间精度。
BITMAP_RENDER_FPS = 5

#: 位图字幕“有内容”的最大亮度阈值：黑底画布 YMAX 约 16，字幕文字通常 >200。
CONTENT_LUMA_THRESHOLD = 40

#: 位图字幕分段渲染的段长（毫秒）。ffmpeg 的 sub2video overlay 在同一个
#: 长进程里跑过约 5 分钟后会停止输出后续字幕（真实 PGS 样本验证），因此
#: 按段 seek 渲染，每段都远小于这个上限。
BITMAP_CHUNK_MS = 240_000

#: 相邻分段之间的重叠时长（毫秒），避免 seek 精度导致跨段字幕丢失。
BITMAP_CHUNK_OVERLAP_MS = 3_000

#: 相邻画面状态最短合并时长（毫秒）：用于把极短的淡入淡出帧并回主字幕。
FADE_MERGE_MAX_MS = 600

#: 输出图片最大宽度（控制视觉 token 用量；高度按比例）。
MAX_RENDER_WIDTH = 1280

#: 单部视频最多渲染的字幕条数，防止异常文件产生海量请求。
MAX_RENDERED_CUES = 4000

#: 最后一个状态帧的默认显示时长（毫秒）。
DEFAULT_LAST_CUE_MS = 3000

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


def _escape_filter_path(path: str) -> str:
    """转义 filtergraph 中的文件路径（``\\`` / ``:`` / ``'`` / ``,``）。"""
    return (
        path.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace(",", "\\,")
    )


@dataclass(frozen=True)
class StateFrame:
    """mpdecimate 保留下来的一个位图字幕画面状态。"""

    time_ms: int
    image_path: str
    ymax: float = 0.0
    image_hash: str = ""


def parse_signalstats_ymax(path: str) -> List[float]:
    """读取 ``signalstats`` + ``metadata=print`` 输出的逐帧 YMAX 序列。"""
    try:
        text = read_text_file(path)
    except Exception:
        return []
    values: List[float] = []
    for raw in re.findall(r"YMAX=([0-9.]+)", text):
        try:
            values.append(float(raw))
        except ValueError:
            continue
    return values


def _image_hash(path: str, cache: Dict[str, str]) -> str:
    cached = cache.get(path)
    if cached is not None:
        return cached
    try:
        with open(path, "rb") as fh:
            digest = hashlib.md5(fh.read()).hexdigest()
    except OSError:
        digest = ""
    cache[path] = digest
    return digest


def _should_merge_states(previous: Dict[str, Any], current: Dict[str, Any]) -> bool:
    """判断相邻两个有内容状态是否属于同一条字幕（重复画面/淡入淡出）。"""
    if previous.get("image_hash") and previous["image_hash"] == current.get("image_hash"):
        return True
    previous_len = previous["end_ms"] - previous["start_ms"]
    current_len = current["end_ms"] - current["start_ms"]
    if min(previous_len, current_len) > FADE_MERGE_MAX_MS:
        return False
    brightest = max(previous["ymax"], current["ymax"], 1.0)
    return abs(previous["ymax"] - current["ymax"]) >= max(20.0, brightest * 0.2)


def build_cues_from_states(
    states: Sequence[StateFrame],
    content_threshold: float = CONTENT_LUMA_THRESHOLD,
    end_limit_ms: Optional[int] = None,
) -> List[RenderedCue]:
    """把逐帧画面状态转换为字幕条目。

    * 每个被 mpdecimate 保留的帧代表一个画面状态，持续到下一个状态帧；
    * 最大亮度不高于阈值视为“无字幕/空档”，直接丢弃；
    * 相邻状态若为重复画面或很短的淡入淡出帧，合并回同一条字幕并选用更亮的图。
    """
    ordered = sorted(states, key=lambda state: state.time_ms)
    if not ordered:
        return []
    entries: List[Dict[str, Any]] = []
    for index, state in enumerate(ordered):
        if index + 1 < len(ordered):
            end_ms = ordered[index + 1].time_ms
        else:
            end_ms = state.time_ms + DEFAULT_LAST_CUE_MS
        if end_limit_ms is not None and end_limit_ms > state.time_ms:
            end_ms = min(end_ms, int(end_limit_ms))
        if end_ms <= state.time_ms:
            end_ms = state.time_ms + min(DEFAULT_LAST_CUE_MS, 2000)
        if state.ymax <= content_threshold:
            continue
        current = {
            "start_ms": state.time_ms,
            "end_ms": end_ms,
            "image_path": state.image_path,
            "ymax": state.ymax,
            "image_hash": state.image_hash,
        }
        if entries and entries[-1]["end_ms"] == current["start_ms"] and _should_merge_states(
            entries[-1], current
        ):
            previous = entries[-1]
            if current["ymax"] > previous["ymax"]:
                previous["image_path"] = current["image_path"]
                previous["ymax"] = current["ymax"]
                previous["image_hash"] = current["image_hash"]
            previous["end_ms"] = current["end_ms"]
        else:
            entries.append(current)
    return [
        RenderedCue(int(entry["start_ms"]), int(entry["end_ms"]), str(entry["image_path"]))
        for entry in entries
    ]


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
    """删除渲染目录里没有被最终字幕引用的帧文件（含分段子目录）。"""
    used_set = {os.path.abspath(path) for path in used if path}
    for root, _dirs, files in os.walk(work_dir):
        for name in files:
            if not _FRAME_FILE_RE.match(name):
                continue
            path = os.path.join(root, name)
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


def _render_bitmap_chunk(
    video_file: str,
    subtitle_index: int,
    width: int,
    height: int,
    seek_ms: int,
    duration_ms: int,
    fps: int,
    chunk_dir: str,
    runner: Optional[Callable[..., Any]] = None,
) -> List[StateFrame]:
    """渲染一个时间段的位图字幕状态帧，返回绝对时间轴的状态列表。"""
    os.makedirs(chunk_dir, exist_ok=True)
    stats_path = os.path.join(chunk_dir, "signalstats.txt")
    chain = (
        f"[0:v][1:s:{subtitle_index}]overlay=eof_action=pass:format=auto,"
        f"mpdecimate,signalstats,metadata=mode=print:file={_escape_filter_path(stats_path)}"
    )
    scale = _scale_filter(width)
    chain += f",{scale}[out]" if scale else "[out]"
    duration_s = duration_ms / 1000.0
    seek_s = seek_ms / 1000.0
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "warning",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"color=c=black:s={width}x{height}:r={fps}:d={duration_s:.3f}",
        "-ss",
        f"{seek_s:.3f}",
        "-t",
        f"{duration_s:.3f}",
        "-i",
        video_file,
        "-filter_complex",
        chain,
        "-map",
        "[out]",
        "-fps_mode",
        "passthrough",
        "-f",
        "image2",
        "-frame_pts",
        "1",
        os.path.join(chunk_dir, "frame_%d.png"),
    ]
    _run(command, runner=runner)

    ymax_values = parse_signalstats_ymax(stats_path)
    images = _collect_images(chunk_dir)
    points = sorted(images)
    if not points:
        return []
    if len(ymax_values) != len(points):
        raise RenderError(
            f"位图字幕状态帧数量不一致：图片 {len(points)} / 亮度 {len(ymax_values)}"
        )
    hashes: Dict[str, str] = {}
    states: List[StateFrame] = []
    for pts, ymax in zip(points, ymax_values):
        relative_ms = int(round(pts * 1000 / fps))
        absolute_ms = seek_ms + relative_ms
        if absolute_ms < seek_ms or absolute_ms > seek_ms + duration_ms + 500:
            continue
        states.append(
            StateFrame(
                time_ms=absolute_ms,
                image_path=images[pts],
                ymax=ymax,
                image_hash=_image_hash(images[pts], hashes),
            )
        )
    return states


def render_bitmap_track(
    video_file: str,
    subtitle_index: int,
    video_meta: dict,
    work_dir: str,
    fps: int = BITMAP_RENDER_FPS,
    runner: Optional[Callable[..., Any]] = None,
    logger: Any = None,
) -> List[RenderedCue]:
    """把内嵌的位图字幕流渲染成逐条图片。

    黑底画布 + sub2video overlay 逐帧渲染字幕层，``mpdecimate`` 只保留画面
    状态发生变化的帧，``signalstats`` 记录每帧最大亮度以区分“有字幕/空档”；
    时间轴即这些状态帧的 PTS（精度 1/fps 秒，默认 0.2 秒）。

    注意 1：不能用 ``select`` 只挑每条字幕的中点帧——ffmpeg 的 framesync 在
    主输入稀疏时会把后续字幕帧当空白输出（真实 PGS 样本上验证过）。
    注意 2：同一个 ffmpeg 进程处理超过约 5 分钟后也会停止输出后续字幕，因此
    这里把影片按 ``BITMAP_CHUNK_MS`` 分段、带重叠地 seek 渲染，再合并各段状态帧。
    """
    duration_ms = _video_duration_ms(video_meta)
    if not duration_ms:
        raise RenderError(f"无法获取视频时长，跳过位图字幕渲染：{video_file}")
    width, height = _video_size(video_meta)

    states: List[StateFrame] = []
    chunk_start = 0
    chunk_index = 0
    while chunk_start < duration_ms:
        chunk_end = min(chunk_start + BITMAP_CHUNK_MS, duration_ms)
        seek_ms = max(0, chunk_start - BITMAP_CHUNK_OVERLAP_MS) if chunk_start else 0
        chunk_duration = chunk_end - seek_ms
        if chunk_duration <= 0:
            break
        chunk_states = _render_bitmap_chunk(
            video_file,
            subtitle_index,
            width,
            height,
            seek_ms,
            chunk_duration,
            fps,
            os.path.join(work_dir, f"chunk_{chunk_index}"),
            runner=runner,
        )
        for state in chunk_states:
            # 去掉重叠区里属于上一段的状态，避免重复条目
            if chunk_start > 0 and state.time_ms < chunk_start:
                continue
            states.append(state)
        chunk_start = chunk_end
        chunk_index += 1

    if not states:
        raise RenderError("位图字幕渲染失败：没有输出画面")
    states.sort(key=lambda state: state.time_ms)
    cues = build_cues_from_states(states, end_limit_ms=duration_ms)
    if not cues:
        raise RenderError("位图字幕没有渲染出可用画面")
    if len(cues) > MAX_RENDERED_CUES:
        if logger is not None:
            logger.warning(f"位图字幕条数过多（{len(cues)}），只处理前 {MAX_RENDERED_CUES} 条")
        cues = cues[:MAX_RENDERED_CUES]
    _cleanup_unused(work_dir, [cue.image_path for cue in cues])
    return cues


__all__ = [
    "BITMAP_CHUNK_MS",
    "BITMAP_CHUNK_OVERLAP_MS",
    "BITMAP_RENDER_FPS",
    "CONTENT_LUMA_THRESHOLD",
    "DEFAULT_LAST_CUE_MS",
    "FADE_MERGE_MAX_MS",
    "MAX_RENDERED_CUES",
    "MAX_RENDER_WIDTH",
    "RENDER_FPS",
    "RenderedCue",
    "RenderError",
    "StateFrame",
    "build_cues_from_states",
    "parse_signalstats_ymax",
    "render_ass_drawings",
    "render_bitmap_track",
    "write_filtered_ass",
]

"""媒体库扫描与筛选（纯标准库 + 本插件模块，不依赖 MoviePilot）。

媒体库目录自动检测（MoviePilot v3/v2 的 ``DirectoryHelper``，读不到时回退插件
的“允许的根目录”）之后，由后台线程递归收集视频文件，再用
``ThreadPoolExecutor`` 并发调用轻量 ``ffprobe`` 摘要探测，按分辨率、帧率、码率、
编码、HDR、路径关键词筛选。扫描状态通过快照暴露给插件 API，供前端轮询进度。

设计要点：

- 单实例单任务：同一时刻只允许一个扫描，完成后再次开始会直接替换旧状态；
- 线程安全：所有状态修改都在锁内完成，``status()`` 返回深拷贝快照；
- 可取消：取消事件在收集/探测的每一步检查，已匹配的结果保留；
- 内存缓存：按 ``realpath -> (mtime_ns, size, MediaSummary)`` 缓存探测结果，
  同一进程内只改筛选条件重复扫描不会重复调用 ffprobe；
- 截断保护：``SCAN_MAX_FILES`` 限制探测文件数，``SCAN_MAX_RESULTS`` 限制返回条数。
"""

from __future__ import annotations

import copy
import importlib
import logging
import os
import threading
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

try:  # 作为插件包导入
    from .config import (
        SCAN_CODECS,
        SCAN_MAX_FILES,
        SCAN_MAX_RESULTS,
        SCAN_PROBE_TIMEOUT,
        SCAN_RESOLUTIONS,
        SCAN_WORKERS,
        PluginConfig,
        is_video_file,
        iter_video_files,
        normalize_path_list,
        path_within_roots,
    )
    from .media import (
        MediaSummary,
        format_bitrate,
        format_duration,
        format_size,
        probe_summary,
    )
except ImportError:  # 单元测试直接以顶层模块导入
    from config import (  # type: ignore
        SCAN_CODECS,
        SCAN_MAX_FILES,
        SCAN_MAX_RESULTS,
        SCAN_PROBE_TIMEOUT,
        SCAN_RESOLUTIONS,
        SCAN_WORKERS,
        PluginConfig,
        is_video_file,
        iter_video_files,
        normalize_path_list,
        path_within_roots,
    )
    from media import (  # type: ignore
        MediaSummary,
        format_bitrate,
        format_duration,
        format_size,
        probe_summary,
    )


# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

SCAN_STATUS_TEXT = {
    "running": "扫描中",
    "completed": "已完成",
    "cancelled": "已取消",
    "failed": "失败",
}

# 分辨率分类的排序权重（sd=0 表示低于 480p）
RESOLUTION_RANKS = {
    "sd": 0,
    "480p": 1,
    "720p": 2,
    "1080p": 3,
    "1440p": 4,
    "2160p": 5,
}
RESOLUTION_LABELS = {
    "2160p": "4K",
    "1440p": "2K",
    "1080p": "1080p",
    "720p": "720p",
    "480p": "480p",
    "sd": "SD",
}
CODEC_LABELS = {
    "h264": "H.264 / AVC",
    "hevc": "H.265 / HEVC",
    "av1": "AV1",
    "vp9": "VP9",
    "other": "其他",
}

# 分辨率筛选值别名（前端只发标准值，这里兼容手工调用 API 的简写）
RESOLUTION_ALIASES = {
    "4k": "2160p",
    "2160": "2160p",
    "uhd": "2160p",
    "2k": "1440p",
    "1440": "1440p",
    "1080": "1080p",
    "fhd": "1080p",
    "720": "720p",
    "hd": "720p",
    "480": "480p",
}

# 编码筛选的常见别名（ffprobe 的 codec_name 一般已是标准值）
CODEC_ALIASES = {
    "h264": "h264",
    "avc": "h264",
    "h.264": "h264",
    "h265": "hevc",
    "h.265": "hevc",
    "hevc": "hevc",
    "av1": "av1",
    "vp9": "vp9",
    "vp09": "vp9",
}

# MoviePilot 媒体库目录助手的模块路径：v3.2+ 优先，其次 v2.x
LIBRARY_DIRECTORY_MODULES = (
    "app.application.directory",
    "app.helper.directory",
)
FALLBACK_ROOTS_WARNING = "未检测到 MoviePilot 媒体库目录，已使用“允许的根目录”作为扫描目录"
# 内存缓存的条目上限；超过后整体清空，避免长期运行内存膨胀
CACHE_MAX_ENTRIES = 50000
# 探测失败样本最多保留条数（计数不受限制）
MAX_ERROR_SAMPLES = 200


# ---------------------------------------------------------------------------
# 基础辅助
# ---------------------------------------------------------------------------

def _now() -> float:
    return time.time()


def _safe_text(value: Any, limit: int = 2000) -> str:
    text = str(value or "").strip()
    if len(text) > limit:
        return text[: limit - 1] + "…"
    return text


def _default_log() -> Any:
    return logging.getLogger("videotranscoder")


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


def _format_number(value: Any) -> str:
    """把 10.0 格式化成 10、把 10.5 保留为 10.5，用于筛选条件文案。"""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if number == int(number):
        return str(int(number))
    return f"{number:.3f}".rstrip("0").rstrip(".")


def _to_bool(value: Any, default: bool = False) -> bool:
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


def _text_list(value: Any) -> List[str]:
    """把列表或换行/逗号分隔的字符串统一成去空白的字符串列表。"""
    if value is None:
        return []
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


# ---------------------------------------------------------------------------
# 分辨率分类
# ---------------------------------------------------------------------------

def resolution_class(width: int, height: int) -> str:
    """按长边/短边把分辨率归类（与前端展示共用同一套规则）。"""
    long_side = max(_int(width), _int(height))
    short_side = min(_int(width), _int(height))
    if long_side >= 3840 or short_side >= 2160:
        return "2160p"
    if long_side >= 2560 or short_side >= 1440:
        return "1440p"
    if long_side >= 1920 or short_side >= 1080:
        return "1080p"
    if long_side >= 1280 or short_side >= 720:
        return "720p"
    if long_side >= 854 or short_side >= 480:
        return "480p"
    return "sd"


def resolution_rank(width: int, height: int) -> int:
    """分辨率分类的排序权重（sd=0，2160p=5）。"""
    return RESOLUTION_RANKS.get(resolution_class(width, height), 0)


def normalize_codec(codec: Any) -> str:
    """把 ffprobe 的编码名归一到筛选枚举（h264/hevc/av1/vp9/other）。"""
    text = str(codec or "").strip().lower()
    return CODEC_ALIASES.get(text, "other")


# ---------------------------------------------------------------------------
# 筛选条件
# ---------------------------------------------------------------------------

def _normalize_resolution(value: Any, label: str) -> str:
    text = str(value or "").strip().lower()
    if not text or text == "any":
        return "any"
    if text in RESOLUTION_RANKS and text != "sd":
        return text
    alias = RESOLUTION_ALIASES.get(text)
    if alias:
        return alias
    options = "、".join(SCAN_RESOLUTIONS)
    raise ValueError(f"{label}无效：{value}（可选：{options}）")


def _optional_number(
    value: Any,
    label: str,
    *,
    minimum: Optional[float] = None,
    exclusive_min: bool = False,
    maximum: Optional[float] = None,
) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = float(text)
        except ValueError:
            raise ValueError(f"{label}必须是数字") from None
    elif isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label}必须是数字")
    else:
        number = float(value)
    if number != number:  # NaN
        raise ValueError(f"{label}必须是有效数字")
    if minimum is not None:
        if exclusive_min and number <= minimum:
            raise ValueError(f"{label}必须大于 {_format_number(minimum)}")
        if not exclusive_min and number < minimum:
            raise ValueError(f"{label}不能小于 {_format_number(minimum)}")
    if maximum is not None and number > maximum:
        raise ValueError(f"{label}不能大于 {_format_number(maximum)}")
    return number


@dataclass
class ScanFilters:
    """一次媒体库扫描的筛选条件。"""

    min_resolution: str = "any"
    max_resolution: str = "any"
    min_fps: Optional[float] = None
    max_fps: Optional[float] = None
    min_bitrate: Optional[float] = None   # Mbps
    max_bitrate: Optional[float] = None   # Mbps
    codecs: List[str] = field(default_factory=list)  # [] = 不限
    hdr_only: bool = False
    keyword: str = ""                     # 匹配完整路径，不区分大小写

    @classmethod
    def from_dict(cls, data: Any) -> "ScanFilters":
        """解析 API 传入的筛选条件；非法值抛 ``ValueError``（中文消息）。"""
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise ValueError("筛选条件必须是对象")

        min_resolution = _normalize_resolution(data.get("min_resolution"), "最小分辨率")
        max_resolution = _normalize_resolution(data.get("max_resolution"), "最大分辨率")
        if (
            min_resolution != "any"
            and max_resolution != "any"
            and RESOLUTION_RANKS[min_resolution] > RESOLUTION_RANKS[max_resolution]
        ):
            raise ValueError(
                f"最小分辨率 {min_resolution} 不能大于最大分辨率 {max_resolution}"
            )

        min_fps = _optional_number(
            data.get("min_fps"), "最小帧率", minimum=0, exclusive_min=True, maximum=240
        )
        max_fps = _optional_number(
            data.get("max_fps"), "最大帧率", minimum=0, exclusive_min=True, maximum=240
        )
        if min_fps is not None and max_fps is not None and min_fps > max_fps:
            raise ValueError("最小帧率不能大于最大帧率")

        min_bitrate = _optional_number(data.get("min_bitrate"), "最小码率", minimum=0)
        max_bitrate = _optional_number(data.get("max_bitrate"), "最大码率", minimum=0)
        if (
            min_bitrate is not None
            and max_bitrate is not None
            and min_bitrate > max_bitrate
        ):
            raise ValueError("最小码率不能大于最大码率")

        raw_codecs = data.get("codecs")
        codecs: List[str] = []
        if raw_codecs is not None:
            if isinstance(raw_codecs, str):
                raw_items: List[Any] = [
                    part.strip()
                    for part in raw_codecs.replace("，", ",").replace("\n", ",").split(",")
                ]
            elif isinstance(raw_codecs, (list, tuple, set)):
                raw_items = list(raw_codecs)
            else:
                raw_items = [raw_codecs]
            for item in raw_items:
                text = str(item or "").strip().lower()
                if not text:
                    continue
                if text not in SCAN_CODECS:
                    raise ValueError(
                        f"编码筛选值无效：{item}（可选：{'、'.join(SCAN_CODECS)}）"
                    )
                if text not in codecs:
                    codecs.append(text)

        return cls(
            min_resolution=min_resolution,
            max_resolution=max_resolution,
            min_fps=min_fps,
            max_fps=max_fps,
            min_bitrate=min_bitrate,
            max_bitrate=max_bitrate,
            codecs=codecs,
            hdr_only=_to_bool(data.get("hdr_only")),
            keyword=_safe_text(data.get("keyword"), 200),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "min_resolution": self.min_resolution,
            "max_resolution": self.max_resolution,
            "min_fps": self.min_fps,
            "max_fps": self.max_fps,
            "min_bitrate": self.min_bitrate,
            "max_bitrate": self.max_bitrate,
            "codecs": list(self.codecs),
            "hdr_only": self.hdr_only,
            "keyword": self.keyword,
        }

    def matches(self, summary: MediaSummary) -> bool:
        """判断一个媒体摘要是否满足全部筛选条件。"""
        if summary is None:
            return False

        rank = resolution_rank(summary.width, summary.height)
        if self.min_resolution != "any":
            if rank < RESOLUTION_RANKS.get(self.min_resolution, 0):
                return False
        if self.max_resolution != "any":
            if rank > RESOLUTION_RANKS.get(self.max_resolution, 0):
                return False

        if self.min_fps is not None or self.max_fps is not None:
            fps = summary.fps
            if fps is None:
                # 帧率未知时无法判断范围，视为不匹配
                return False
            if self.min_fps is not None and fps < self.min_fps:
                return False
            if self.max_fps is not None and fps > self.max_fps:
                return False

        if self.min_bitrate is not None or self.max_bitrate is not None:
            bit_rate = _int(getattr(summary, "bit_rate", 0))
            if self.min_bitrate is not None:
                if bit_rate < self.min_bitrate * 1_000_000:
                    return False
            if self.max_bitrate is not None:
                if bit_rate > self.max_bitrate * 1_000_000:
                    return False

        if self.codecs:
            if normalize_codec(summary.codec) not in self.codecs:
                return False

        if self.hdr_only and not summary.hdr:
            return False

        if self.keyword:
            if self.keyword.casefold() not in str(summary.path).casefold():
                return False

        return True

    def describe(self) -> str:
        """把筛选条件转成简短中文描述，用于日志/状态文案。"""
        parts: List[str] = []
        if self.min_resolution != "any" and self.max_resolution != "any":
            if self.min_resolution == self.max_resolution:
                parts.append(f"分辨率={self.min_resolution}")
            else:
                parts.append(f"分辨率 {self.min_resolution}~{self.max_resolution}")
        elif self.min_resolution != "any":
            parts.append(f"分辨率≥{self.min_resolution}")
        elif self.max_resolution != "any":
            parts.append(f"分辨率≤{self.max_resolution}")

        if self.min_fps is not None and self.max_fps is not None:
            parts.append(f"帧率 {_format_number(self.min_fps)}~{_format_number(self.max_fps)}fps")
        elif self.min_fps is not None:
            parts.append(f"帧率≥{_format_number(self.min_fps)}fps")
        elif self.max_fps is not None:
            parts.append(f"帧率≤{_format_number(self.max_fps)}fps")

        if self.min_bitrate is not None and self.max_bitrate is not None:
            parts.append(
                f"码率 {_format_number(self.min_bitrate)}~{_format_number(self.max_bitrate)}Mbps"
            )
        elif self.min_bitrate is not None:
            parts.append(f"码率≥{_format_number(self.min_bitrate)}Mbps")
        elif self.max_bitrate is not None:
            parts.append(f"码率≤{_format_number(self.max_bitrate)}Mbps")

        if self.codecs:
            labels = [CODEC_LABELS.get(codec, codec) for codec in self.codecs]
            parts.append("编码：" + "、".join(labels))
        if self.hdr_only:
            parts.append("仅 HDR")
        if self.keyword:
            parts.append(f"关键词：{self.keyword}")
        return "；".join(parts) or "不限"


# ---------------------------------------------------------------------------
# 媒体库目录检测
# ---------------------------------------------------------------------------

def _entry_field(entry: Any, name: str) -> Any:
    if isinstance(entry, dict):
        return entry.get(name)
    return getattr(entry, name, None)


def _text_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    # 兼容枚举（例如 MoviePilot 的 MediaType）
    enum_value = getattr(value, "value", None)
    if enum_value is not None:
        return str(enum_value)
    return str(value)


def _library_entries() -> Tuple[List[Dict[str, Any]], List[str]]:
    """尝试读取 MoviePilot 的媒体库目录；返回 (目录条目, warnings)。"""
    warnings: List[str] = []
    for module_name in LIBRARY_DIRECTORY_MODULES:
        try:
            module = importlib.import_module(module_name)
        except Exception:
            # MoviePilot 版本不匹配或运行在插件进程外，继续尝试下一个
            continue
        helper_class = getattr(module, "DirectoryHelper", None)
        if helper_class is None:
            continue
        try:
            helper = helper_class()
        except Exception as err:
            warnings.append(f"初始化媒体库目录助手失败（{module_name}）：{_safe_text(err)}")
            continue

        local_getter = getattr(helper, "get_local_library_dirs", None)
        if callable(local_getter):
            getter = local_getter
            method_name = "get_local_library_dirs"
            local_only = True
        else:
            getter = getattr(helper, "get_library_dirs", None)
            method_name = "get_library_dirs"
            local_only = False
        if not callable(getter):
            continue
        try:
            items = getter() or []
        except Exception as err:
            warnings.append(f"读取媒体库目录失败（{method_name}）：{_safe_text(err)}")
            continue

        entries: List[Dict[str, Any]] = []
        for item in items:
            path = os.path.normpath(
                os.path.expanduser(_text_value(_entry_field(item, "library_path")).strip())
            )
            if not path or path == ".":
                continue
            storage = _text_value(
                _entry_field(item, "library_storage") or _entry_field(item, "storage")
            ).strip().lower()
            if not local_only and storage not in {"", "local"}:
                # 远端存储（例如 SMB）不参与本机扫描
                continue
            media_type = _text_value(
                _entry_field(item, "media_type")
                or _entry_field(item, "library_type")
                or _entry_field(item, "type")
            ).strip()
            entries.append(
                {
                    "path": path,
                    "name": _text_value(_entry_field(item, "name")).strip(),
                    "media_type": media_type,
                    "media_category": _text_value(
                        _entry_field(item, "media_category")
                    ).strip(),
                    "priority": _int(_entry_field(item, "priority"), 999),
                    "storage": storage or ("local" if local_only else ""),
                }
            )
        if entries:
            return entries, warnings
    return [], warnings


def _allowed_roots(config: Any) -> List[str]:
    try:
        roots = getattr(config, "effective_allowed_roots", None)
    except Exception:
        roots = None
    if not roots:
        try:
            roots = getattr(config, "allowed_roots", None)
        except Exception:
            roots = None
    return [str(item) for item in (roots or []) if str(item or "").strip()]


def _path_allowed(config: Any, path: str, allowed_roots: List[str]) -> bool:
    if not path or not allowed_roots:
        return False
    checker = getattr(config, "path_within_roots", None)
    if callable(checker):
        try:
            return bool(checker(path))
        except Exception:
            pass
    try:
        return bool(path_within_roots(path, allowed_roots))
    except Exception:
        return False


def _normalize_root_path(path: Any) -> str:
    """把路径规整成绝对路径文本（去空白、展开 ~、normpath、无尾斜杠）。"""
    text = str(path or "").strip()
    if not text:
        return ""
    return os.path.normpath(os.path.expanduser(text))


def _root_key(path: str, name: str) -> str:
    """root 的唯一键：``path::name``；name 为空时直接用 path。"""
    text = str(path or "").strip()
    label = str(name or "").strip()
    return f"{text}::{label}" if label else text


def _root_entry(
    config: Any,
    path: str,
    name: str,
    media_type: str,
    media_category: str,
    storage: str,
    source: str,
    allowed_roots: List[str],
    priority: int = 999,
) -> Dict[str, Any]:
    """构造 /scan/roots 返回的目录条目（shared/aliases 在全部条目收集完后计算）。"""
    text = _normalize_root_path(path)
    label = str(name or "").strip()
    return {
        "path": text,
        "name": label,
        "media_type": str(media_type or "").strip(),
        "media_category": str(media_category or "").strip(),
        "key": _root_key(text, label),
        "priority": _int(priority, 999),
        "storage": str(storage or ""),
        "source": source,
        "allowed": _path_allowed(config, text, allowed_roots),
        "exists": bool(text) and os.path.isdir(text),
        "shared": False,
        "aliases": [],
    }


def detect_library_roots(config: Any) -> Tuple[List[Dict[str, Any]], List[str]]:
    """自动检测媒体库根目录，返回 ``(roots, warnings)``。

    优先级：MoviePilot v3/v2 媒体库目录（source=library）→ ``config.scan_roots``
    （source=config）→ 两者都为空时回退 ``config.effective_allowed_roots``
    （source=allowed_roots）。

    媒体库条目**全部保留**（同一物理目录可以对应多个媒体库，例如 Anime_Movies
    与 Movies 共用 /medias/Movies），只去掉 path+name 完全相同的重复项；媒体库按
    ``(priority, name)`` 排序。config/allowed 目录按 realpath 去重后追加在末尾。
    同一路径的多个媒体库通过 ``shared``/``aliases`` 互相标记，供前端提示与分组。
    """
    warnings: List[str] = []
    roots: List[Dict[str, Any]] = []
    allowed_roots = _allowed_roots(config)
    detect_error = ""

    try:
        library_entries, library_warnings = _library_entries()
        warnings.extend(library_warnings)
    except Exception as err:  # 防御性兜底：检测失败不应影响 API
        library_entries = []
        detect_error = _safe_text(err, 200)

    # 1) 媒体库：保留全部条目，只去掉 path+name 完全相同的重复项
    library_roots: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()
    for entry in library_entries:
        root = _root_entry(
            config,
            entry.get("path", ""),
            entry.get("name", ""),
            entry.get("media_type", ""),
            entry.get("media_category", ""),
            entry.get("storage", ""),
            "library",
            allowed_roots,
            entry.get("priority", 999),
        )
        if not root["path"] or root["key"] in seen_keys:
            continue
        seen_keys.add(root["key"])
        library_roots.append(root)
    library_roots.sort(
        key=lambda item: (
            _int(item.get("priority"), 999),
            str(item.get("name") or ""),
            str(item.get("path") or ""),
        )
    )
    roots.extend(library_roots)

    # 2) 用户手工配置的扫描根目录（与已有媒体库同路径的不再重复展示）
    seen_reals: Set[str] = {
        os.path.realpath(root["path"]) for root in roots if root.get("path")
    }
    for text in _text_list(getattr(config, "scan_roots", None)):
        path = _normalize_root_path(text)
        if not path:
            continue
        real = os.path.realpath(path)
        if real in seen_reals:
            continue
        seen_reals.add(real)
        roots.append(
            _root_entry(
                config,
                path,
                os.path.basename(path),
                "",
                "",
                "local",
                "config",
                allowed_roots,
            )
        )

    # 3) 媒体库与手工配置都为空时，回退到“允许的根目录”
    if not roots:
        if allowed_roots:
            warnings.append(FALLBACK_ROOTS_WARNING)
            for text in allowed_roots:
                path = _normalize_root_path(text)
                if not path:
                    continue
                real = os.path.realpath(path)
                if real in seen_reals:
                    continue
                seen_reals.add(real)
                roots.append(
                    _root_entry(
                        config,
                        path,
                        os.path.basename(path),
                        "",
                        "",
                        "local",
                        "allowed_roots",
                        allowed_roots,
                    )
                )
        else:
            message = "未检测到任何可用的扫描目录，请在配置页设置“媒体库扫描根目录”或“允许的根目录”"
            if detect_error:
                message += f"（检测错误：{detect_error}）"
            warnings.append(message)
    elif detect_error:
        warnings.append(f"检测 MoviePilot 媒体库目录失败：{detect_error}")

    # 4) 计算同路径的 shared/aliases（同一物理目录被多个媒体库共用）
    by_real: Dict[str, List[Dict[str, Any]]] = {}
    for root in roots:
        if not root.get("path"):
            continue
        by_real.setdefault(os.path.realpath(root["path"]), []).append(root)
    for root in roots:
        if not root.get("path"):
            continue
        peers = [
            item
            for item in by_real.get(os.path.realpath(root["path"]), [])
            if item is not root
        ]
        root["shared"] = bool(peers)
        own_name = str(root.get("name") or "").strip()
        aliases: List[str] = []
        for peer in peers:
            name = str(peer.get("name") or "").strip()
            if name and name != own_name and name not in aliases:
                aliases.append(name)
        root["aliases"] = aliases
    return roots, warnings


# ---------------------------------------------------------------------------
# 扫描目录条目与结果分组
# ---------------------------------------------------------------------------

def _root_payload_items(roots: Any) -> List[Dict[str, Any]]:
    """把 API 传入的 roots（字符串/对象混合）展开成原始条目列表。"""
    if roots is None:
        return []
    if isinstance(roots, str):
        items: List[Any] = list(normalize_path_list(roots))
    elif isinstance(roots, (list, tuple, set)):
        items = list(roots)
    else:
        items = [roots]
    result: List[Dict[str, Any]] = []
    for item in items:
        if isinstance(item, str):
            # 兼容旧调用：一个字符串里可能包含多行路径
            texts = normalize_path_list(item)
            if len(texts) > 1:
                result.extend({"path": text} for text in texts)
            else:
                result.append({"path": item})
        elif isinstance(item, dict) or hasattr(item, "path"):
            result.append(
                {
                    "path": _entry_field(item, "path"),
                    "name": _entry_field(item, "name"),
                    "media_type": _entry_field(item, "media_type"),
                    "media_category": _entry_field(item, "media_category"),
                    "key": _entry_field(item, "key"),
                }
            )
        else:
            result.extend({"path": text} for text in normalize_path_list(str(item)))
    return result


def _contains_path(parent: str, child: str) -> bool:
    """按完整路径段判断 child 是否位于 parent 内（realpath 兼容符号链接）。"""
    parent_real = os.path.realpath(str(parent or ""))
    child_real = os.path.realpath(str(child or ""))
    if not parent_real or not child_real:
        return False
    if parent_real == child_real:
        return True
    try:
        return os.path.commonpath([parent_real, child_real]) == parent_real
    except ValueError:
        return False


def _match_root(path: str, roots: List[Dict[str, str]]) -> Optional[Dict[str, str]]:
    """在选中 roots 中找包含该文件的“最具体”（最长路径）目录。"""
    best: Optional[Dict[str, str]] = None
    best_length = -1
    for root in roots:
        root_path = str(root.get("path") or "")
        if not root_path or not _contains_path(root_path, path):
            continue
        length = len(os.path.realpath(root_path))
        if length > best_length:
            best = root
            best_length = length
    return best


def _build_groups(
    roots: List[Dict[str, str]],
) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """按选中 roots 的顺序生成分组元数据。

    返回 ``(groups, path -> group 映射)``；同 path 的多个媒体库合并为一个分组，
    显示名由它们的 name 去重后用 ``" / "`` 连接（name 全空时用 basename）。
    """
    groups: List[Dict[str, Any]] = []
    by_path: Dict[str, Dict[str, Any]] = {}
    media_types: Dict[str, List[str]] = {}
    for root in roots:
        path = str(root.get("path") or "")
        if not path:
            continue
        group = by_path.get(path)
        if group is None:
            group = {
                "key": path,
                "label": "",
                "path": path,
                "media_type": "",
                "names": [],
            }
            by_path[path] = group
            media_types[path] = []
            groups.append(group)
        name = str(root.get("name") or "").strip()
        if name and name not in group["names"]:
            group["names"].append(name)
        media_type = str(root.get("media_type") or "").strip()
        if media_type and media_type not in media_types[path]:
            media_types[path].append(media_type)
    for group in groups:
        names = group.get("names") or []
        group["label"] = (
            " / ".join(names)
            if names
            else (os.path.basename(group["path"]) or group["path"])
        )
        group["media_type"] = " / ".join(media_types.get(group["path"]) or [])
    return groups, by_path


def _fallback_group(path: str) -> Dict[str, Any]:
    """匹配不到选中目录时的兜底分组（正常不会发生）。"""
    text = _normalize_root_path(path)
    label = os.path.basename(text) or text
    return {
        "key": text,
        "label": label,
        "path": text,
        "media_type": "",
        "names": [label] if label else [],
    }


def _group_fields(group: Dict[str, Any]) -> Dict[str, str]:
    """把分组元数据转换成结果行上的 group_* 字段。"""
    key = str(group.get("key") or group.get("path") or "")
    label = str(group.get("label") or "").strip() or os.path.basename(key) or key
    return {
        "group_key": key,
        "group_label": label,
        "group_path": key,
        "group_media_type": str(group.get("media_type") or "").strip(),
    }


# ---------------------------------------------------------------------------
# 扫描结果行
# ---------------------------------------------------------------------------

def _file_modify_time(path: str) -> int:
    """返回文件修改时间（unix 秒）；stat 失败时回退 0。"""
    try:
        return int(os.stat(path).st_mtime)
    except (OSError, ValueError):
        return 0


def _summary_row(
    summary: MediaSummary,
    path: str,
    group: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """把媒体摘要转成前端表格行（字段顺序与契约一致）。"""
    source = str(path or getattr(summary, "path", "") or "")
    codec = normalize_codec(getattr(summary, "codec", ""))
    width = _int(getattr(summary, "width", 0))
    height = _int(getattr(summary, "height", 0))
    bit_rate = _int(getattr(summary, "bit_rate", 0))
    size = _int(getattr(summary, "size", 0))
    modify_time = _file_modify_time(source)
    duration = _float(getattr(summary, "duration", 0))
    category = resolution_class(width, height)
    fps_value = getattr(summary, "fps", None)
    try:
        fps = float(fps_value) if fps_value is not None else None
    except (TypeError, ValueError):
        fps = None
    group_fields = _group_fields(group or {})
    return {
        "path": source,
        "name": os.path.basename(source),
        "directory": os.path.dirname(source),
        "width": width,
        "height": height,
        "resolution": f"{width}x{height}" if width and height else "-",
        "resolution_class": category,
        "resolution_label": RESOLUTION_LABELS.get(category, category),
        "fps": fps,
        "fps_text": str(getattr(summary, "fps_text", "-") or "-"),
        "bit_rate": bit_rate,
        "bit_rate_text": format_bitrate(bit_rate),
        "size": size,
        "size_text": format_size(size),
        "modify_time": modify_time,
        "duration": round(duration, 3),
        "duration_text": format_duration(duration),
        "codec": codec,
        "codec_label": CODEC_LABELS.get(codec, CODEC_LABELS["other"]),
        "bit_depth": _int(getattr(summary, "bit_depth", 8), 8),
        "hdr": bool(getattr(summary, "hdr", False)),
        "container": str(getattr(summary, "container", "") or ""),
        **group_fields,
    }


def _row_sort_key(row: Dict[str, Any]) -> Tuple[int, int, str]:
    """分组内 rows 排序：分辨率 rank 降序 → 码率降序 → 路径升序。"""
    return (
        -RESOLUTION_RANKS.get(str(row.get("resolution_class") or "sd"), 0),
        -_int(row.get("bit_rate")),
        str(row.get("path") or ""),
    )


def _dedupe_roots(paths: List[str]) -> List[str]:
    """按 realpath 去重并去掉嵌套（一个根目录位于另一个内部时只保留外层）。"""
    unique: List[str] = []
    seen: Set[str] = set()
    for path in paths:
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        unique.append(path)

    outer: List[str] = []
    for path in unique:
        real = os.path.realpath(path)
        nested = False
        for other in unique:
            if other == path:
                continue
            other_real = os.path.realpath(other)
            if other_real == real:
                continue
            try:
                common = os.path.commonpath([real, other_real])
            except ValueError:
                continue
            if common == other_real and common != real:
                nested = True
                break
        if not nested:
            outer.append(path)
    return outer


# ---------------------------------------------------------------------------
# 扫描器
# ---------------------------------------------------------------------------

class MediaScanner:
    """单实例媒体库扫描器：后台线程收集 + 并发 ffprobe + 快照进度。"""

    def __init__(
        self,
        config_getter: Callable[[], PluginConfig],
        log: Any = None,
        probe_func: Optional[Callable[..., Tuple[Optional[MediaSummary], str]]] = None,
        workers: int = SCAN_WORKERS,
    ) -> None:
        self._config_getter = config_getter
        self._log = log or _default_log()
        self._probe_func = probe_func or probe_summary
        self._workers = max(1, min(32, _int(workers, SCAN_WORKERS) or SCAN_WORKERS))
        self._lock = threading.RLock()
        self._state: Optional[Dict[str, Any]] = None
        self._thread: Optional[threading.Thread] = None
        self._cancel_event: Optional[threading.Event] = None
        # realpath -> (mtime_ns, size, MediaSummary)
        self._cache: Dict[str, Tuple[int, int, MediaSummary]] = {}

    # ------------------------------------------------------------------
    # 日志
    # ------------------------------------------------------------------
    def _log_message(self, level: str, message: str) -> None:
        try:
            getattr(self._log, level)(message)
        except Exception:
            pass

    def _config(self) -> PluginConfig:
        try:
            config = self._config_getter()
            if config is not None:
                return config
        except Exception as err:
            self._log_message("warning", f"读取插件配置失败：{err}")
        return PluginConfig()

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    @property
    def running(self) -> bool:
        with self._lock:
            return bool(self._state and self._state.get("status") == "running")

    def start(self, roots: Any, filters: Any = None) -> Dict[str, Any]:
        """开始一次后台扫描；已有运行中的扫描时返回失败。"""
        if self.running:
            return {
                "success": False,
                "scan_id": "",
                "message": "已有扫描任务正在运行，请先取消或等待完成",
                "scan": self.status()["scan"],
            }

        try:
            if isinstance(filters, ScanFilters):
                scan_filters = filters
            else:
                scan_filters = ScanFilters.from_dict(filters)
        except ValueError as err:
            return {
                "success": False,
                "scan_id": "",
                "message": f"筛选条件无效：{err}",
                "scan": None,
            }

        warnings: List[str] = []
        valid_roots = self._prepare_roots(roots, warnings)
        if not valid_roots:
            message = "没有可扫描的有效路径"
            if warnings:
                message += "：" + "；".join(warnings[:5])
            return {
                "success": False,
                "scan_id": "",
                "message": message,
                "scan": None,
            }

        config = self._config()
        scan_id = uuid.uuid4().hex[:6]
        cancel_event = threading.Event()
        groups, _ = _build_groups(valid_roots)
        state: Dict[str, Any] = {
            "id": scan_id,
            "status": "running",
            "phase": "collecting",
            "message": "正在收集视频文件",
            "roots": [dict(root) for root in valid_roots],
            "groups": groups,
            "filters": scan_filters.to_dict(),
            "filters_text": scan_filters.describe(),
            "total": 0,
            "scanned": 0,
            "matched": 0,
            "failed": 0,
            "truncated": False,
            "results_truncated": False,
            "cancel_requested": False,
            "started_at": _now(),
            "finished_at": None,
            "current_path": "",
            "warnings": list(warnings),
            "errors": [],
            "rows": [],
        }
        thread = threading.Thread(
            target=self._run,
            args=(scan_id, config, valid_roots, scan_filters, cancel_event),
            name=f"VideoTranscoder-Scan-{scan_id}",
            daemon=True,
        )
        with self._lock:
            # 二次检查：并发 start 时只允许一个成功
            if self._state and self._state.get("status") == "running":
                return {
                    "success": False,
                    "scan_id": "",
                    "message": "已有扫描任务正在运行，请先取消或等待完成",
                    "scan": self.status()["scan"],
                }
            self._state = state
            self._thread = thread
            self._cancel_event = cancel_event
            thread.start()
            snapshot = self._snapshot_locked(include_rows=False)

        self._log_message(
            "info",
            f"媒体库扫描开始：{len(valid_roots)} 个目录，筛选条件 {scan_filters.describe()}",
        )
        return {
            "success": True,
            "scan_id": scan_id,
            "message": f"扫描已开始：{len(valid_roots)} 个目录",
            "scan": snapshot,
        }

    def status(self, scan_id: str = "", include_rows: bool = False) -> Dict[str, Any]:
        """返回最近一次（或指定 id 的）扫描快照。"""
        with self._lock:
            if self._state is None:
                return {"success": True, "scan": None, "message": "尚未开始扫描"}
            current_id = str(self._state.get("id") or "")
            if scan_id and str(scan_id) != current_id:
                return {"success": False, "scan": None, "message": "扫描任务不存在"}
            return {
                "success": True,
                "scan": self._snapshot_locked(include_rows=bool(include_rows)),
                "message": "",
            }

    def cancel(self, scan_id: str = "") -> Dict[str, Any]:
        """请求取消正在运行的扫描。"""
        with self._lock:
            if self._state is None:
                return {"success": False, "message": "尚未开始扫描"}
            target_id = str(scan_id or "")
            if target_id and target_id != str(self._state.get("id") or ""):
                return {"success": False, "message": "扫描任务不存在"}
            if self._state.get("status") != "running":
                return {"success": False, "message": "扫描已结束"}
            self._state["cancel_requested"] = True
            if self._cancel_event is not None:
                self._cancel_event.set()
        self._log_message("info", "媒体库扫描收到取消请求")
        return {"success": True, "message": "正在停止扫描"}

    def stop(self) -> None:
        """插件停止时取消扫描并短暂等待线程退出。"""
        with self._lock:
            state = self._state
            thread = self._thread
            if state is not None and state.get("status") == "running":
                state["cancel_requested"] = True
                if self._cancel_event is not None:
                    self._cancel_event.set()
        if thread is not None and thread.is_alive():
            thread.join(timeout=2.0)
        with self._lock:
            state = self._state
            if state is not None and state.get("status") == "running":
                # 线程未能在等待时间内退出（例如 ffprobe 卡住）：直接收尾
                state["status"] = "cancelled"
                state["message"] = "插件已停止，扫描中断"
                state["finished_at"] = _now()
                state["cancel_requested"] = False
                self._sort_rows_locked(state)
            self._thread = None
        self._log_message("info", "媒体库扫描器已停止")

    # ------------------------------------------------------------------
    # 内部：状态更新
    # ------------------------------------------------------------------
    def _update(self, scan_id: str, **changes: Any) -> bool:
        with self._lock:
            state = self._state
            if (
                state is None
                or state.get("id") != scan_id
                or state.get("status") != "running"
            ):
                return False
            state.update(changes)
            return True

    def _add_warning(self, scan_id: str, message: str) -> bool:
        with self._lock:
            state = self._state
            if (
                state is None
                or state.get("id") != scan_id
                or state.get("status") != "running"
            ):
                return False
            warnings = state.setdefault("warnings", [])
            if message not in warnings:
                warnings.append(message)
            return True

    def _is_active(self, scan_id: str, cancel_event: threading.Event) -> bool:
        if cancel_event.is_set():
            return False
        with self._lock:
            state = self._state
            return bool(
                state is not None
                and state.get("id") == scan_id
                and state.get("status") == "running"
            )

    def _finish(self, scan_id: str, status_value: str, message: str) -> None:
        with self._lock:
            state = self._state
            if (
                state is None
                or state.get("id") != scan_id
                or state.get("status") != "running"
            ):
                return
            state["status"] = status_value
            state["message"] = message
            state["finished_at"] = _now()
            state["cancel_requested"] = False
            self._sort_rows_locked(state)
        if status_value == "failed":
            self._log_message("error", message)
        else:
            self._log_message("info", message)

    @staticmethod
    def _sort_rows_locked(state: Dict[str, Any]) -> None:
        """按分组顺序（选中 roots 顺序）排序，组内保持原排序规则。"""
        rows = state.get("rows") or []
        group_order: Dict[str, int] = {}
        for index, group in enumerate(state.get("groups") or []):
            key = str(group.get("key") or "")
            if key and key not in group_order:
                group_order[key] = index
        fallback = len(group_order)
        rows.sort(
            key=lambda row: (
                group_order.get(str(row.get("group_key") or ""), fallback),
                *_row_sort_key(row),
            )
        )

    def _snapshot_locked(self, include_rows: bool) -> Dict[str, Any]:
        state = self._state or {}
        data: Dict[str, Any] = {
            key: copy.deepcopy(value) for key, value in state.items() if key != "rows"
        }
        status_value = str(data.get("status") or "")
        data["status_text"] = SCAN_STATUS_TEXT.get(status_value, status_value)
        started = _float(data.get("started_at"))
        finished = _float(data.get("finished_at"))
        elapsed = ((finished or _now()) - started) if started else 0.0
        data["elapsed"] = round(max(0.0, elapsed), 1)
        total = _int(data.get("total"))
        scanned = _int(data.get("scanned"))
        if status_value == "completed":
            progress = 100.0
        elif total > 0:
            progress = min(100.0, scanned * 100.0 / total)
        else:
            progress = 0.0
        data["progress"] = round(progress, 1)
        # 分组统计数（前端也可从 rows 自行计算；这里给出便于直接展示）
        group_counts: Dict[str, int] = {}
        for row in state.get("rows") or []:
            key = str(row.get("group_key") or "")
            group_counts[key] = group_counts.get(key, 0) + 1
        groups = data.get("groups")
        if isinstance(groups, list):
            for group in groups:
                if isinstance(group, dict):
                    group["count"] = group_counts.get(str(group.get("key") or ""), 0)
        if include_rows or status_value != "running":
            data["rows"] = copy.deepcopy(state.get("rows") or [])
        else:
            data["rows"] = []
        return data

    # ------------------------------------------------------------------
    # 内部：扫描目录准备
    # ------------------------------------------------------------------
    @staticmethod
    def _prepare_roots(roots: Any, warnings: List[str]) -> List[Dict[str, str]]:
        """把 API 传入的字符串/对象 roots 规范成去重后的目录条目列表。

        条目字段：``path/name/media_type/media_category/key``；只去掉 path+name
        完全相同的重复项，同 path 不同 name（多个媒体库共用目录）保留多条。
        """
        valid: List[Dict[str, str]] = []
        seen: Set[Tuple[str, str]] = set()
        for payload in _root_payload_items(roots):
            raw = str(payload.get("path") or "").strip()
            if not raw:
                warnings.append("跳过无效路径：路径为空")
                continue
            path = os.path.expanduser(raw)
            if not os.path.isabs(path):
                warnings.append(f"跳过无效路径 {raw}：必须是绝对路径")
                continue
            path = os.path.normpath(path)
            if os.path.isdir(path):
                pass
            elif os.path.isfile(path):
                if not is_video_file(os.path.basename(path)):
                    warnings.append(f"跳过无效路径 {raw}：不是常见的视频文件")
                    continue
            else:
                warnings.append(f"跳过无效路径 {raw}：路径不存在")
                continue
            raw_name = payload.get("name")
            name = os.path.basename(path) if raw_name is None else str(raw_name).strip()
            media_type = str(payload.get("media_type") or "").strip()
            media_category = str(payload.get("media_category") or "").strip()
            dedupe_key = (path, name)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            key = str(payload.get("key") or "").strip() or _root_key(path, name)
            valid.append(
                {
                    "path": path,
                    "name": name,
                    "media_type": media_type,
                    "media_category": media_category,
                    "key": key,
                }
            )
        return valid

    # ------------------------------------------------------------------
    # 内部：线程主流程
    # ------------------------------------------------------------------
    def _run(
        self,
        scan_id: str,
        config: PluginConfig,
        roots: List[Dict[str, str]],
        filters: ScanFilters,
        cancel_event: threading.Event,
    ) -> None:
        try:
            collected = self._collect(scan_id, config, roots, filters, cancel_event)
            if collected is None:
                self._finish(scan_id, "cancelled", "扫描已取消")
                return
            candidates, row_groups = collected
            if cancel_event.is_set():
                self._finish(scan_id, "cancelled", "扫描已取消")
                return
            if not self._update(
                scan_id,
                phase="probing",
                message=f"正在探测 {len(candidates)} 个视频",
                total=len(candidates),
                current_path="",
            ):
                return
            self._probe_all(
                scan_id, config, candidates, filters, cancel_event, row_groups
            )
        except Exception as err:  # pragma: no cover - 防御性兜底
            self._log_message("error", f"媒体库扫描异常：{err}")
            self._finish(scan_id, "failed", f"扫描失败：{_safe_text(err, 200)}")

    def _collect(
        self,
        scan_id: str,
        config: PluginConfig,
        roots: List[Dict[str, str]],
        filters: ScanFilters,
        cancel_event: threading.Event,
    ) -> Optional[Tuple[List[str], Dict[str, Dict[str, Any]]]]:
        """收集候选视频文件并分配所属分组；取消或状态失效时返回 ``None``。"""
        suffix = str(getattr(config, "filename_suffix", "") or "")
        keyword = filters.keyword.casefold() if filters.keyword else ""
        # 实际遍历目录：按 realpath 去重 + 去掉嵌套（只走外层，避免重复扫描）
        walk_roots = _dedupe_roots(
            [str(root.get("path") or "") for root in roots if root.get("path")]
        )
        _groups, group_map = _build_groups(roots)
        candidates: List[str] = []
        row_groups: Dict[str, Dict[str, Any]] = {}
        seen: Set[str] = set()
        truncated = False

        for walk_root in walk_roots:
            if not self._is_active(scan_id, cancel_event):
                return None
            if os.path.isfile(walk_root):
                # 文件根目录：直接作为候选（后缀在路径校验阶段已确认）
                files = (walk_root,)
            elif os.path.isdir(walk_root):
                files = iter_video_files(walk_root, exclude_suffix=suffix)
            else:
                continue
            fallback_group = group_map.get(_normalize_root_path(walk_root)) or _fallback_group(
                walk_root
            )
            for item in files:
                if not self._is_active(scan_id, cancel_event):
                    return None
                text = str(item)
                if keyword and keyword not in text.casefold():
                    continue
                real = os.path.realpath(text)
                if real in seen:
                    continue
                seen.add(real)
                if len(candidates) >= SCAN_MAX_FILES:
                    truncated = True
                    break
                # 分组：选中 roots 中“最具体”（最长）的包含目录；找不到时用遍历目录
                matched = _match_root(text, roots)
                group = group_map.get(str(matched.get("path") or "")) if matched else None
                row_groups[text] = group or fallback_group
                candidates.append(text)
            if truncated:
                break

        if truncated:
            self._add_warning(
                scan_id,
                f"视频文件数已超过单次扫描上限（{SCAN_MAX_FILES} 个），仅扫描前 {SCAN_MAX_FILES} 个",
            )
            if not self._update(scan_id, truncated=True):
                return None
        return candidates, row_groups

    def _probe_one(
        self, ffprobe_path: str, path: str, timeout: float
    ) -> Tuple[str, Optional[MediaSummary], str]:
        """探测单个文件（优先命中内存缓存）；返回 (path, summary, error)。"""
        key = os.path.realpath(path)
        mtime_ns = 0
        size = 0
        try:
            stat_result = os.stat(path)
            mtime_ns = int(
                getattr(stat_result, "st_mtime_ns", 0)
                or int(stat_result.st_mtime * 1_000_000_000)
            )
            size = int(stat_result.st_size)
        except OSError:
            pass
        with self._lock:
            cached = self._cache.get(key)
            if cached is not None and cached[0] == mtime_ns and cached[1] == size:
                return path, cached[2], ""
        try:
            summary, error = self._probe_func(ffprobe_path, path, timeout=timeout)
        except Exception as err:  # 注入的探测函数异常不应中断整个扫描
            return path, None, f"探测视频信息失败：{_safe_text(err, 300)}"
        if summary is None:
            return path, None, error or "读取视频信息失败"
        with self._lock:
            if len(self._cache) >= CACHE_MAX_ENTRIES:
                self._cache.clear()
            self._cache[key] = (mtime_ns, size, summary)
        return path, summary, ""

    def _probe_all(
        self,
        scan_id: str,
        config: PluginConfig,
        candidates: List[str],
        filters: ScanFilters,
        cancel_event: threading.Event,
        row_groups: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> None:
        """并发探测候选文件并按筛选条件收集结果行。"""
        row_groups = row_groups or {}
        ffprobe_path = str(getattr(config, "effective_ffprobe", "") or "ffprobe")
        probe_timeout = float(SCAN_PROBE_TIMEOUT)
        match_limit = int(SCAN_MAX_RESULTS)
        executor = ThreadPoolExecutor(
            max_workers=self._workers, thread_name_prefix="VideoTranscoder-Probe"
        )
        iterator = iter(candidates)
        in_flight: Set[Future] = set()
        exhausted = False
        cancelled = False
        results_truncated = False
        try:
            while True:
                if cancel_event.is_set():
                    cancelled = True
                    break
                # 补满在途任务（最多 2 倍并发数，避免为超大列表一次性创建 Future）
                while not exhausted and len(in_flight) < self._workers * 2:
                    try:
                        path = next(iterator)
                    except StopIteration:
                        exhausted = True
                        break
                    in_flight.add(
                        executor.submit(self._probe_one, ffprobe_path, path, probe_timeout)
                    )
                if not in_flight:
                    break
                done, pending = wait(
                    in_flight, timeout=0.2, return_when=FIRST_COMPLETED
                )
                in_flight = set(pending)
                if not done:
                    continue
                stop = False
                for future in done:
                    if cancel_event.is_set():
                        cancelled = True
                        stop = True
                        break
                    try:
                        path, summary, error = future.result()
                    except Exception as err:  # pragma: no cover - 防御性兜底
                        path, summary, error = "", None, _safe_text(err, 200)
                    if not path:
                        continue
                    with self._lock:
                        state = self._state
                        if (
                            state is None
                            or state.get("id") != scan_id
                            or state.get("status") != "running"
                        ):
                            stop = True
                            break
                        state["scanned"] = _int(state.get("scanned")) + 1
                        state["current_path"] = path
                        if summary is None:
                            state["failed"] = _int(state.get("failed")) + 1
                            errors = state.setdefault("errors", [])
                            if len(errors) < MAX_ERROR_SAMPLES:
                                errors.append(
                                    {
                                        "path": path,
                                        "message": error or "读取视频信息失败",
                                    }
                                )
                        elif filters.matches(summary):
                            state["matched"] = _int(state.get("matched")) + 1
                            state.setdefault("rows", []).append(
                                _summary_row(summary, path, row_groups.get(path))
                            )
                            if _int(state.get("matched")) >= match_limit:
                                state["results_truncated"] = True
                                results_truncated = True
                                stop = True
                                # 同一批次里可能还有已完成的结果，达到上限后立即停止处理，
                                # 避免并发下 matched 超过 SCAN_MAX_RESULTS
                                break
                if stop:
                    break
        finally:
            # 取消/达到上限时不再等待在途探测，立即释放扫描线程
            executor.shutdown(wait=False, cancel_futures=True)

        if cancelled or cancel_event.is_set():
            self._finish(scan_id, "cancelled", "扫描已取消")
            return
        if results_truncated:
            self._add_warning(
                scan_id,
                f"匹配结果已达到上限（{match_limit} 个），已停止继续探测",
            )
        self._finish_completed(scan_id)

    def _finish_completed(self, scan_id: str) -> None:
        with self._lock:
            state = self._state
            if (
                state is None
                or state.get("id") != scan_id
                or state.get("status") != "running"
            ):
                return
            total = _int(state.get("total"))
            matched = _int(state.get("matched"))
            failed = _int(state.get("failed"))
            if total <= 0:
                message = "扫描完成：未找到视频文件"
            else:
                message = f"扫描完成：共 {total} 个视频，匹配 {matched} 个"
                if failed:
                    message += f"，探测失败 {failed} 个"
            state["status"] = "completed"
            state["message"] = message
            state["finished_at"] = _now()
            state["cancel_requested"] = False
            self._sort_rows_locked(state)
        self._log_message("info", message)

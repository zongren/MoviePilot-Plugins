"""VideoTranscoder 媒体库扫描与筛选测试（纯标准库，不依赖 MoviePilot/GPU）。

``MediaScanner`` 通过注入 fake ``probe_func`` 探测临时目录里的“视频”文件，因此
不需要真实 ffmpeg/GPU；本机有 ffmpeg/ffprobe 时额外跑一个真实探测的集成用例。

运行：``python3 plugins.v2/videotranscoder/tests/test_scanner.py``
"""

from __future__ import annotations

import contextlib
import copy
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from unittest import mock

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

import scanner  # noqa: E402
from config import PluginConfig  # noqa: E402
from media import MediaSummary, probe_summary  # noqa: E402
from scanner import (  # noqa: E402
    CODEC_LABELS,
    RESOLUTION_LABELS,
    RESOLUTION_RANKS,
    MediaScanner,
    ScanFilters,
    detect_library_roots,
    normalize_codec,
    resolution_class,
    resolution_rank,
)

# 契约要求的 rows 字段集合（v1.2.2 起增加分组字段；修改时间列增加 modify_time）
ROW_FIELDS = {
    "path", "name", "directory", "width", "height", "resolution",
    "resolution_class", "resolution_label", "fps", "fps_text",
    "bit_rate", "bit_rate_text", "size", "size_text", "modify_time", "duration",
    "duration_text", "codec", "codec_label", "bit_depth", "hdr", "container",
    "group_key", "group_label", "group_path", "group_media_type",
}


# ---------------------------------------------------------------------------
# 测试辅助
# ---------------------------------------------------------------------------

def make_summary(
    path: str = "",
    width: int = 1920,
    height: int = 1080,
    codec: str = "h264",
    fps: float = 30.0,
    bit_rate: int = 5_000_000,
    hdr: bool = False,
    size: int = 1024,
    duration: float = 2.0,
    bit_depth: int = 8,
    container: str = "mkv",
) -> MediaSummary:
    return MediaSummary(
        path=path,
        width=width,
        height=height,
        codec=codec,
        fps=fps,
        fps_text="-" if fps is None else str(fps),
        bit_rate=bit_rate,
        video_bit_rate=bit_rate,
        size=size,
        duration=duration,
        bit_depth=bit_depth,
        hdr=hdr,
        container=container,
    )


class FakeProbe:
    """可注入的轻量探测函数：按文件名返回预置摘要/错误，可延迟或阻塞。"""

    def __init__(self, media=None, errors=None, delay=0.0, gate=None):
        self.media = dict(media or {})
        self.errors = dict(errors or {})
        self.delay = float(delay)
        self.gate = gate
        self.calls = []
        self._lock = threading.Lock()

    def __call__(self, ffprobe_path, path, timeout=None):
        with self._lock:
            self.calls.append(str(path))
        if self.gate is not None:
            self.gate.wait(timeout=5.0)
        if self.delay:
            time.sleep(self.delay)
        name = os.path.basename(str(path))
        if name in self.errors:
            return None, self.errors[name]
        summary = self.media.get(name)
        if summary is None:
            return None, f"测试未提供媒体信息：{name}"
        result = copy.copy(summary)
        result.path = str(path)
        return result, ""


def _new_module(name: str, **attrs) -> types.ModuleType:
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    return module


@contextlib.contextmanager
def patched_modules(modules):
    """临时向 sys.modules 注入假模块（模拟 MoviePilot 环境），退出时恢复。"""
    sentinel = object()
    saved = {}
    try:
        for name, module in modules.items():
            saved[name] = sys.modules.get(name, sentinel)
            sys.modules[name] = module
        yield
    finally:
        for name, previous in saved.items():
            if previous is sentinel:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = previous


def moviepilot_modules(helper_class):
    """构造 v3 媒体库目录助手的假模块树。"""
    return {
        "app": _new_module("app", __path__=[]),
        "app.application": _new_module("app.application", __path__=[]),
        "app.application.directory": _new_module(
            "app.application.directory", DirectoryHelper=helper_class
        ),
    }


class ScannerTestBase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="videotranscoder-scan-")
        self.root = pathlib.Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_videos(self, *names, directory=None):
        """创建一批占位视频文件，返回路径列表。"""
        target = pathlib.Path(directory or self.root)
        target.mkdir(parents=True, exist_ok=True)
        paths = []
        for name in names:
            path = target / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"video-" + name.encode())
            paths.append(path)
        return paths

    def make_config(self, **overrides) -> PluginConfig:
        values = {"allowed_roots": [str(self.root)]}
        values.update(overrides)
        return PluginConfig.from_dict(values)

    @staticmethod
    def root_entry(path, name=None, media_type="", media_category=""):
        """构造扫描状态里的 roots 对象（与 _prepare_roots 输出一致）。"""
        text = os.path.normpath(str(path))
        label = os.path.basename(text) if name is None else name
        key = f"{text}::{label}" if label else text
        return {
            "path": text,
            "name": label,
            "media_type": media_type,
            "media_category": media_category,
            "key": key,
        }

    def new_scanner(self, probe, workers=2, config=None) -> MediaScanner:
        instance = MediaScanner(
            lambda: config or self.make_config(),
            probe_func=probe,
            workers=workers,
        )
        self.addCleanup(instance.stop)
        return instance

    def wait_finished(self, instance, timeout=10.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            result = instance.status(include_rows=True)
            scan = result.get("scan")
            if scan and scan.get("status") != "running":
                return scan
            time.sleep(0.01)
        self.fail("扫描未在限定时间内结束")

    def start_and_wait(self, instance, roots, filters=None):
        result = instance.start(roots, filters)
        self.assertTrue(result.get("success"), result.get("message"))
        return self.wait_finished(instance)


# ---------------------------------------------------------------------------
# 分辨率分类
# ---------------------------------------------------------------------------

class ResolutionTest(unittest.TestCase):
    def test_classification_table(self):
        cases = [
            ((3840, 2160), "2160p", 5, "4K"),
            ((4096, 2160), "2160p", 5, "4K"),
            ((3840, 1600), "2160p", 5, "4K"),   # 宽银幕 4K
            ((3840, 1080), "2160p", 5, "4K"),   # 长边兜底
            ((2560, 1440), "1440p", 4, "2K"),
            ((2960, 1000), "1440p", 4, "2K"),
            ((1920, 1080), "1080p", 3, "1080p"),
            ((1440, 1080), "1080p", 3, "1080p"),  # 4:3 1080p
            ((1920, 800), "1080p", 3, "1080p"),   # 宽银幕 1080p
            ((1080, 1920), "1080p", 3, "1080p"),  # 竖屏
            ((1280, 720), "720p", 2, "720p"),
            ((720, 1280), "720p", 2, "720p"),
            ((854, 480), "480p", 1, "480p"),
            ((720, 480), "480p", 1, "480p"),
            ((640, 360), "sd", 0, "SD"),
            ((640, 480), "480p", 1, "480p"),
            ((0, 0), "sd", 0, "SD"),
        ]
        for (width, height), expected_class, expected_rank, expected_label in cases:
            with self.subTest(width=width, height=height):
                result = resolution_class(width, height)
                self.assertEqual(result, expected_class)
                self.assertEqual(resolution_rank(width, height), expected_rank)
                self.assertEqual(RESOLUTION_LABELS[result], expected_label)

    def test_rank_table(self):
        self.assertEqual(
            RESOLUTION_RANKS,
            {"sd": 0, "480p": 1, "720p": 2, "1080p": 3, "1440p": 4, "2160p": 5},
        )
        self.assertEqual(CODEC_LABELS["hevc"], "H.265 / HEVC")
        self.assertEqual(CODEC_LABELS["other"], "其他")

    def test_normalize_codec(self):
        self.assertEqual(normalize_codec("hevc"), "hevc")
        self.assertEqual(normalize_codec("h265"), "hevc")
        self.assertEqual(normalize_codec("h264"), "h264")
        self.assertEqual(normalize_codec("AV1"), "av1")
        self.assertEqual(normalize_codec("vp9"), "vp9")
        self.assertEqual(normalize_codec("mpeg4"), "other")
        self.assertEqual(normalize_codec(""), "other")


# ---------------------------------------------------------------------------
# 筛选条件
# ---------------------------------------------------------------------------

class ScanFiltersTest(unittest.TestCase):
    def test_defaults(self):
        filters = ScanFilters.from_dict(None)
        self.assertEqual(filters.to_dict(), ScanFilters().to_dict())
        self.assertEqual(filters.describe(), "不限")
        self.assertTrue(filters.matches(make_summary()))

    def test_aliases_and_normalization(self):
        filters = ScanFilters.from_dict(
            {"min_resolution": "4K", "max_resolution": "4k"}
        )
        self.assertEqual(filters.min_resolution, "2160p")
        self.assertEqual(filters.max_resolution, "2160p")
        self.assertEqual(
            ScanFilters.from_dict({"max_resolution": "2k"}).max_resolution, "1440p"
        )
        self.assertEqual(
            ScanFilters.from_dict({"min_resolution": "1080"}).min_resolution, "1080p"
        )
        self.assertEqual(
            ScanFilters.from_dict({"max_resolution": "720"}).max_resolution, "720p"
        )
        self.assertEqual(
            ScanFilters.from_dict({"min_resolution": "any"}).min_resolution, "any"
        )
        # 字符串形式的数字与编码也能解析
        filters = ScanFilters.from_dict(
            {"min_fps": "24", "min_bitrate": "10", "codecs": "hevc, av1"}
        )
        self.assertEqual(filters.min_fps, 24.0)
        self.assertEqual(filters.min_bitrate, 10.0)
        self.assertEqual(filters.codecs, ["hevc", "av1"])

    def test_invalid_values_raise(self):
        cases = [
            {"min_resolution": "8k"},
            {"max_resolution": "sd"},
            {"min_fps": -1},
            {"min_fps": 0},
            {"max_fps": 300},
            {"min_bitrate": -0.1},
            {"min_fps": 60, "max_fps": 30},
            {"min_bitrate": 20, "max_bitrate": 10},
            {"min_resolution": "2160p", "max_resolution": "720p"},
            {"codecs": ["h264", "h266"]},
            {"codecs": "bogus"},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    ScanFilters.from_dict(payload)
        with self.assertRaises(ValueError):
            ScanFilters.from_dict("not-a-dict")

    def test_matches_resolution_range(self):
        filters = ScanFilters.from_dict({"min_resolution": "2160p"})
        self.assertTrue(filters.matches(make_summary(width=3840, height=1600)))
        self.assertFalse(filters.matches(make_summary(width=1920, height=1080)))
        filters = ScanFilters.from_dict({"max_resolution": "1080p"})
        self.assertTrue(filters.matches(make_summary(width=1920, height=1080)))
        self.assertFalse(filters.matches(make_summary(width=2560, height=1440)))
        filters = ScanFilters.from_dict(
            {"min_resolution": "720p", "max_resolution": "1080p"}
        )
        self.assertTrue(filters.matches(make_summary(width=1920, height=800)))
        self.assertFalse(filters.matches(make_summary(width=3840, height=2160)))
        self.assertFalse(filters.matches(make_summary(width=640, height=360)))

    def test_matches_fps_range(self):
        filters = ScanFilters.from_dict({"min_fps": 50})
        self.assertTrue(filters.matches(make_summary(fps=59.94)))
        self.assertFalse(filters.matches(make_summary(fps=30.0)))
        # 帧率未知时不匹配任何帧率范围
        self.assertFalse(filters.matches(make_summary(fps=None)))
        filters = ScanFilters.from_dict({"max_fps": 24})
        self.assertTrue(filters.matches(make_summary(fps=23.976)))
        self.assertFalse(filters.matches(make_summary(fps=30.0)))
        self.assertFalse(filters.matches(make_summary(fps=None)))

    def test_matches_bitrate_range(self):
        # Mbps -> bps
        filters = ScanFilters.from_dict({"min_bitrate": 10})
        self.assertTrue(filters.matches(make_summary(bit_rate=10_000_000)))
        self.assertFalse(filters.matches(make_summary(bit_rate=9_999_999)))
        filters = ScanFilters.from_dict({"max_bitrate": 10})
        self.assertTrue(filters.matches(make_summary(bit_rate=10_000_000)))
        self.assertFalse(filters.matches(make_summary(bit_rate=10_000_001)))
        filters = ScanFilters.from_dict({"min_bitrate": 5, "max_bitrate": 20})
        self.assertTrue(filters.matches(make_summary(bit_rate=15_000_000)))
        self.assertFalse(filters.matches(make_summary(bit_rate=20_000_001)))

    def test_matches_codec_hdr_keyword(self):
        filters = ScanFilters.from_dict({"codecs": ["hevc", "other"]})
        self.assertTrue(filters.matches(make_summary(codec="hevc")))
        self.assertTrue(filters.matches(make_summary(codec="mpeg4")))
        self.assertFalse(filters.matches(make_summary(codec="h264")))
        self.assertTrue(ScanFilters().matches(make_summary(codec="mpeg4")))

        filters = ScanFilters.from_dict({"hdr_only": True})
        self.assertTrue(filters.matches(make_summary(hdr=True)))
        self.assertFalse(filters.matches(make_summary(hdr=False)))

        filters = ScanFilters.from_dict({"keyword": "SHOW"})
        self.assertTrue(filters.matches(make_summary(path="/media/Show/S01.mkv")))
        self.assertFalse(filters.matches(make_summary(path="/media/Movie/a.mkv")))

    def test_matches_combination(self):
        filters = ScanFilters.from_dict(
            {
                "min_resolution": "2160p",
                "min_bitrate": 10,
                "codecs": ["hevc"],
                "hdr_only": True,
                "keyword": "movie",
            }
        )
        good = make_summary(
            path="/media/Movies/a.mkv",
            width=3840,
            height=2160,
            codec="hevc",
            bit_rate=20_000_000,
            hdr=True,
        )
        self.assertTrue(filters.matches(good))
        for change in (
            {"width": 1920, "height": 1080},
            {"bit_rate": 1_000_000},
            {"codec": "h264"},
            {"hdr": False},
            {"path": "/media/TV/a.mkv"},
        ):
            bad = copy.copy(good)
            for key, value in change.items():
                setattr(bad, key, value)
            with self.subTest(change=change):
                self.assertFalse(filters.matches(bad))

    def test_describe(self):
        self.assertEqual(
            ScanFilters.from_dict(
                {"min_resolution": "2160p", "min_bitrate": 10}
            ).describe(),
            "分辨率≥2160p；码率≥10Mbps",
        )
        self.assertIn("≤1080p", ScanFilters.from_dict({"max_resolution": "1080p"}).describe())
        self.assertIn("帧率≥50fps", ScanFilters.from_dict({"min_fps": 50}).describe())
        self.assertIn("仅 HDR", ScanFilters.from_dict({"hdr_only": True}).describe())
        self.assertIn("关键词", ScanFilters.from_dict({"keyword": "show"}).describe())
        self.assertIn(
            "H.265 / HEVC", ScanFilters.from_dict({"codecs": ["hevc"]}).describe()
        )


# ---------------------------------------------------------------------------
# 媒体库目录检测
# ---------------------------------------------------------------------------

class DetectLibraryRootsTest(ScannerTestBase):
    def test_fallback_to_allowed_roots(self):
        movies = self.root / "Movies"
        movies.mkdir()
        config = self.make_config()
        roots, warnings = detect_library_roots(config)
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]["source"], "allowed_roots")
        self.assertEqual(roots[0]["path"], str(self.root))
        self.assertTrue(roots[0]["allowed"])
        self.assertTrue(roots[0]["exists"])
        self.assertIn("未检测到 MoviePilot 媒体库目录", "；".join(warnings))

    def test_use_config_scan_roots(self):
        movies = self.root / "Movies"
        tv = self.root / "TV"
        movies.mkdir()
        tv.mkdir()
        config = self.make_config(scan_roots=[str(movies), str(tv)])
        roots, warnings = detect_library_roots(config)
        self.assertEqual([item["source"] for item in roots], ["config", "config"])
        self.assertEqual([item["path"] for item in roots], [str(movies), str(tv)])
        self.assertEqual(warnings, [])
        self.assertTrue(all(item["allowed"] for item in roots))
        self.assertTrue(all(item["exists"] for item in roots))

    def test_library_dirs_via_local_getter(self):
        movies = self.root / "Movies"
        tv = self.root / "TV"
        movies.mkdir()
        tv.mkdir()
        entries = [
            types.SimpleNamespace(
                library_path=str(tv), name="电视剧", media_type="tv", library_storage="local"
            ),
            types.SimpleNamespace(
                library_path=str(movies), name="电影", media_type="movie", library_storage="local"
            ),
        ]

        class DirectoryHelper:
            def get_local_library_dirs(self):
                return entries

        config = self.make_config()
        with patched_modules(moviepilot_modules(DirectoryHelper)):
            roots, warnings = detect_library_roots(config)
        self.assertEqual(warnings, [])
        self.assertEqual([item["source"] for item in roots], ["library", "library"])
        # 按 name 排序：电影 < 电视剧
        self.assertEqual([item["name"] for item in roots], ["电影", "电视剧"])
        self.assertEqual(roots[0]["media_type"], "movie")
        self.assertEqual(roots[1]["media_type"], "tv")
        self.assertEqual(roots[0]["storage"], "local")
        self.assertTrue(roots[0]["allowed"])
        self.assertTrue(roots[0]["exists"])

    def test_library_dirs_via_getter_filters_remote_storage(self):
        local = self.root / "Movies"
        local.mkdir()

        class DirectoryHelper:
            def get_library_dirs(self):
                return [
                    types.SimpleNamespace(
                        library_path=str(local), name="本地", media_type="movie",
                        library_storage="local",
                    ),
                    types.SimpleNamespace(
                        library_path="/mnt/smb/media", name="远端", media_type="tv",
                        library_storage="smb",
                    ),
                ]

        with patched_modules(moviepilot_modules(DirectoryHelper)):
            roots, warnings = detect_library_roots(self.make_config())
        self.assertEqual(warnings, [])
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]["path"], str(local))

    def test_dedupe_keeps_first_source(self):
        movies = self.root / "Movies"
        movies.mkdir()

        class DirectoryHelper:
            def get_local_library_dirs(self):
                return [
                    types.SimpleNamespace(
                        library_path=str(movies), name="电影", media_type="movie",
                        library_storage="local",
                    )
                ]

        config = self.make_config(scan_roots=[str(movies)])
        with patched_modules(moviepilot_modules(DirectoryHelper)):
            roots, _ = detect_library_roots(config)
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]["source"], "library")

    def test_allowed_flag_marks_paths_outside_allowed_roots(self):
        allowed = self.root / "allowed"
        outside = self.root / "outside"
        allowed.mkdir()
        outside.mkdir()

        class DirectoryHelper:
            def get_local_library_dirs(self):
                return [
                    types.SimpleNamespace(
                        library_path=str(outside), name="外部", media_type="movie",
                        library_storage="local",
                    )
                ]

        config = self.make_config(allowed_roots=[str(allowed)])
        with patched_modules(moviepilot_modules(DirectoryHelper)):
            roots, _ = detect_library_roots(config)
        self.assertEqual(len(roots), 1)
        self.assertFalse(roots[0]["allowed"])
        self.assertTrue(roots[0]["exists"])

    def test_handler_errors_become_warnings(self):
        class DirectoryHelper:
            def get_local_library_dirs(self):
                raise RuntimeError("目录助手未初始化")

        config = self.make_config()
        with patched_modules(moviepilot_modules(DirectoryHelper)):
            roots, warnings = detect_library_roots(config)
        # 辅助类报错不影响回退到 allowed_roots
        self.assertEqual([item["source"] for item in roots], ["allowed_roots"])
        self.assertTrue(any("目录助手未初始化" in item for item in warnings))

    # ------------------------------------------------------------------
    # v1.2.2：同一物理目录对应多个媒体库时必须全部保留（契约 B1/B4-1）
    # ------------------------------------------------------------------
    def _six_library_entries(self):
        """与真实 MoviePilot PostgreSQL 配置一致的 6 个媒体库（含两对共享路径）。"""
        medias = self.root / "medias"
        for sub in ("Cartoon", "Movies", "Anime", "TV"):
            (medias / sub).mkdir(parents=True, exist_ok=True)
        return [
            {
                "name": "Cartoon_Movies", "library_path": str(medias / "Cartoon") + "/",
                "media_type": "电影", "media_category": "Cartoon",
                "priority": 0, "library_storage": "local",
            },
            {
                "name": "Cartoon_TV", "library_path": str(medias / "Cartoon") + "/",
                "media_type": "电视剧", "media_category": "Cartoon",
                "priority": 1, "library_storage": "local",
            },
            {
                "name": "Anime_Movies", "library_path": str(medias / "Movies") + "/",
                "media_type": "电影", "media_category": "Anime",
                "priority": 2, "library_storage": "local",
            },
            {
                "name": "Anime_TV", "library_path": str(medias / "Anime") + "/",
                "media_type": "电视剧", "media_category": "Anime",
                "priority": 3, "library_storage": "local",
            },
            {
                "name": "Movies", "library_path": str(medias / "Movies") + "/",
                "media_type": "电影", "media_category": "Movies",
                "priority": 4, "library_storage": "local",
            },
            {
                "name": "TV", "library_path": str(medias / "TV") + "/",
                "media_type": "电视剧", "media_category": "TV",
                "priority": 5, "library_storage": "local",
            },
        ]

    @staticmethod
    def _helper_from_entries(entries):
        class DirectoryHelper:
            def get_local_library_dirs(self):
                return [types.SimpleNamespace(**item) for item in entries]

        return DirectoryHelper

    def test_six_libraries_keep_shared_paths(self):
        entries = self._six_library_entries()
        # 打乱输入顺序，验证按 priority 排序而不是按读取顺序
        helper = self._helper_from_entries(list(reversed(entries)))
        with patched_modules(moviepilot_modules(helper)):
            roots, warnings = detect_library_roots(self.make_config())
        self.assertEqual(warnings, [])
        self.assertEqual(len(roots), 6)
        self.assertEqual(
            [item["name"] for item in roots],
            [
                "Cartoon_Movies", "Cartoon_TV", "Anime_Movies",
                "Anime_TV", "Movies", "TV",
            ],
        )
        # key 必须唯一（同 path 不同 name 的 key 不同）
        self.assertEqual(len({item["key"] for item in roots}), 6)
        by_name = {item["name"]: item for item in roots}
        # 两对共享路径的媒体库都保留
        self.assertEqual(
            by_name["Cartoon_Movies"]["path"], by_name["Cartoon_TV"]["path"]
        )
        self.assertEqual(
            by_name["Anime_Movies"]["path"], by_name["Movies"]["path"]
        )
        self.assertNotEqual(by_name["Cartoon_Movies"]["path"], by_name["Anime_TV"]["path"])
        # shared / aliases 正确
        self.assertTrue(by_name["Cartoon_Movies"]["shared"])
        self.assertTrue(by_name["Cartoon_TV"]["shared"])
        self.assertTrue(by_name["Anime_Movies"]["shared"])
        self.assertTrue(by_name["Movies"]["shared"])
        self.assertFalse(by_name["Anime_TV"]["shared"])
        self.assertFalse(by_name["TV"]["shared"])
        self.assertEqual(by_name["Cartoon_Movies"]["aliases"], ["Cartoon_TV"])
        self.assertEqual(by_name["Cartoon_TV"]["aliases"], ["Cartoon_Movies"])
        self.assertEqual(by_name["Anime_Movies"]["aliases"], ["Movies"])
        self.assertEqual(by_name["Movies"]["aliases"], ["Anime_Movies"])
        self.assertEqual(by_name["Anime_TV"]["aliases"], [])
        self.assertEqual(by_name["TV"]["aliases"], [])
        # 优先级 / 分类 / 媒体类型透传；path 无尾斜杠
        self.assertEqual(by_name["Anime_Movies"]["priority"], 2)
        self.assertEqual(by_name["Anime_Movies"]["media_category"], "Anime")
        self.assertEqual(by_name["Cartoon_TV"]["media_type"], "电视剧")
        for item in roots:
            self.assertFalse(item["path"].endswith("/"))
            self.assertTrue(item["exists"])

    def test_library_sorted_by_priority_then_name(self):
        medias = self.root / "medias"
        entries = []
        for index, (name, priority) in enumerate(
            [("Zulu", 5), ("Alpha", 2), ("Bravo", 2), ("Delta", 0)]
        ):
            path = medias / f"lib{index}"
            path.mkdir(parents=True)
            entries.append(
                {
                    "name": name, "library_path": str(path),
                    "media_type": "电影", "media_category": "", "priority": priority,
                    "library_storage": "local",
                }
            )
        helper = self._helper_from_entries(entries)
        with patched_modules(moviepilot_modules(helper)):
            roots, _ = detect_library_roots(self.make_config())
        self.assertEqual(
            [item["name"] for item in roots],
            ["Delta", "Alpha", "Bravo", "Zulu"],
        )
        self.assertEqual([item["priority"] for item in roots], [0, 2, 2, 5])

    def test_exact_duplicate_library_entries_removed(self):
        movies = self.root / "Movies"
        movies.mkdir()
        entries = [
            {
                "name": "Movies", "library_path": str(movies),
                "media_type": "电影", "media_category": "Movies",
                "priority": 1, "library_storage": "local",
            },
            {
                # path+name 完全相同：应去掉
                "name": "Movies", "library_path": str(movies) + "/",
                "media_type": "电影", "media_category": "Movies",
                "priority": 1, "library_storage": "local",
            },
            {
                # 同 path 不同 name：必须保留
                "name": "Anime_Movies", "library_path": str(movies),
                "media_type": "电影", "media_category": "Anime",
                "priority": 0, "library_storage": "local",
            },
        ]
        helper = self._helper_from_entries(entries)
        with patched_modules(moviepilot_modules(helper)):
            roots, _ = detect_library_roots(self.make_config())
        self.assertEqual([item["name"] for item in roots], ["Anime_Movies", "Movies"])
        self.assertEqual(len({item["key"] for item in roots}), 2)
        self.assertTrue(all(item["shared"] for item in roots))

    def test_config_roots_skipped_when_same_realpath_as_library(self):
        movies = self.root / "Movies"
        movies.mkdir()
        helper = self._helper_from_entries(
            [
                {
                    "name": "Movies", "library_path": str(movies),
                    "media_type": "电影", "media_category": "Movies",
                    "priority": 1, "library_storage": "local",
                }
            ]
        )
        config = self.make_config(scan_roots=[str(movies), str(movies)])
        with patched_modules(moviepilot_modules(helper)):
            roots, _ = detect_library_roots(config)
        self.assertEqual(len(roots), 1)
        self.assertEqual(roots[0]["source"], "library")


# ---------------------------------------------------------------------------
# 扫描器
# ---------------------------------------------------------------------------

class MediaScannerTest(ScannerTestBase):
    def test_full_scan(self):
        self.write_videos("a.mkv", "b.mp4")
        probe = FakeProbe(
            media={
                "a.mkv": make_summary(
                    width=3840, height=2160, codec="hevc", fps=23.976,
                    bit_rate=20_000_000, hdr=True, size=2048, duration=3600.0,
                    bit_depth=10, container="mkv",
                ),
                "b.mp4": make_summary(),
            }
        )
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(instance, [str(self.root)])

        self.assertEqual(finished["status"], "completed")
        self.assertEqual(finished["status_text"], "已完成")
        self.assertEqual(finished["total"], 2)
        self.assertEqual(finished["scanned"], 2)
        self.assertEqual(finished["matched"], 2)
        self.assertEqual(finished["failed"], 0)
        self.assertEqual(finished["progress"], 100.0)
        self.assertEqual(finished["roots"], [self.root_entry(self.root)])
        self.assertEqual(
            finished["groups"],
            [
                {
                    "key": str(self.root),
                    "label": self.root.name,
                    "path": str(self.root),
                    "media_type": "",
                    "names": [self.root.name],
                    "count": 2,
                }
            ],
        )
        self.assertEqual(finished["filters"], ScanFilters().to_dict())
        self.assertEqual(finished["filters_text"], "不限")
        self.assertFalse(finished["truncated"])
        self.assertFalse(finished["results_truncated"])
        self.assertFalse(finished["cancel_requested"])
        self.assertEqual(finished["errors"], [])
        self.assertIsInstance(finished["started_at"], float)
        self.assertIsInstance(finished["finished_at"], float)
        self.assertGreaterEqual(finished["elapsed"], 0.0)
        self.assertEqual(len(finished["id"]), 6)
        self.assertIn("扫描完成", finished["message"])

    def test_rows_fields_and_sorting(self):
        self.write_videos("a.mkv", "b.mkv", "c.mkv", "d.mkv")
        probe = FakeProbe(
            media={
                # a/d 同分辨率同码率：按 path 升序
                "a.mkv": make_summary(width=3840, height=2160, codec="hevc", bit_rate=20_000_000, hdr=True),
                "d.mkv": make_summary(width=3840, height=2160, codec="av1", bit_rate=20_000_000, hdr=True),
                "b.mkv": make_summary(width=3840, height=2160, codec="h264", bit_rate=10_000_000),
                "c.mkv": make_summary(width=1920, height=1080, codec="h264", bit_rate=30_000_000, size=1024, duration=2.0),
            }
        )
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(instance, [str(self.root)])
        rows = finished["rows"]
        self.assertEqual(
            [row["name"] for row in rows],
            ["a.mkv", "d.mkv", "b.mkv", "c.mkv"],
        )
        first = rows[0]
        self.assertEqual(set(first), ROW_FIELDS)
        self.assertEqual(first["resolution"], "3840x2160")
        self.assertEqual(first["resolution_class"], "2160p")
        self.assertEqual(first["resolution_label"], "4K")
        self.assertEqual(first["codec"], "hevc")
        self.assertEqual(first["codec_label"], "H.265 / HEVC")
        self.assertEqual(first["bit_rate"], 20_000_000)
        self.assertEqual(first["bit_rate_text"], "20.0 Mbps")
        self.assertEqual(first["size_text"], "1.0 KB")
        self.assertEqual(first["duration_text"], "0:02")
        self.assertTrue(first["hdr"])
        self.assertEqual(first["directory"], str(self.root))
        self.assertEqual(first["bit_depth"], 8)
        # 分组字段：所有结果都属于当前唯一选中目录
        self.assertEqual(first["group_key"], str(self.root))
        self.assertEqual(first["group_path"], str(self.root))
        self.assertEqual(first["group_label"], self.root.name)
        self.assertEqual(first["group_media_type"], "")
        # 排序：rank 降序 → bit_rate 降序 → path 升序
        ranks = [RESOLUTION_RANKS[row["resolution_class"]] for row in rows]
        self.assertEqual(ranks, sorted(ranks, reverse=True))
        self.assertGreaterEqual(rows[0]["bit_rate"], rows[2]["bit_rate"])

    def test_rows_include_modify_time(self):
        names = ["older.mkv", "newer.mkv", "middle.mkv"]
        paths = self.write_videos(*names)
        mtimes = {
            "older.mkv": 1_600_000_000,
            "newer.mkv": 1_600_000_300,
            "middle.mkv": 1_600_000_150,
        }
        for path in paths:
            stamp = mtimes[path.name]
            os.utime(path, (stamp, stamp))
        expected = {path.name: int(os.stat(path).st_mtime) for path in paths}
        # 三个时间戳必须互不相同，避免测试退化成恒等断言
        self.assertEqual(len(set(expected.values())), 3)

        probe = FakeProbe(media={name: make_summary() for name in names})
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(instance, [str(self.root)])
        rows = {row["name"]: row for row in finished["rows"]}
        self.assertEqual(set(rows), set(names))
        for name, expected_mtime in expected.items():
            self.assertIsInstance(rows[name]["modify_time"], int)
            self.assertEqual(rows[name]["modify_time"], expected_mtime)
        # 新增字段不改变既有后端排序（同分辨率/码率时按 path 升序）
        self.assertEqual(
            [row["name"] for row in finished["rows"]],
            ["middle.mkv", "newer.mkv", "older.mkv"],
        )

    def test_summary_row_modify_time_falls_back_to_zero(self):
        summary = make_summary(path="/medias/missing.mkv")
        with mock.patch.object(scanner.os, "stat", side_effect=OSError("stat failed")):
            row = scanner._summary_row(summary, "/medias/missing.mkv")
        self.assertEqual(row["path"], "/medias/missing.mkv")
        self.assertEqual(row["modify_time"], 0)
        self.assertIsInstance(row["modify_time"], int)

    def test_filters_applied(self):
        self.write_videos("a.mkv", "b.mkv", "c.mkv")
        probe = FakeProbe(
            media={
                "a.mkv": make_summary(
                    width=3840, height=2160, codec="hevc", fps=23.976,
                    bit_rate=20_000_000, hdr=True,
                ),
                "b.mkv": make_summary(
                    width=3840, height=2160, codec="h264", fps=60.0,
                    bit_rate=15_000_000, hdr=False,
                ),
                "c.mkv": make_summary(
                    width=1920, height=1080, codec="hevc", fps=24.0,
                    bit_rate=20_000_000, hdr=True,
                ),
            }
        )
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(
            instance,
            [str(self.root)],
            {"min_resolution": "4k", "min_bitrate": 10, "codecs": ["hevc"], "hdr_only": True},
        )
        self.assertEqual(finished["matched"], 1)
        self.assertEqual([row["name"] for row in finished["rows"]], ["a.mkv"])
        self.assertEqual(
            finished["filters"],
            ScanFilters.from_dict(
                {"min_resolution": "2160p", "min_bitrate": 10, "codecs": ["hevc"], "hdr_only": True}
            ).to_dict(),
        )
        self.assertIn("分辨率≥2160p", finished["filters_text"])

    def test_keyword_filter(self):
        self.write_videos("Show.S01E01.mkv", "Movie.mkv")
        probe = FakeProbe(
            media={"Show.S01E01.mkv": make_summary(), "Movie.mkv": make_summary()}
        )
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(instance, [str(self.root)], {"keyword": "SHOW"})
        self.assertEqual(finished["total"], 1)
        self.assertEqual(finished["matched"], 1)
        self.assertEqual(finished["rows"][0]["name"], "Show.S01E01.mkv")

    def test_file_root_as_target(self):
        path = self.write_videos("single.mkv")[0]
        probe = FakeProbe(media={"single.mkv": make_summary()})
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(instance, [str(path)])
        self.assertEqual(finished["total"], 1)
        self.assertEqual(finished["roots"], [self.root_entry(path)])
        row = finished["rows"][0]
        self.assertEqual(row["path"], str(path))
        self.assertEqual(row["group_key"], str(path))
        self.assertEqual(row["group_label"], path.name)
        self.assertEqual(finished["groups"][0]["key"], str(path))
        self.assertEqual(finished["groups"][0]["count"], 1)

    def test_nested_roots_group_by_most_specific(self):
        outer = self.root / "library"
        inner = outer / "TV"
        self.write_videos("episode.mkv", directory=inner)
        self.write_videos("direct.mkv", directory=outer)
        probe = FakeProbe(
            media={
                "episode.mkv": make_summary(width=3840, height=2160, bit_rate=20_000_000),
                "direct.mkv": make_summary(width=1920, height=1080, bit_rate=5_000_000),
            }
        )
        instance = self.new_scanner(probe)
        # 先选内层再选外层：snapshot 保留两条 roots 供前端恢复选择，
        # 但实际只遍历外层一次（避免重复扫描）。
        with mock.patch.object(
            scanner, "iter_video_files", wraps=scanner.iter_video_files
        ) as walk:
            finished = self.start_and_wait(instance, [str(inner), str(outer)])
        self.assertEqual(
            [item["path"] for item in finished["roots"]], [str(inner), str(outer)]
        )
        self.assertEqual(walk.call_count, 1)
        self.assertEqual(walk.call_args[0][0], str(outer))
        self.assertEqual(finished["total"], 2)
        self.assertEqual(len(probe.calls), 2)
        # 分组顺序 = 选中 roots 顺序（内层在前）；文件归属最具体的 root
        self.assertEqual(
            [group["key"] for group in finished["groups"]],
            [str(inner), str(outer)],
        )
        self.assertEqual(
            [row["name"] for row in finished["rows"]],
            ["episode.mkv", "direct.mkv"],
        )
        self.assertEqual(finished["rows"][0]["group_key"], str(inner))
        self.assertEqual(finished["rows"][0]["group_label"], "TV")
        self.assertEqual(finished["rows"][1]["group_key"], str(outer))
        self.assertEqual(
            [group["count"] for group in finished["groups"]], [1, 1]
        )

    def test_invalid_roots(self):
        notes = self.write_videos("notes.txt")[0]
        instance = self.new_scanner(FakeProbe())
        result = instance.start(
            ["relative/movie.mkv", str(self.root / "missing"), str(notes)]
        )
        self.assertFalse(result["success"])
        self.assertIsNone(result["scan"])
        self.assertIn("没有可扫描的有效路径", result["message"])
        self.assertIn("跳过无效路径", result["message"])
        self.assertIn("必须是绝对路径", result["message"])
        self.assertIn("路径不存在", result["message"])
        self.assertIn("不是常见的视频文件", result["message"])
        # 空目录列表直接失败
        self.assertFalse(instance.start([])["success"])
        # 对象 roots 缺少 path 时同样给出 warning
        missing_path = instance.start([{"name": "无路径"}])
        self.assertFalse(missing_path["success"])
        self.assertIn("路径为空", missing_path["message"])

    def test_status_and_cancel_lifecycle(self):
        self.write_videos("a.mkv")
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        # 尚未开始扫描
        initial = instance.status()
        self.assertTrue(initial["success"])
        self.assertIsNone(initial["scan"])
        self.assertEqual(initial["message"], "尚未开始扫描")
        self.assertFalse(instance.running)
        self.assertFalse(instance.cancel()["success"])

        finished = self.start_and_wait(instance, [str(self.root)])
        self.assertFalse(instance.running)
        # 未知 id
        unknown = instance.status("deadbeef")
        self.assertFalse(unknown["success"])
        self.assertEqual(unknown["message"], "扫描任务不存在")
        self.assertFalse(instance.cancel("deadbeef")["success"])
        self.assertEqual(instance.cancel("deadbeef")["message"], "扫描任务不存在")
        # 已结束：不能再用最近状态取消
        ended = instance.cancel()
        self.assertFalse(ended["success"])
        self.assertEqual(ended["message"], "扫描已结束")
        # 指定本次扫描 id 查询正常
        matched = instance.status(finished["id"])
        self.assertTrue(matched["success"])
        self.assertEqual(matched["scan"]["id"], finished["id"])

    def test_second_start_while_running_fails(self):
        gate = threading.Event()
        self.write_videos("a.mkv", "b.mkv")
        probe = FakeProbe(media={"a.mkv": make_summary(), "b.mkv": make_summary()}, gate=gate)
        instance = self.new_scanner(probe, workers=1)
        result = instance.start([str(self.root)])
        self.assertTrue(result["success"])
        self.assertTrue(instance.running)
        # 等探测线程真正跑起来
        deadline = time.time() + 3.0
        while not probe.calls and time.time() < deadline:
            time.sleep(0.01)
        self.assertTrue(probe.calls)
        self.assertIsNotNone(instance._thread)
        self.assertTrue(instance._thread.daemon)
        second = instance.start([str(self.root)])
        self.assertFalse(second["success"])
        self.assertEqual(second["message"], "已有扫描任务正在运行，请先取消或等待完成")
        gate.set()
        finished = self.wait_finished(instance)
        self.assertEqual(finished["status"], "completed")
        # 结束后再次 start 会直接替换旧状态
        third = instance.start([str(self.root)])
        self.assertTrue(third["success"])
        self.assertNotEqual(third["scan_id"], result["scan_id"])
        self.wait_finished(instance)

    def test_cancel_running_scan(self):
        names = [f"ep{i:02d}.mkv" for i in range(8)]
        self.write_videos(*names)
        probe = FakeProbe(
            media={name: make_summary() for name in names}, delay=0.05
        )
        instance = self.new_scanner(probe, workers=1)
        result = instance.start([str(self.root)])
        self.assertTrue(result["success"])
        time.sleep(0.08)
        cancel_result = instance.cancel(result["scan_id"])
        self.assertTrue(cancel_result["success"])
        self.assertEqual(cancel_result["message"], "正在停止扫描")
        finished = self.wait_finished(instance)
        self.assertEqual(finished["status"], "cancelled")
        self.assertEqual(finished["status_text"], "已取消")
        self.assertFalse(finished["cancel_requested"])
        self.assertLessEqual(finished["matched"], len(names))
        self.assertEqual(len(finished["rows"]), finished["matched"])

    def test_invalid_filters(self):
        instance = self.new_scanner(FakeProbe())
        result = instance.start([str(self.root)], {"min_resolution": "8k"})
        self.assertFalse(result["success"])
        self.assertIn("筛选条件无效", result["message"])
        result = instance.start([str(self.root)], {"min_fps": 60, "max_fps": 30})
        self.assertFalse(result["success"])
        self.assertIn("筛选条件无效", result["message"])

    def test_probe_failures_are_counted(self):
        self.write_videos("a.mkv", "b.mkv", "bad.mkv")
        probe = FakeProbe(
            media={"a.mkv": make_summary(), "b.mkv": make_summary()},
            errors={"bad.mkv": "ffprobe 读取失败"},
        )
        instance = self.new_scanner(probe)
        finished = self.start_and_wait(instance, [str(self.root)])
        self.assertEqual(finished["total"], 3)
        self.assertEqual(finished["scanned"], 3)
        self.assertEqual(finished["failed"], 1)
        self.assertEqual(finished["matched"], 2)
        self.assertEqual(finished["progress"], 100.0)
        self.assertEqual(len(finished["errors"]), 1)
        self.assertIn("ffprobe 读取失败", finished["errors"][0]["message"])
        self.assertEqual(len(finished["rows"]), 2)

    def test_max_files_truncation(self):
        names = [f"ep{i:02d}.mkv" for i in range(5)]
        self.write_videos(*names)
        probe = FakeProbe(media={name: make_summary() for name in names})
        instance = self.new_scanner(probe, workers=2)
        with mock.patch.object(scanner, "SCAN_MAX_FILES", 2):
            finished = self.start_and_wait(instance, [str(self.root)])
        self.assertEqual(finished["total"], 2)
        self.assertTrue(finished["truncated"])
        self.assertEqual(finished["scanned"], 2)
        self.assertTrue(any("上限" in item for item in finished["warnings"]))

    def test_max_results_truncation(self):
        names = [f"ep{i:02d}.mkv" for i in range(6)]
        self.write_videos(*names)
        probe = FakeProbe(media={name: make_summary() for name in names})
        instance = self.new_scanner(probe, workers=1)
        with mock.patch.object(scanner, "SCAN_MAX_RESULTS", 2):
            finished = self.start_and_wait(instance, [str(self.root)])
        self.assertEqual(finished["matched"], 2)
        self.assertEqual(len(finished["rows"]), 2)
        self.assertTrue(finished["results_truncated"])
        self.assertLess(finished["scanned"], 6)
        self.assertTrue(any("匹配结果已达到上限" in item for item in finished["warnings"]))

    def test_cache_reuses_probe_results(self):
        self.write_videos("a.mkv", "b.mkv", "c.mkv")
        probe = FakeProbe(
            media={name: make_summary(bit_rate=8_000_000) for name in ("a.mkv", "b.mkv", "c.mkv")}
        )
        instance = self.new_scanner(probe)
        first = self.start_and_wait(instance, [str(self.root)])
        self.assertEqual(len(probe.calls), 3)
        # 只改筛选条件重复扫描：命中内存缓存，不再调用 ffprobe
        second = self.start_and_wait(
            instance, [str(self.root)], {"min_bitrate": 5}
        )
        self.assertEqual(len(probe.calls), 3)
        self.assertEqual(
            [row["path"] for row in first["rows"]],
            [row["path"] for row in second["rows"]],
        )
        # 文件变化后缓存失效，重新探测
        target = self.root / "a.mkv"
        now_ns = time.time_ns() + 1_000_000_000
        os.utime(target, ns=(now_ns, now_ns))
        third = self.start_and_wait(instance, [str(self.root)])
        self.assertEqual(len(probe.calls), 4)
        self.assertEqual(third["matched"], 3)

    def test_stop_marks_cancelled(self):
        gate = threading.Event()
        self.write_videos("a.mkv", "b.mkv")
        probe = FakeProbe(media={"a.mkv": make_summary(), "b.mkv": make_summary()}, gate=gate)
        instance = MediaScanner(lambda: self.make_config(), probe_func=probe, workers=1)
        result = instance.start([str(self.root)])
        self.assertTrue(result["success"])
        deadline = time.time() + 3.0
        while not probe.calls and time.time() < deadline:
            time.sleep(0.01)
        instance.stop()
        self.assertFalse(instance.running)
        scan = instance.status()["scan"]
        self.assertEqual(scan["status"], "cancelled")
        gate.set()

    def test_status_returns_deep_copy(self):
        self.write_videos("a.mkv")
        instance = self.new_scanner(
            FakeProbe(media={"a.mkv": make_summary()})
        )
        self.start_and_wait(instance, [str(self.root)])
        first = instance.status(include_rows=True)["scan"]
        first["rows"][0]["path"] = "/hacked"
        first["warnings"].append("hacked")
        second = instance.status(include_rows=True)["scan"]
        self.assertNotEqual(second["rows"][0]["path"], "/hacked")
        self.assertNotIn("hacked", second["warnings"])

    def test_snapshot_contains_contract_fields(self):
        self.write_videos("a.mkv")
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        finished = self.start_and_wait(instance, [str(self.root)])
        expected = {
            "id", "status", "status_text", "phase", "message", "roots", "groups",
            "filters", "filters_text", "total", "scanned", "matched", "failed",
            "progress", "truncated", "results_truncated", "cancel_requested",
            "started_at", "finished_at", "elapsed", "current_path", "warnings",
            "errors", "rows",
        }
        self.assertEqual(set(finished), expected)


# ---------------------------------------------------------------------------
# 扫描目录对象与结果分组（v1.2.2 契约 B2/B3/B4-2~5）
# ---------------------------------------------------------------------------

class MediaScannerGroupsTest(ScannerTestBase):
    def test_string_roots_become_objects(self):
        movies = self.root / "Movies"
        self.write_videos("a.mkv", directory=movies)
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        finished = self.start_and_wait(instance, [str(movies)])
        self.assertEqual(finished["roots"], [self.root_entry(movies)])
        row = finished["rows"][0]
        self.assertEqual(row["group_key"], str(movies))
        self.assertEqual(row["group_label"], "Movies")

    def test_object_roots_preserve_names_and_categories(self):
        movies = self.root / "Movies"
        self.write_videos("a.mkv", directory=movies)
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        roots = [
            {
                "path": str(movies),
                "name": "电影库",
                "media_type": "电影",
                "media_category": "Anime",
            }
        ]
        finished = self.start_and_wait(instance, roots)
        self.assertEqual(
            finished["roots"],
            [
                {
                    "path": str(movies),
                    "name": "电影库",
                    "media_type": "电影",
                    "media_category": "Anime",
                    "key": f"{movies}::电影库",
                }
            ],
        )
        row = finished["rows"][0]
        self.assertEqual(row["group_label"], "电影库")
        self.assertEqual(row["group_media_type"], "电影")
        group = finished["groups"][0]
        self.assertEqual(group["key"], str(movies))
        self.assertEqual(group["names"], ["电影库"])
        self.assertEqual(group["media_type"], "电影")
        self.assertEqual(group["count"], 1)

    def test_object_roots_without_name_fall_back_to_basename(self):
        movies = self.root / "Movies"
        self.write_videos("a.mkv", directory=movies)
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        finished = self.start_and_wait(instance, [{"path": str(movies)}])
        self.assertEqual(finished["roots"][0]["name"], "Movies")
        self.assertEqual(finished["rows"][0]["group_label"], "Movies")

    def test_same_path_roots_merged_into_one_group(self):
        movies = self.root / "Movies"
        self.write_videos("a.mkv", "b.mkv", directory=movies)
        probe = FakeProbe(media={"a.mkv": make_summary(), "b.mkv": make_summary()})
        instance = self.new_scanner(probe)
        roots = [
            {"path": str(movies), "name": "Anime_Movies", "media_type": "电影"},
            {"path": str(movies), "name": "Movies", "media_type": "电影"},
        ]
        finished = self.start_and_wait(instance, roots)
        # 同 path 的多个媒体库合并为一个分组：label = "A / B"
        self.assertEqual(len(finished["groups"]), 1)
        group = finished["groups"][0]
        self.assertEqual(group["key"], str(movies))
        self.assertEqual(group["label"], "Anime_Movies / Movies")
        self.assertEqual(group["names"], ["Anime_Movies", "Movies"])
        self.assertEqual(group["media_type"], "电影")
        self.assertEqual(group["count"], 2)
        # 行不重复：每个文件只出现一次且只探测一次
        self.assertEqual(finished["total"], 2)
        self.assertEqual(len(finished["rows"]), 2)
        self.assertEqual(len(probe.calls), 2)
        for row in finished["rows"]:
            self.assertEqual(row["group_key"], str(movies))
            self.assertEqual(row["group_label"], "Anime_Movies / Movies")
            self.assertEqual(row["group_media_type"], "电影")

    def test_multiple_root_groups_order_and_metadata(self):
        movies = self.root / "Movies"
        tv = self.root / "TV"
        self.write_videos("movie-4k.mkv", "movie-1080.mkv", directory=movies)
        self.write_videos("episode.mkv", directory=tv)
        probe = FakeProbe(
            media={
                "movie-4k.mkv": make_summary(
                    width=3840, height=2160, bit_rate=20_000_000
                ),
                "movie-1080.mkv": make_summary(
                    width=1920, height=1080, bit_rate=5_000_000
                ),
                "episode.mkv": make_summary(
                    width=3840, height=2160, bit_rate=30_000_000
                ),
            }
        )
        instance = self.new_scanner(probe)
        roots = [
            {"path": str(movies), "name": "电影", "media_type": "电影"},
            {"path": str(tv), "name": "电视剧", "media_type": "电视剧"},
        ]
        finished = self.start_and_wait(instance, roots)
        # 分组顺序 = 选中顺序（电影组在前），即使电视剧组的文件分辨率/码率更高
        self.assertEqual(
            [group["label"] for group in finished["groups"]], ["电影", "电视剧"]
        )
        self.assertEqual([group["count"] for group in finished["groups"]], [2, 1])
        self.assertEqual(
            [row["name"] for row in finished["rows"]],
            ["movie-4k.mkv", "movie-1080.mkv", "episode.mkv"],
        )
        self.assertEqual(finished["rows"][0]["group_label"], "电影")
        self.assertEqual(finished["rows"][2]["group_label"], "电视剧")
        # 组内仍按 rank → bit_rate → path 排序
        self.assertEqual(
            [row["name"] for row in finished["rows"] if row["group_key"] == str(movies)],
            ["movie-4k.mkv", "movie-1080.mkv"],
        )

    def test_groups_media_type_merge(self):
        movies = self.root / "Movies"
        self.write_videos("a.mkv", directory=movies)
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        roots = [
            {"path": str(movies), "name": "Movies", "media_type": "电影"},
            {"path": str(movies), "name": "Anime_Movies", "media_type": "电影"},
        ]
        finished = self.start_and_wait(instance, roots)
        self.assertEqual(len(finished["groups"]), 1)
        self.assertEqual(finished["groups"][0]["media_type"], "电影")
        self.assertEqual(
            finished["groups"][0]["label"], "Movies / Anime_Movies"
        )

    def test_duplicate_object_roots_deduplicated(self):
        movies = self.root / "Movies"
        self.write_videos("a.mkv", directory=movies)
        instance = self.new_scanner(FakeProbe(media={"a.mkv": make_summary()}))
        roots = [
            {"path": str(movies), "name": "Movies"},
            {"path": str(movies) + "/", "name": "Movies"},
        ]
        finished = self.start_and_wait(instance, roots)
        # path+name 完全相同的重复项只保留一条
        self.assertEqual(len(finished["roots"]), 1)
        self.assertEqual(finished["roots"][0]["name"], "Movies")


# ---------------------------------------------------------------------------
# 真实 ffmpeg/ffprobe 集成（本机没有则跳过）
# ---------------------------------------------------------------------------

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@unittest.skipUnless(HAVE_FFMPEG, "需要本机 ffmpeg/ffprobe")
class RealFfprobeScanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="videotranscoder-scan-real-")
        cls.root = pathlib.Path(cls.temp.name)
        cls.video = cls.root / "4k.mp4"
        command = [
            shutil.which("ffmpeg") or "ffmpeg",
            "-v", "error",
            "-y",
            "-f", "lavfi",
            "-i", "testsrc2=size=3840x2160:rate=10",
            "-t", "1",
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-pix_fmt", "yuv420p",
            str(cls.video),
        ]
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode != 0:
            raise unittest.SkipTest(
                f"生成测试视频失败：{result.stderr.decode('utf-8', 'replace')[:200]}"
            )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_probe_summary_real_video(self):
        summary, error = probe_summary(
            shutil.which("ffprobe") or "ffprobe", str(self.video), timeout=20.0
        )
        self.assertEqual(error, "")
        self.assertIsNotNone(summary)
        self.assertEqual((summary.width, summary.height), (3840, 2160))
        self.assertEqual(summary.resolution, "3840x2160")
        self.assertEqual(summary.codec, "h264")
        self.assertGreater(summary.bit_rate, 0)
        self.assertAlmostEqual(summary.fps, 10.0, places=3)
        self.assertEqual(summary.container, "mp4")

    def test_scan_real_video_by_resolution_and_bitrate(self):
        config = PluginConfig.from_dict({"allowed_roots": [str(self.root)]})
        instance = MediaScanner(lambda: config, workers=1)
        self.addCleanup(instance.stop)
        result = instance.start(
            [str(self.root)],
            {"min_resolution": "2160p", "min_bitrate": 10, "codecs": ["h264"]},
        )
        self.assertTrue(result["success"], result.get("message"))
        deadline = time.time() + 30.0
        scan = None
        while time.time() < deadline:
            current = instance.status(include_rows=True)["scan"]
            if current and current["status"] != "running":
                scan = current
                break
            time.sleep(0.05)
        self.assertIsNotNone(scan, "真实扫描未在限定时间内结束")
        self.assertEqual(scan["status"], "completed")
        self.assertEqual(scan["matched"], 1)
        row = scan["rows"][0]
        self.assertEqual(row["resolution_class"], "2160p")
        self.assertEqual(row["resolution_label"], "4K")
        self.assertEqual(row["codec"], "h264")
        self.assertGreater(row["bit_rate"], 10_000_000)
        self.assertAlmostEqual(row["fps"] or 0, 10.0, places=3)


if __name__ == "__main__":
    unittest.main(verbosity=2)

"""VideoTranscoder 配置、路径安全与输出命名测试（纯标准库）。

运行：``python3 plugins.v2/videotranscoder/tests/test_config.py``
"""

from __future__ import annotations

import pathlib
import sys
import tempfile
import unittest
from fractions import Fraction

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from config import (  # noqa: E402
    MAX_BATCH_JOBS,
    JobOptions,
    PluginConfig,
    build_output_path,
    collect_video_files,
    expand_video_sources,
    filter_expression_fps,
    is_transcoded_output,
    is_video_file,
    iter_video_files,
    transcoded_output_base,
    normalize_path_list,
    parse_fps,
    path_within_roots,
    sanitize_suffix,
    validate_source_path,
)


class PluginConfigTest(unittest.TestCase):
    def test_defaults_are_safe(self):
        config = PluginConfig.from_dict({})
        self.assertFalse(config.enabled)
        self.assertTrue(config.notify)
        self.assertEqual(config.acceleration, "auto")
        self.assertEqual(config.hw_decode, "auto")
        self.assertEqual(config.default_codec, "hevc")
        self.assertEqual(config.allowed_roots, ["/medias"])
        # 默认输出：同目录 + 空后缀 + 成功后删除源文件 = 原地替换源文件
        self.assertEqual(config.output_mode, "sibling")
        self.assertEqual(config.filename_suffix, "")
        self.assertTrue(config.remove_source)
        self.assertFalse(config.overwrite_existing)
        self.assertEqual(config.effective_concurrency, 1)
        self.assertEqual(config.effective_ffmpeg, "ffmpeg")
        options = config.default_options()
        self.assertEqual(options.filename_suffix, "")
        self.assertTrue(options.remove_source)
        self.assertEqual(options.validate(), [])

    def test_string_values_are_coerced(self):
        config = PluginConfig.from_dict(
            {
                "enabled": "True",
                "notify": "0",
                "concurrency": "3",
                "ffmpeg_path": "/opt/ffmpeg",
                "acceleration": "NVENC",
                "removed": "x",
                "default_codec": "AV1",
                "default_quality": "30",
                "allowed_roots": "/medias, /tank/video\n/nas/media",
                "remove_source": "yes",
                "keep_history": "10",
            }
        )
        self.assertTrue(config.enabled)
        self.assertFalse(config.notify)
        self.assertEqual(config.concurrency, 3)
        self.assertEqual(config.effective_ffmpeg, "/opt/ffmpeg")
        self.assertEqual(config.acceleration, "nvenc")
        self.assertEqual(config.default_codec, "av1")
        self.assertEqual(config.default_quality, 30)
        self.assertEqual(config.allowed_roots, ["/medias", "/tank/video", "/nas/media"])
        self.assertTrue(config.remove_source)
        self.assertEqual(config.keep_history, 10)

    def test_concurrency_and_defaults_are_clamped(self):
        config = PluginConfig.from_dict(
            {
                "concurrency": 99,
                "keep_history": 1,
                "default_quality": 999,
                "default_audio_bitrate": 9999,
            }
        )
        self.assertEqual(config.effective_concurrency, 4)
        self.assertEqual(config.keep_history, 10)
        options = config.default_options()
        self.assertEqual(options.quality, 23)  # 超出 HEVC CRF 范围后恢复默认
        self.assertEqual(options.audio_bitrate, 640)

    def test_empty_suffix_fallback_when_remove_source_disabled(self):
        # 默认值：空后缀 + 删除源文件 = 原地替换
        config = PluginConfig.from_dict({})
        self.assertEqual(config.filename_suffix, "")
        self.assertTrue(config.remove_source)
        self.assertEqual(config.default_options().filename_suffix, "")
        # 显式开启删除源文件后允许空后缀
        config = PluginConfig.from_dict({"filename_suffix": "", "remove_source": True})
        self.assertEqual(config.filename_suffix, "")
        self.assertEqual(config.default_options().filename_suffix, "")
        # 同目录输出且关闭删除源文件：空后缀回退为 .transcoded 安全值
        config = PluginConfig.from_dict({"filename_suffix": "", "remove_source": False})
        self.assertEqual(config.filename_suffix, ".transcoded")
        self.assertFalse(config.default_options().remove_source)
        self.assertEqual(config.default_options().filename_suffix, ".transcoded")
        # 仅关闭删除源文件（未显式提供后缀）同样回退，避免原地覆盖
        config = PluginConfig.from_dict({"remove_source": False})
        self.assertEqual(config.filename_suffix, ".transcoded")

    def test_default_options_merge(self):
        config = PluginConfig.from_dict(
            {
                "default_container": "mp4",
                "default_codec": "h264",
                "default_resolution": "1080p",
                "default_fps": "30",
                "acceleration": "cpu",
                "output_mode": "directory",
                "output_dir": "/medias/out",
                "filename_suffix": ".small",
            }
        )
        options = config.default_options()
        self.assertEqual(options.container, "mp4")
        self.assertEqual(options.codec, "h264")
        self.assertEqual(options.resolution, "1080p")
        self.assertEqual(options.fps, "30")
        self.assertEqual(options.acceleration, "cpu")
        self.assertEqual(options.output_mode, "directory")
        self.assertEqual(options.output_dir, "/medias/out")
        self.assertEqual(options.filename_suffix, ".small")

    def test_video_mode_defaults_and_merge(self):
        config = PluginConfig.from_dict({})
        self.assertEqual(config.default_video_mode, "encode")
        self.assertEqual(config.default_options().video_mode, "encode")
        config = PluginConfig.from_dict({"default_video_mode": "COPY"})
        self.assertEqual(config.default_video_mode, "copy")
        self.assertEqual(config.default_options().video_mode, "copy")

    def test_scan_roots_parsing(self):
        # 默认空列表：自动使用 MoviePilot 媒体库目录
        self.assertEqual(PluginConfig.from_dict({}).scan_roots, [])
        self.assertIn("scan_roots", PluginConfig.from_dict({}).to_dict())
        # 列表 / 逗号 / 换行字符串都兼容，且去重
        self.assertEqual(
            PluginConfig.from_dict({"scan_roots": ["/medias/Movies", "/medias/TV"]}).scan_roots,
            ["/medias/Movies", "/medias/TV"],
        )
        self.assertEqual(
            PluginConfig.from_dict(
                {"scan_roots": "/medias/Movies, /medias/TV\n/medias/Movies\n"}
            ).scan_roots,
            ["/medias/Movies", "/medias/TV"],
        )
        self.assertEqual(
            PluginConfig.from_dict({"scan_roots": None}).scan_roots,
            [],
        )
        # 往返序列化保持一致
        config = PluginConfig.from_dict({"scan_roots": ["/a", "/b"]})
        self.assertEqual(PluginConfig.from_dict(config.to_dict()).scan_roots, ["/a", "/b"])
        # path_within_roots 便捷方法
        self.assertTrue(config.path_within_roots("/a/movie.mkv", ["/a"]))
        self.assertFalse(config.path_within_roots("/b/movie.mkv", ["/a"]))


class JobOptionsTest(unittest.TestCase):
    def test_normalization(self):
        options = JobOptions.from_dict(
            {
                "container": "MP4",
                "codec": "HEVC",
                "quality_mode": "bitrate",
                "quality": 3500,
                "preset": "slow",
                "resolution": "custom",
                "custom_width": 1279,
                "fps": "custom",
                "fps_custom": "24000/1001",
                "audio_codec": "copy",
                "audio_streams": "first",
                "subtitle_mode": "drop",
                "pixel_format": "10bit",
                "hdr": "keep",
                "acceleration": "auto",
                "hw_decode": "cpu",
                "output_mode": "directory",
                "output_dir": "/medias/out",
                "filename_suffix": "/bad\\name",
            }
        )
        self.assertEqual(options.container, "mp4")
        self.assertEqual(options.codec, "hevc")
        self.assertEqual(options.quality_mode, "bitrate")
        self.assertEqual(options.quality, 3500)
        self.assertEqual(options.custom_width, 1278)  # 强制偶数
        self.assertEqual(options.fps, "custom")
        self.assertEqual(options.target_fps, Fraction(24000, 1001))
        self.assertEqual(options.filename_suffix, "badname")
        self.assertEqual(options.audio_streams, "first")
        self.assertEqual(options.validate(), [])

    def test_quality_clamped_by_codec(self):
        options = JobOptions.from_dict({"codec": "av1", "quality_mode": "crf", "quality": 60})
        self.assertEqual(options.quality, 60)
        options = JobOptions.from_dict({"codec": "h264", "quality_mode": "crf", "quality": 60})
        self.assertEqual(options.quality, 21)  # h264 上限 51，恢复默认
        options = JobOptions.from_dict({"codec": "hevc", "quality_mode": "crf", "quality": "-5"})
        self.assertEqual(options.quality, 23)

    def test_custom_fps_aliases(self):
        options = JobOptions.from_dict({"fps": "23.976"})
        self.assertEqual(options.fps, "23.976")
        self.assertEqual(options.target_fps, Fraction(24000, 1001))
        self.assertEqual(options.frame_rate_filter, "24000/1001")
        options = JobOptions.from_dict({"fps": "24000/1001"})
        self.assertEqual(options.fps, "custom")
        self.assertEqual(options.fps_custom, "24000/1001")
        self.assertEqual(filter_expression_fps(options.fps_custom), "24000/1001")
        self.assertEqual(parse_fps("30000/1001"), Fraction(30000, 1001))
        self.assertIsNone(parse_fps("bad"))
        self.assertIsNone(parse_fps("0"))

    def test_validation(self):
        self.assertTrue(JobOptions.from_dict({"container": "mp4", "codec": "vp9"}).validate())
        self.assertTrue(JobOptions.from_dict({"container": "mp4", "audio_codec": "flac"}).validate())
        self.assertTrue(
            JobOptions.from_dict(
                {"output_mode": "directory", "output_dir": "relative/path"}
            ).validate()
        )
        self.assertTrue(
            JobOptions.from_dict({"output_mode": "directory", "output_dir": ""}).validate()
        )
        self.assertTrue(JobOptions.from_dict({"resolution": "custom", "custom_width": 10}).validate())
        self.assertTrue(JobOptions.from_dict({"fps": "custom", "fps_custom": "abc"}).validate())
        # 默认参数（空后缀 + 成功后删除源文件）即原地替换，校验通过
        defaults = JobOptions()
        self.assertEqual(defaults.filename_suffix, "")
        self.assertTrue(defaults.remove_source)
        self.assertEqual(defaults.validate(), [])
        # 显式关闭“成功后删除源文件”后，同目录空后缀被拒绝（会覆盖源文件）
        self.assertTrue(
            JobOptions.from_dict(
                {"filename_suffix": "", "output_mode": "sibling", "remove_source": False}
            ).validate()
        )
        # 开启“成功后删除源文件”后允许原地替换源文件
        self.assertEqual(
            JobOptions.from_dict(
                {"filename_suffix": "", "output_mode": "sibling", "remove_source": True}
            ).validate(),
            [],
        )
        self.assertFalse(
            JobOptions.from_dict(
                {"filename_suffix": "", "output_mode": "directory", "output_dir": "/medias/out"}
            ).validate()
        )


class PathSafetyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="videotranscoder-config-")
        self.root = pathlib.Path(self.temp.name)
        self.media = self.root / "media"
        self.media.mkdir()
        self.video = self.media / "movie (2024).mkv"
        self.video.write_bytes(b"not really a video")
        self.other = self.root / "other"
        self.other.mkdir()
        self.other_video = self.other / "movie.mp4"
        self.other_video.write_bytes(b"x")

    def tearDown(self):
        self.temp.cleanup()

    def test_is_video_file(self):
        self.assertTrue(is_video_file("a.MKV"))
        self.assertTrue(is_video_file("a.mp4"))
        self.assertFalse(is_video_file("a.txt"))
        self.assertFalse(is_video_file("no-extension"))

    def test_path_within_roots_respects_segment_boundaries(self):
        self.assertTrue(path_within_roots("/media/movie.mkv", ["/media"]))
        self.assertTrue(path_within_roots("/media", ["/media"]))
        self.assertFalse(path_within_roots("/media2/movie.mkv", ["/media"]))
        self.assertFalse(path_within_roots("/other/movie.mkv", ["/media", "/nas"]))

    def test_validate_source_path(self):
        self.assertIsNone(validate_source_path(str(self.video), [str(self.media)]))
        self.assertIn("不在允许的根目录", validate_source_path(str(self.video), [str(self.other)]))
        self.assertIn("不是常见的视频文件", validate_source_path(str(self.media / "a.txt"), [str(self.media)]))
        self.assertIn("文件不存在", validate_source_path(str(self.media / "missing.mkv"), [str(self.media)]))
        self.assertIn("绝对路径", validate_source_path("relative.mkv", [str(self.media)]))
        (self.media / "a.txt").write_text("x")
        self.assertIn("不是常见的视频文件", validate_source_path(str(self.media / "a.txt"), [str(self.media)]))

    def test_build_output_path_sibling_and_unique(self):
        config = PluginConfig.from_dict({"allowed_roots": [str(self.media)]})
        options = JobOptions.from_dict({"container": "mkv", "filename_suffix": ".transcoded"})
        dest, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(error)
        self.assertEqual(dest.name, "movie (2024).transcoded.mkv")
        # 已存在同名文件时自动追加序号
        dest.write_text("existing")
        dest2, error2 = build_output_path(str(self.video), options, config)
        self.assertIsNone(error2)
        self.assertEqual(dest2.name, "movie (2024).transcoded (2).mkv")
        self.assertEqual(dest2.parent, self.media)

    def test_build_output_path_overwrite(self):
        config = PluginConfig.from_dict({"allowed_roots": [str(self.media)]})
        options = JobOptions.from_dict(
            {"container": "mkv", "filename_suffix": ".transcoded", "overwrite_existing": True}
        )
        dest, _ = build_output_path(str(self.video), options, config)
        dest.write_text("existing")
        dest2, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(error)
        self.assertEqual(dest2, dest)

    def test_build_output_path_directory_and_same_source(self):
        output = self.root / "out"
        config = PluginConfig.from_dict({"allowed_roots": [str(self.root)]})
        options = JobOptions.from_dict(
            {"container": "mp4", "output_mode": "directory", "output_dir": str(output), "filename_suffix": ""}
        )
        dest, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(error)
        self.assertEqual(dest, output / "movie (2024).mp4")
        # 同目录且后缀为空、但关闭删除源文件时会与源文件相同（覆盖风险）
        options = JobOptions.from_dict(
            {
                "container": "mkv",
                "output_mode": "sibling",
                "filename_suffix": "",
                "remove_source": False,
            }
        )
        _, error = build_output_path(str(self.video), options, config)
        self.assertIn("后缀", error)
        # 目录模式但输出目录与源目录相同 + 空后缀 + 关闭删除源文件
        options = JobOptions.from_dict(
            {
                "container": "mkv",
                "output_mode": "directory",
                "output_dir": str(self.media),
                "filename_suffix": "",
                "remove_source": False,
            }
        )
        _, error = build_output_path(str(self.video), options, config)
        self.assertIn("相同", error)

    def test_build_output_path_outside_roots(self):
        config = PluginConfig.from_dict({"allowed_roots": [str(self.media)]})
        options = JobOptions.from_dict(
            {"output_mode": "directory", "output_dir": str(self.other)}
        )
        _, error = build_output_path(str(self.video), options, config)
        self.assertIn("不在允许的根目录", error)

    def test_sanitize_suffix(self):
        self.assertEqual(sanitize_suffix(" .small/../x "), ".small..x")
        self.assertEqual(sanitize_suffix("\\bad\\"), "bad")

    def test_normalize_path_list(self):
        self.assertEqual(
            normalize_path_list(' "/a.mkv" \n/b.mkv\n/a.mkv\n '),
            ["/a.mkv", "/b.mkv"],
        )
        self.assertEqual(len(normalize_path_list([f"/{i}" for i in range(300)])), 200)


    def test_video_mode_normalization(self):
        self.assertEqual(JobOptions.from_dict({}).video_mode, "encode")
        self.assertEqual(JobOptions.from_dict({"video_mode": "COPY"}).video_mode, "copy")
        self.assertEqual(JobOptions.from_dict({"video_mode": "bogus"}).video_mode, "encode")
        # 复制视频流时忽略只有重新编码才需要的参数校验
        options = JobOptions.from_dict(
            {
                "video_mode": "copy",
                "container": "mp4",
                "codec": "vp9",
                "resolution": "custom",
                "custom_width": 10,
                "fps": "custom",
                "fps_custom": "bad",
            }
        )
        self.assertEqual(options.validate(), [])
        self.assertTrue(JobOptions.from_dict({"container": "mp4", "codec": "vp9"}).validate())


    def test_build_output_path_inplace_replace(self):
        config = PluginConfig.from_dict({"allowed_roots": [str(self.media)]})
        # 默认插件配置（空后缀 + 成功后删除源文件）端到端即原地替换
        default_config = PluginConfig.from_dict({"allowed_roots": [str(self.media)]})
        default_options = default_config.default_options()
        self.assertEqual(default_options.filename_suffix, "")
        self.assertTrue(default_options.remove_source)
        dest, error = build_output_path(str(self.video), default_options, default_config)
        self.assertIsNone(error)
        self.assertEqual(dest.resolve(), self.video.resolve())

        # 默认 JobOptions（空后缀 + 成功后删除源文件）同样原地替换
        dest, error = build_output_path(
            str(self.video), JobOptions.from_dict({"container": "mkv"}), config
        )
        self.assertIsNone(error)
        self.assertEqual(dest.resolve(), self.video.resolve())

        # 空后缀 + 成功后删除源文件 = 原地替换，输出路径就是源文件
        options = JobOptions.from_dict(
            {
                "container": "mkv",
                "output_mode": "sibling",
                "filename_suffix": "",
                "remove_source": True,
            }
        )
        dest, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(error)
        self.assertEqual(dest.resolve(), self.video.resolve())

        # 不开启删除源文件时仍然禁止同目录空后缀
        options = JobOptions.from_dict(
            {
                "container": "mkv",
                "output_mode": "sibling",
                "filename_suffix": "",
                "remove_source": False,
            }
        )
        dest, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(dest)
        self.assertIn("原地替换", error)

        # 目标容器不同（mkv → mp4）时，同名不同扩展名，成功后删除旧源文件
        options = JobOptions.from_dict(
            {
                "container": "mp4",
                "output_mode": "sibling",
                "filename_suffix": "",
                "remove_source": True,
            }
        )
        dest, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(error)
        self.assertEqual(dest, self.media / "movie (2024).mp4")

    def test_build_output_path_inplace_via_directory_mode(self):
        config = PluginConfig.from_dict({"allowed_roots": [str(self.media)]})
        options = JobOptions.from_dict(
            {
                "container": "mkv",
                "output_mode": "directory",
                "output_dir": str(self.media),
                "filename_suffix": "",
                "remove_source": True,
            }
        )
        dest, error = build_output_path(str(self.video), options, config)
        self.assertIsNone(error)
        self.assertEqual(dest.resolve(), self.video.resolve())
        # 已有同名输出且未开启 overwrite_existing 时不追加序号（因为就是源文件本身）
        self.assertFalse(any(item.name.startswith("movie (2024) (2)") for item in self.media.iterdir()))


class FolderExpansionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="videotranscoder-expand-")
        self.root = pathlib.Path(self.temp.name)
        self.library = self.root / "library"
        self.movies = self.library / "Movies"
        self.season = self.library / "TV" / "Show" / "Season 01"
        self.movies.mkdir(parents=True)
        self.season.mkdir(parents=True)
        self.movie = self.movies / "movie.mkv"
        self.movie.write_bytes(b"x")
        self.ep1 = self.season / "S01E01.mp4"
        self.ep1.write_bytes(b"x")
        self.ep2 = self.season / "S01E02.MKV"
        self.ep2.write_bytes(b"x")
        self.transcoded = self.season / "S01E01.transcoded.mkv"
        self.transcoded.write_bytes(b"x")
        (self.season / "notes.txt").write_text("x")

    def tearDown(self):
        self.temp.cleanup()

    def test_is_transcoded_output(self):
        self.assertTrue(is_transcoded_output("movie.transcoded.mkv", ".transcoded"))
        self.assertTrue(is_transcoded_output("movie.transcoded (2).mkv", ".transcoded"))
        self.assertFalse(is_transcoded_output("movie.mkv", ".transcoded"))
        self.assertFalse(is_transcoded_output("movie.transcoded.mkv", ""))
        self.assertEqual(transcoded_output_base("movie.transcoded.mkv", ".transcoded"), "movie")
        self.assertEqual(transcoded_output_base("movie.transcoded (2).mkv", ".transcoded"), "movie")
        self.assertIsNone(transcoded_output_base("movie.mkv", ".transcoded"))
        self.assertIsNone(transcoded_output_base(".transcoded.mkv", ".transcoded"))

    def test_collect_video_files_is_recursive_and_sorted(self):
        files, truncated = collect_video_files(str(self.library), limit=MAX_BATCH_JOBS)
        self.assertFalse(truncated)
        self.assertEqual(
            [pathlib.Path(item).name for item in files],
            ["movie.mkv", "S01E01.mp4", "S01E01.transcoded.mkv", "S01E02.MKV"],
        )

    def test_collect_video_files_excludes_transcoded_outputs(self):
        files, _ = collect_video_files(str(self.library), exclude_suffix=".transcoded")
        names = [pathlib.Path(item).name for item in files]
        self.assertNotIn("S01E01.transcoded.mkv", names)
        self.assertEqual(len(files), 3)

    def test_collect_video_files_limit(self):
        files, truncated = collect_video_files(str(self.season), limit=1)
        self.assertEqual(len(files), 1)
        self.assertTrue(truncated)

    def test_iter_video_files_matches_collect_video_files(self):
        # 无 exclude_suffix / 有 exclude_suffix 两种逻辑都必须与 collect_video_files 一致
        collected, _ = collect_video_files(str(self.library))
        self.assertEqual(list(iter_video_files(str(self.library))), collected)
        collected, _ = collect_video_files(str(self.library), exclude_suffix=".transcoded")
        self.assertEqual(
            list(iter_video_files(str(self.library), exclude_suffix=".transcoded")),
            collected,
        )
        # 非目录返回空生成器
        self.assertEqual(list(iter_video_files(str(self.root / "missing"))), [])
        self.assertEqual(list(iter_video_files(str(self.movie))), [])

    def test_iter_video_files_is_stable_and_sorted(self):
        files = list(iter_video_files(str(self.library)))
        self.assertEqual(files, sorted(files))
        names = [pathlib.Path(item).name for item in files]
        self.assertEqual(
            names,
            ["movie.mkv", "S01E01.mp4", "S01E01.transcoded.mkv", "S01E02.MKV"],
        )
        # 只有当同目录内仍存在原片时才跳过插件输出
        self.assertIn(
            str(self.transcoded),
            list(iter_video_files(str(self.season))),
        )

    def test_expand_files_and_folders_with_deduplication(self):
        files, errors, truncated = expand_video_sources(
            [str(self.library), str(self.movie)], [str(self.root)]
        )
        self.assertEqual(errors, [])
        self.assertFalse(truncated)
        self.assertEqual(len(files), 4)
        self.assertEqual(files.count(str(self.movie)), 1)

    def test_expand_skips_transcoded_outputs(self):
        files, errors, _ = expand_video_sources(
            [str(self.library)], [str(self.root)], exclude_suffix=".transcoded"
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(files), 3)
        self.assertNotIn(str(self.transcoded), files)

    def test_expand_errors(self):
        empty = self.root / "empty"
        empty.mkdir()
        files, errors, _ = expand_video_sources([str(empty)], [str(self.root)])
        self.assertEqual(files, [])
        self.assertIn("没有找到视频文件", errors[0]["message"])

        files, errors, _ = expand_video_sources(["relative.mkv"], [str(self.root)])
        self.assertEqual(files, [])
        self.assertIn("绝对路径", errors[0]["message"])

        files, errors, _ = expand_video_sources([str(self.library)], [str(self.movies)])
        self.assertEqual(files, [])
        self.assertIn("允许的根目录", errors[0]["message"])

        files, errors, _ = expand_video_sources([str(self.root / "missing")], [str(self.root)])
        self.assertEqual(files, [])
        self.assertIn("不存在", errors[0]["message"])

        notes = self.season / "notes.txt"
        files, errors, _ = expand_video_sources([str(notes)], [str(self.root)])
        self.assertEqual(files, [])
        self.assertIn("不是常见的视频文件", errors[0]["message"])

    def test_expand_truncates_to_limit(self):
        files, errors, truncated = expand_video_sources(
            [str(self.library)], [str(self.root)], limit=2
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(files), 2)
        self.assertTrue(truncated)


    def test_output_is_collected_when_source_is_gone(self):
        folder = self.root / "only-output"
        folder.mkdir()
        (folder / "movie.transcoded.mkv").write_bytes(b"x")
        (folder / "episode.transcoded (2).mkv").write_bytes(b"x")
        files, truncated = collect_video_files(str(folder), exclude_suffix=".transcoded")
        self.assertFalse(truncated)
        self.assertEqual(
            [pathlib.Path(item).name for item in files],
            ["episode.transcoded (2).mkv", "movie.transcoded.mkv"],
        )
        files, errors, _ = expand_video_sources(
            [str(folder)], [str(self.root)], exclude_suffix=".transcoded"
        )
        self.assertEqual(errors, [])
        self.assertEqual(len(files), 2)

    def test_output_is_skipped_when_source_exists(self):
        folder = self.root / "with-source"
        folder.mkdir()
        (folder / "movie.mkv").write_bytes(b"x")
        (folder / "movie.transcoded.mkv").write_bytes(b"x")
        (folder / "episode.mp4").write_bytes(b"x")
        (folder / "episode.transcoded (2).mkv").write_bytes(b"x")
        files, _ = collect_video_files(str(folder), exclude_suffix=".transcoded")
        self.assertEqual(
            [pathlib.Path(item).name for item in files],
            ["episode.mp4", "movie.mkv"],
        )

    def test_output_only_folder_expands_without_error(self):
        folder = self.root / "outputs-only"
        folder.mkdir()
        (folder / "a.transcoded.mkv").write_bytes(b"x")
        (folder / "b.transcoded.mp4").write_bytes(b"x")
        files, errors, truncated = expand_video_sources(
            [str(folder)], [str(self.root)], exclude_suffix=".transcoded"
        )
        self.assertEqual(errors, [])
        self.assertFalse(truncated)
        self.assertEqual(sorted(pathlib.Path(item).name for item in files),
                         ["a.transcoded.mkv", "b.transcoded.mp4"])




if __name__ == "__main__":
    unittest.main(verbosity=2)

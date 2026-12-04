"""Offline unit tests for the subtitle rendering helpers.

渲染路径对 ffmpeg 的调用通过注入 ``runner`` 模拟；另外在系统装有 ffmpeg 时
跑一个真实的 ASS 绘图渲染用例（验证滤镜链本身可用）。
"""

import os
import pathlib
import re
import shutil
import sys
import tempfile
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # plugins.v2/aisubv2

from translate import ass_engine  # noqa: E402
from translate.subtitle_render import (  # noqa: E402
    BITMAP_RENDER_FPS,
    RenderError,
    StateFrame,
    build_cues_from_states,
    parse_signalstats_ymax,
    render_ass_drawings,
    render_bitmap_track,
    write_filtered_ass,
)


DRAWING_ASS = """\
[Script Info]
ScriptType: v4.00+
PlayResX: 320
PlayResY: 240

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,24,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.50,0:00:01.00,Default,,0,0,0,,普通对白
Dialogue: 0,0:00:03.00,0:00:04.00,Default,,0,0,0,,{\\p1}m 10 10 l 310 10 310 230 10 230{\\p0}
"""


def write_png(path, size=128):
    pathlib.Path(path).write_bytes(b"\x89PNG\r\n" + b"x" * size)


class FakeRunner:
    """模拟 ffmpeg：按预置状态写出帧文件和 signalstats 元数据。"""

    def __init__(self, states=None, frame_ymax=None):
        # states: list[(pts, ymax)]；frame_ymax: 直接指定逐帧 YMAX（用于异常用例）
        self.states = states or []
        self.frame_ymax = frame_ymax
        self.commands = []

    def __call__(self, command, stdout=None, stderr=None):
        self.commands.append(list(command))
        command = list(command)
        output = command[-1]
        if "-vf" in command:  # ASS 绘图：按 select 表达式生成对应帧序号
            filters = command[command.index("-vf") + 1]
            match = re.search(r"select='([^']*)'", filters)
            indexes = [int(x) for x in re.findall(r"eq\(n,(\d+)\)", match.group(1))] if match else []
            for index in indexes:
                write_png(output.replace("%d", str(index)))
            return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

        filters = command[command.index("-filter_complex") + 1]
        stats_match = re.search(r"metadata=mode=print:file=([^,\]]+)", filters)
        stats_path = stats_match.group(1) if stats_match else None

        if self.frame_ymax is not None:
            values = list(self.frame_ymax)
            points = list(range(len(values)))
        else:
            points = [pts for pts, _ in self.states]
            values = [ymax for _, ymax in self.states]
        for pts in points:
            write_png(output.replace("%d", str(pts)))
        if stats_path:
            lines = [f"[Parsed_metadata_3 @ 0x1] lavfi.signalstats.YMAX={value:.4f}" for value in values]
            pathlib.Path(stats_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")


class ParseYmaxTest(unittest.TestCase):
    def test_parse_signalstats_ymax(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "stats.txt")
            pathlib.Path(path).write_text(
                "[Parsed_metadata_3 @ 0x1] lavfi.signalstats.YMAX=16.0000\n"
                "[Parsed_metadata_3 @ 0x1] lavfi.signalstats.YMAX=218.2500\n"
                "[Parsed_metadata_3 @ 0x1] lavfi.signalstats.YMAX=0.0\n",
                encoding="utf-8",
            )
            self.assertEqual(parse_signalstats_ymax(path), [16.0, 218.25, 0.0])

    def test_missing_file(self):
        self.assertEqual(parse_signalstats_ymax("/nonexistent/stats.txt"), [])


class BuildCuesTest(unittest.TestCase):
    def _state(self, time_ms, ymax, name=None, image_hash=""):
        name = name or f"frame_{time_ms}.png"
        return StateFrame(time_ms, name, ymax, image_hash)

    def test_blank_states_are_dropped(self):
        states = [
            self._state(0, 16),
            self._state(1000, 220),
            self._state(2000, 16),
            self._state(3000, 210),
            self._state(4000, 16),
        ]
        cues = build_cues_from_states(states)
        self.assertEqual(
            [(cue.start_ms, cue.end_ms, cue.image_path) for cue in cues],
            [(1000, 2000, "frame_1000.png"), (3000, 4000, "frame_3000.png")],
        )

    def test_identical_images_are_merged(self):
        states = [
            self._state(1000, 220, "a.png", "hash-a"),
            self._state(1200, 220, "b.png", "hash-a"),
            self._state(2000, 16),
        ]
        cues = build_cues_from_states(states)
        self.assertEqual([(cue.start_ms, cue.end_ms) for cue in cues], [(1000, 2000)])

    def test_short_fade_step_is_merged(self):
        states = [
            self._state(1000, 60, "dim.png"),  # 淡入第一步，仅 200ms
            self._state(1200, 220, "bright.png"),
            self._state(3000, 16),
        ]
        cues = build_cues_from_states(states)
        self.assertEqual(len(cues), 1)
        self.assertEqual((cues[0].start_ms, cues[0].end_ms), (1000, 3000))
        self.assertEqual(cues[0].image_path, "bright.png")

    def test_quick_text_switch_is_not_merged(self):
        states = [
            self._state(1000, 220, "a.png", "hash-a"),
            self._state(2500, 215, "b.png", "hash-b"),
            self._state(4000, 16),
        ]
        cues = build_cues_from_states(states)
        self.assertEqual(
            [(cue.start_ms, cue.end_ms) for cue in cues], [(1000, 2500), (2500, 4000)]
        )

    def test_last_state_is_clamped_to_video_duration(self):
        states = [self._state(1000, 220), self._state(1500, 16)]
        cues = build_cues_from_states(states[:1], end_limit_ms=1200)
        self.assertEqual((cues[0].start_ms, cues[0].end_ms), (1000, 1200))

    def test_empty(self):
        self.assertEqual(build_cues_from_states([]), [])


class WriteFilteredAssTest(unittest.TestCase):
    def test_only_selected_events_are_written(self):
        document = ass_engine.parse_ass_document(DRAWING_ASS)
        drawings = [event for event in document.events if event.has_drawing]
        self.assertEqual(len(drawings), 1)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "filtered.ass")
            write_filtered_ass(document, drawings, path)
            text = pathlib.Path(path).read_text(encoding="utf-8")
        self.assertIn("[Script Info]", text)
        self.assertIn("PlayResX: 320", text)
        self.assertIn("[Events]", text)
        self.assertEqual(text.count("Dialogue:"), 1)
        self.assertNotIn("普通对白", text)
        self.assertIn("{\\p1}", text)


class RenderAssDrawingsTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="aisubv2-render-"))

    def tearDown(self):
        shutil.rmtree(self.tmpdir, True)

    def _ass(self):
        path = self.tmpdir / "drawings.ass"
        path.write_text(DRAWING_ASS, encoding="utf-8")
        return str(path)

    def test_render_drawing_events_offline(self):
        runner = FakeRunner()
        work_dir = self.tmpdir / "work"
        work_dir.mkdir()
        cues = render_ass_drawings(self._ass(), str(work_dir), runner=runner)

        self.assertEqual(len(cues), 1)
        self.assertEqual((cues[0].start_ms, cues[0].end_ms), (3000, 4000))
        self.assertTrue(os.path.isfile(cues[0].image_path))
        command = runner.commands[0]
        self.assertIn("color=c=black:s=320x240:r=10", command[command.index("-i") + 1])
        filters = command[command.index("-vf") + 1]
        self.assertIn("ass=", filters)
        self.assertNotIn("scale=", filters)  # 320 宽小于 1280，不缩放

    def test_no_drawing_events_returns_empty(self):
        path = self.tmpdir / "plain.ass"
        path.write_text(
            "[Script Info]\nScriptType: v4.00+\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,hello\n",
            encoding="utf-8",
        )
        runner = FakeRunner()
        work_dir = self.tmpdir / "work"
        work_dir.mkdir()
        self.assertEqual(render_ass_drawings(str(path), str(work_dir), runner=runner), [])
        self.assertEqual(runner.commands, [])


class BitmapChunkRunner:
    """模拟分段渲染的 ffmpeg：每段按相对时间写状态帧 + signalstats。"""

    def __init__(self, ymax_override=None):
        self.commands = []
        self.ymax_override = ymax_override

    def __call__(self, command, stdout=None, stderr=None):
        command = list(command)
        self.commands.append(command)
        seek_s = float(command[command.index("-ss") + 1])
        color_spec = command[command.index("-i") + 1]
        fps = int(re.search(r":r=(\d+):", color_spec).group(1))
        filters = command[command.index("-filter_complex") + 1]
        stats_path = re.search(r"metadata=mode=print:file=([^,\]]+)", filters).group(1)
        output = command[-1]

        if self.ymax_override is not None:
            states = [(0, value) for value in self.ymax_override]
        elif seek_s == 0:
            states = [(0.0, 16.0), (10.0, 218.0), (11.0, 16.0)]
        else:
            # 第一秒是上一段重叠区，应被丢弃；10 秒处才是本段字幕
            states = [(0.0, 16.0), (1.0, 218.0), (10.0, 218.0), (11.0, 16.0)]
        for seconds, ymax in states:
            pts = int(round(seconds * fps))
            write_png(output.replace("%d", str(pts)))
        pathlib.Path(stats_path).write_text(
            "\n".join(
                f"[Parsed_metadata_3 @ 0x1] lavfi.signalstats.YMAX={ymax:.4f}"
                for _seconds, ymax in states
            )
            + "\n",
            encoding="utf-8",
        )
        return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")


class RenderBitmapTrackTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="aisubv2-render-bmp-"))
        self.work_dir = self.tmpdir / "work"
        self.work_dir.mkdir()
        self.meta = {
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080},
                {"codec_type": "subtitle", "codec_name": "hdmv_pgs_subtitle"},
            ],
            "format": {"duration": "600.0"},
        }

    def tearDown(self):
        shutil.rmtree(self.tmpdir, True)

    def test_render_bitmap_track_offline(self):
        runner = BitmapChunkRunner()
        cues = render_bitmap_track("/media/Movie.mkv", 1, self.meta, str(self.work_dir), runner=runner)

        # 600s -> 3 段（0/240/480）；每段包含 10-11s 的相对字幕；重叠区（1s）被丢弃
        self.assertEqual(
            [(cue.start_ms, cue.end_ms) for cue in cues],
            [(10_000, 11_000), (247_000, 248_000), (487_000, 488_000)],
        )
        for cue in cues:
            self.assertTrue(os.path.isfile(cue.image_path))
        self.assertEqual(len(runner.commands), 3)
        first = runner.commands[0]
        filters = first[first.index("-filter_complex") + 1]
        self.assertIn("[1:s:1]overlay", filters)
        self.assertIn("mpdecimate", filters)
        self.assertIn("signalstats", filters)
        self.assertIn("metadata=mode=print", filters)
        self.assertIn("scale=1280:-2", filters)
        self.assertIn(f"r={BITMAP_RENDER_FPS}:", first[first.index("-i") + 1])
        # 分段 seek：第二段带 3 秒重叠
        second = runner.commands[1]
        self.assertEqual(second[second.index("-ss") + 1], "237.000")
        self.assertEqual(second[second.index("-t") + 1], "243.000")

    def test_no_output_raises(self):
        runner = BitmapChunkRunner(ymax_override=[])
        # 每段都没有帧输出 -> 状态列表为空
        class EmptyRunner(BitmapChunkRunner):
            def __call__(self, command, stdout=None, stderr=None):
                command = list(command)
                self.commands.append(command)
                filters = command[command.index("-filter_complex") + 1]
                stats_path = re.search(r"metadata=mode=print:file=([^,\]]+)", filters).group(1)
                pathlib.Path(stats_path).write_text("", encoding="utf-8")
                return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

        with self.assertRaises(RenderError):
            render_bitmap_track("/media/Movie.mkv", 0, self.meta, str(self.work_dir), runner=EmptyRunner())

    def test_state_count_mismatch_raises(self):
        """图片数量与亮度状态数量不一致时必须报错（避免时间轴错位）。"""

        class MismatchRunner(BitmapChunkRunner):
            def __call__(self, command, stdout=None, stderr=None):
                command = list(command)
                self.commands.append(command)
                filters = command[command.index("-filter_complex") + 1]
                stats_path = re.search(r"metadata=mode=print:file=([^,\]]+)", filters).group(1)
                output = command[-1]
                write_png(output.replace("%d", "0"))
                write_png(output.replace("%d", "5"))
                pathlib.Path(stats_path).write_text(
                    "[Parsed_metadata_3 @ 0x1] lavfi.signalstats.YMAX=218.0\n",
                    encoding="utf-8",
                )
                return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

        with self.assertRaises(RenderError):
            render_bitmap_track(
                "/media/Movie.mkv", 0, self.meta, str(self.work_dir), runner=MismatchRunner()
            )

    def test_missing_duration_raises(self):
        meta = {"streams": [{"codec_type": "video", "width": 1920, "height": 1080}]}
        runner = BitmapChunkRunner()
        with self.assertRaises(RenderError):
            render_bitmap_track("/media/Movie.mkv", 0, meta, str(self.work_dir), runner=runner)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg 未安装，跳过真实渲染测试")
class RealFfmpegRenderTest(unittest.TestCase):
    def test_render_ass_drawing_with_real_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp:
            ass_path = os.path.join(tmp, "drawing.ass")
            pathlib.Path(ass_path).write_text(DRAWING_ASS, encoding="utf-8")
            work_dir = os.path.join(tmp, "work")
            os.makedirs(work_dir)
            cues = render_ass_drawings(ass_path, work_dir)
            self.assertEqual(len(cues), 1)
            self.assertEqual((cues[0].start_ms, cues[0].end_ms), (3000, 4000))
            self.assertGreater(os.path.getsize(cues[0].image_path), 400, "应生成非空 PNG")


if __name__ == "__main__":
    unittest.main()

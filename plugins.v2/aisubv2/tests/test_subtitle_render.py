"""Offline unit tests for the subtitle rendering helpers.

渲染路径对 ffmpeg/ffprobe 的调用通过注入 ``runner`` 模拟；另外在系统装有
ffmpeg 时跑一个真实的 ASS 绘图渲染用例（验证滤镜链本身可用）。
"""

import json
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
    RenderError,
    frames_to_intervals,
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


class FakeRunner:
    """模拟 ffprobe/ffmpeg：按 select 表达式创建对应帧文件。"""

    def __init__(self, probe_frames=None):
        self.commands = []
        self.probe_frames = probe_frames

    def __call__(self, command, stdout=None, stderr=None):
        self.commands.append(list(command))
        if str(command[0]).endswith("ffprobe"):
            payload = {"frames": self.probe_frames or []}
            return types.SimpleNamespace(
                returncode=0,
                stdout=json.dumps(payload).encode("utf-8"),
                stderr=b"",
            )
        output = command[-1]
        filters = ""
        if "-vf" in command:
            filters = command[command.index("-vf") + 1]
        elif "-filter_complex" in command:
            filters = command[command.index("-filter_complex") + 1]
        expression = filters.split("select='", 1)[1].split("'", 1)[0]
        indexes = [int(value) for value in re.findall(r"eq\(n,(\d+)\)", expression)]
        for index in indexes:
            path = output.replace("%d", str(index))
            pathlib.Path(path).write_bytes(b"\x89PNG\r\n" + b"x" * 128)
        return types.SimpleNamespace(returncode=0, stdout=b"", stderr=b"")


class FramesTest(unittest.TestCase):
    def test_frames_with_duration(self):
        frames = [
            {"pts_time": "1.0", "duration_time": "1.5"},
            {"pts_time": "4.0", "duration_time": "1.5"},
        ]
        self.assertEqual(
            frames_to_intervals(frames, duration_ms=60_000),
            [(1000, 2500), (4000, 5500)],
        )

    def test_frames_without_duration_use_next_start(self):
        frames = [{"pts_time": "1.0"}, {"pts_time": "4.0"}]
        intervals = frames_to_intervals(frames, duration_ms=60_000)
        self.assertEqual(intervals[0], (1000, 4000))
        self.assertEqual(intervals[1], (4000, 7000))  # 最后一帧默认 3 秒

    def test_last_frame_clamped_to_video_duration(self):
        frames = [{"pts_time": "58.0"}]
        self.assertEqual(frames_to_intervals(frames, duration_ms=60_000), [(58_000, 60_000)])

    def test_malformed_frames_are_ignored(self):
        frames = [{"pts_time": "bad"}, {"duration_time": "1"}, {"pts_time": "2.0"}]
        self.assertEqual(frames_to_intervals(frames, duration_ms=60_000), [(2000, 5000)])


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
        for cue in cues:
            self.assertTrue(os.path.isfile(cue.image_path))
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


class RenderBitmapTrackTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="aisubv2-render-bmp-"))
        self.meta = {
            "streams": [
                {"codec_type": "video", "width": 1920, "height": 1080},
                {"codec_type": "subtitle", "codec_name": "hdmv_pgs_subtitle"},
            ],
            "format": {"duration": "60.0"},
        }

    def tearDown(self):
        shutil.rmtree(self.tmpdir, True)

    def test_render_bitmap_track_offline(self):
        runner = FakeRunner(
            probe_frames=[
                {"pts_time": "1.0", "duration_time": "1.0"},
                {"pts_time": "3.0", "duration_time": "1.5"},
            ]
        )
        work_dir = self.tmpdir / "work"
        work_dir.mkdir()
        cues = render_bitmap_track(
            "/media/Movie.mkv", 1, self.meta, str(work_dir), runner=runner
        )

        self.assertEqual([(cue.start_ms, cue.end_ms) for cue in cues], [(1000, 2000), (3000, 4500)])
        for cue in cues:
            self.assertTrue(os.path.isfile(cue.image_path))
        ffmpeg_command = runner.commands[-1]
        filter_complex = ffmpeg_command[ffmpeg_command.index("-filter_complex") + 1]
        self.assertIn("[0:s:1]overlay", filter_complex)
        self.assertIn("scale=1280:-2", filter_complex)

    def test_no_frames_raises(self):
        runner = FakeRunner(probe_frames=[])
        work_dir = self.tmpdir / "work"
        work_dir.mkdir()
        with self.assertRaises(RenderError):
            render_bitmap_track("/media/Movie.mkv", 0, self.meta, str(work_dir), runner=runner)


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
            self.assertGreater(
                os.path.getsize(cues[0].image_path), 400, "应生成非空 PNG"
            )


if __name__ == "__main__":
    unittest.main()

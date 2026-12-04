"""Offline unit tests for the ASS/SSA -> SRT conversion engine.

Run with::

    python3 -m unittest discover -s plugins.v2/aisubv2/tests -p 'test_ass_engine.py' -v
"""

import os
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # plugins.v2/aisubv2

from translate.ass_engine import (  # noqa: E402
    ASS_CODECS,
    AssError,
    clean_ass_text,
    convert_ass_file,
    convert_ass_text,
    find_embedded_ass_streams,
    find_external_ass_subtitles,
    format_timestamp,
    parse_ass,
    parse_ass_document,
)


SAMPLE_ASS = """\
[Script Info]
; Sample ASS from the wild
ScriptType: v4.00+
WrapStyle: 0
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, Alignment
Style: Default,Arial,48,&H00FFFFFF,2

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:01.00,0:00:02.50,Default,,0,0,0,,Hello\\Nworld
Dialogue: 0,0:00:03.00,0:00:04.00,Default,,0,0,0,,{\\an8\\i1}Top italic{\\i0} with comma, inside
Dialogue: 0,0:00:04.10,0:00:05.00,Default,,0,0,0,,{\\pos(960,1080)}Bottom positioned
Dialogue: 0,0:00:05.10,0:00:06.00,Default,,0,0,0,,{\\p1}m 0 0 l 100 0 100 100 0 100{\\p0}
Dialogue: 0,0:00:06.10,0:00:07.00,Default,,0,0,0,,{\\k20}Ka{\\k30}ra{\\k10}oke
Comment: 0,0:00:07.10,0:00:08.00,Default,,0,0,0,,This is a comment
Dialogue: 0,0:00:08.10,0:00:09.00,Default,,0,0,0,,Hard\\hspace and soft\\nbreak
"""

EXPECTED_SRT = """\
1
00:00:01,000 --> 00:00:02,500
Hello
world

2
00:00:03,000 --> 00:00:04,000
Top italic with comma, inside

3
00:00:04,100 --> 00:00:05,000
Bottom positioned

4
00:00:06,100 --> 00:00:07,000
Karaoke

5
00:00:08,100 --> 00:00:09,000
Hard space and soft
break
"""


class TimestampTest(unittest.TestCase):
    def test_format_timestamp(self):
        self.assertEqual(format_timestamp(0), "00:00:00,000")
        self.assertEqual(format_timestamp(1), "00:00:00,001")
        self.assertEqual(format_timestamp(61_500), "00:01:01,500")
        self.assertEqual(format_timestamp(3_600_000), "01:00:00,000")
        self.assertEqual(format_timestamp(3_723_456), "01:02:03,456")
        # Negative values must never produce a broken SRT timestamp.
        self.assertEqual(format_timestamp(-10), "00:00:00,000")

    def test_timestamp_fraction_widths(self):
        base = (
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        )
        lines = [
            "Dialogue: 0,0:00:01.5,0:00:02.50,Default,,0,0,0,,one",
            "Dialogue: 0,0:00:03.123,0:00:04.000,Default,,0,0,0,,two",
        ]
        cues = parse_ass(base + "\n".join(lines))
        self.assertEqual([(c.start_ms, c.end_ms) for c in cues], [(1500, 2500), (3123, 4000)])


class CleanTextTest(unittest.TestCase):
    def test_override_blocks_are_removed(self):
        self.assertEqual(clean_ass_text("{\\an8\\i1}Hello{\\i0}"), "Hello")
        self.assertEqual(clean_ass_text("{\\pos(10,20)}Top"), "Top")
        self.assertEqual(clean_ass_text("{\\k20}Ka{\\k30}ra"), "Kara")

    def test_line_breaks_and_hard_spaces(self):
        self.assertEqual(clean_ass_text("A\\Nline"), "A\nline")
        self.assertEqual(clean_ass_text("A\\nline"), "A\nline")
        self.assertEqual(clean_ass_text("hard\\hspace"), "hard space")

    def test_zero_width_characters_are_stripped(self):
        self.assertEqual(clean_ass_text("A\u200bB\ufeffC"), "ABC")

    def test_drawing_payload_is_dropped(self):
        self.assertEqual(clean_ass_text("{\\p1}m 0 0 l 100 0{\\p0}"), "")
        self.assertEqual(clean_ass_text("{\\p1}m 0 0 l 100 0{\\p0}text"), "text")
        self.assertEqual(clean_ass_text("{\\p1}m 0 0 l 100 0"), "")

    def test_blank_lines_are_dropped(self):
        self.assertEqual(clean_ass_text("first\\N\\Nsecond"), "first\nsecond")


class ParseAssTest(unittest.TestCase):
    def test_sample_file(self):
        cues = parse_ass(SAMPLE_ASS)
        self.assertEqual(
            [(cue.start_ms, cue.end_ms) for cue in cues],
            [(1000, 2500), (3000, 4000), (4100, 5000), (6100, 7000), (8100, 9000)],
        )
        self.assertEqual(cues[0].text, "Hello\nworld")
        self.assertEqual(cues[1].text, "Top italic with comma, inside")
        self.assertEqual(cues[2].text, "Bottom positioned")
        self.assertEqual(cues[3].text, "Karaoke")
        self.assertEqual(cues[4].text, "Hard space and soft\nbreak")

    def test_convert_ass_text_returns_expected_srt(self):
        self.assertEqual(convert_ass_text(SAMPLE_ASS), EXPECTED_SRT)

    def test_ssa_v4_format(self):
        ssa = (
            "[Script Info]\n"
            "ScriptType: v4.00\n"
            "\n"
            "[V4 Styles]\n"
            "Format: Name, Fontname\n"
            "Style: Default,Arial\n"
            "\n"
            "[Events]\n"
            "Format: Marked, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: Marked=0,0:00:01.00,0:00:02.00,Default,,0,0,0,,Hello, SSA\n"
        )
        cues = parse_ass(ssa)
        self.assertEqual(len(cues), 1)
        self.assertEqual(cues[0].start_ms, 1000)
        self.assertEqual(cues[0].text, "Hello, SSA")

    def test_custom_field_order_is_followed(self):
        custom = (
            "[Events]\n"
            "Format: Start, End, Layer, Text\n"
            "Dialogue: 0:00:02.00,0:00:03.00,0,Second first\n"
        )
        cues = parse_ass(custom)
        self.assertEqual(len(cues), 1)
        self.assertEqual((cues[0].start_ms, cues[0].end_ms), (2000, 3000))
        self.assertEqual(cues[0].text, "Second first")

    def test_parse_document_tracks_drawing_events_and_header(self):
        sample = (
            "[Script Info]\n"
            "ScriptType: v4.00+\n"
            "PlayResX: 1920\n"
            "PlayResY: 1080\n"
            "\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname\n"
            "Style: Default,Arial\n"
            "\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,普通对白\n"
            "Dialogue: 0,0:00:03.00,0:00:04.00,Default,,0,0,0,,{\\p1}m 0 0 l 100 0{\\p0}\n"
            "Dialogue: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,{\\p1}m 0 0 l 100 0{\\p0}文字\n"
            "Comment: 0,0:00:07.00,0:00:08.00,Default,,0,0,0,,注释不参与\n"
        )
        document = parse_ass_document(sample)
        self.assertIn("[Script Info]", document.header)
        self.assertIn("PlayResX: 1920", document.header)
        self.assertIn("Style: Default,Arial", document.header)
        self.assertEqual(
            document.format_line,
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        )
        self.assertEqual(len(document.events), 3)
        self.assertFalse(document.events[0].has_drawing)
        self.assertTrue(document.events[1].has_drawing)
        self.assertTrue(document.events[2].has_drawing)
        self.assertEqual(document.events[2].text, "文字")
        self.assertIn("\\p1", document.events[2].raw_line)
        # parse_ass 仍只输出文本字幕（纯绘图事件被丢弃）
        self.assertEqual([cue.text for cue in parse_ass(sample)], ["普通对白", "文字"])

    def test_fonts_graphics_and_legacy_event_lines_are_ignored(self):
        body = (
            "[Script Info]\n"
            "ScriptType: v4.00\n"
            "\n"
            "[Fonts]\n"
            "fontname: Arial\n"
            "!![embedded font data]\n"
            "\n"
            "[Graphics]\n"
            "filename: logo.png\n"
            "!![embedded image data]\n"
            "\n"
            "[Events]\n"
            "Format: Marked, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: Marked=0,0:00:01.00,0:00:02.00,Default,,0,0,0,,hello\n"
            "Picture: Marked=0,0:00:03.00,0:00:04.00,Default,,0,0,0,logo.bmp\n"
        )
        cues = parse_ass(body)
        self.assertEqual([cue.text for cue in cues], ["hello"])

    def test_out_of_order_events_are_sorted(self):
        body = (
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:05.00,0:00:06.00,Default,,0,0,0,,second\n"
            "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,first\n"
        )
        self.assertEqual([cue.text for cue in parse_ass(body)], ["first", "second"])

    def test_malformed_events_are_ignored(self):
        body = (
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,not-a-time,0:00:02.00,Default,,0,0,0,,bad start\n"
            "Dialogue: 0,0:00:03.00,0:00:03.00,Default,,0,0,0,,empty duration\n"
            "Dialogue: 0,0:00:04.00,0:00:05.00,Default,,0,0,0,,{\\an8}\n"
            "Dialogue: 0,0:00:06.00,0:00:07.00,Default,,0,0,0,,good\n"
        )
        self.assertEqual([cue.text for cue in parse_ass(body)], ["good"])

    def test_text_outside_events_section_is_ignored(self):
        body = (
            "[Script Info]\n"
            "Dialogue: 0,0:00:01.00,0:00:02.00,Default,,0,0,0,,not an event\n"
        )
        self.assertEqual(parse_ass(body), [])

    def test_empty_input(self):
        self.assertEqual(parse_ass(""), [])
        self.assertEqual(parse_ass("\ufeff"), [])


class ConvertAssFileTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="aisubv2-ass-"))

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmpdir, True)

    def _write(self, name, text, encoding="utf-8"):
        path = self.tmpdir / name
        path.write_text(text, encoding=encoding)
        return str(path)

    def test_convert_file_writes_utf8_srt(self):
        source = self._write("Movie.chs.ass", SAMPLE_ASS)
        target = str(self.tmpdir / "Movie.chs.srt")
        count = convert_ass_file(source, target)
        self.assertEqual(count, 5)
        self.assertEqual(pathlib.Path(target).read_text(encoding="utf-8"), EXPECTED_SRT)
        self.assertFalse(os.path.exists(target + ".tmp"), "临时文件应被移动而不是残留")

    def test_convert_file_handles_bom(self):
        source = self._write("bom.ass", "\ufeff" + SAMPLE_ASS)
        target = str(self.tmpdir / "bom.srt")
        self.assertEqual(convert_ass_file(source, target), 5)

    def test_convert_file_falls_back_to_gbk(self):
        content = SAMPLE_ASS.replace("Hello", "你好").replace("Bottom positioned", "底部字幕")
        source = self._write("gbk.ass", content, encoding="gbk")
        target = str(self.tmpdir / "gbk.srt")
        convert_ass_file(source, target)
        converts = pathlib.Path(target).read_text(encoding="utf-8")
        self.assertIn("你好", converts)
        self.assertIn("底部字幕", converts)

    def test_convert_file_supports_utf16_bom(self):
        source = str(self.tmpdir / "utf16.ass")
        pathlib.Path(source).write_text(SAMPLE_ASS, encoding="utf-16")
        target = str(self.tmpdir / "utf16.srt")
        self.assertEqual(convert_ass_file(source, target), 5)
        self.assertIn("Hello", pathlib.Path(target).read_text(encoding="utf-8"))

    def test_convert_file_raises_without_cues(self):
        source = self._write("empty.ass", "[Script Info]\nScriptType: v4.00+\n")
        target = str(self.tmpdir / "empty.srt")
        with self.assertRaises(AssError):
            convert_ass_file(source, target)
        self.assertFalse(os.path.exists(target), "没有字幕时不应生成空 SRT 文件")


class FindExternalAssSubtitlesTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = pathlib.Path(tempfile.mkdtemp(prefix="aisubv2-ass-sidecar-"))
        self.video = self.tmpdir / "Movie (2026) - 2160p.mkv"
        self.video.write_bytes(b"video")

    def tearDown(self):
        import shutil

        shutil.rmtree(self.tmpdir, True)

    def _touch(self, name):
        path = self.tmpdir / name
        path.write_text("dummy", encoding="utf-8")
        return path

    def test_finds_only_this_videos_ass_files(self):
        chs = self._touch("Movie (2026) - 2160p.chs.ass")
        eng = self._touch("Movie (2026) - 2160p.eng.ssa")
        plain = self._touch("Movie (2026) - 2160p.ass")
        self._touch("Movie (2026) - 2160p.srt")  # 已有 SRT，不是 ASS 源
        self._touch("Other Movie.chs.ass")
        self._touch("Movie (2026) - 1080p.chs.ass")

        sidecars = find_external_ass_subtitles(str(self.video))
        pairs = [(sidecar.source, sidecar.target) for sidecar in sidecars]
        expected = [
            (
                str(chs),
                str(self.tmpdir / "Movie (2026) - 2160p.chs.srt"),
            ),
            (
                str(eng),
                str(self.tmpdir / "Movie (2026) - 2160p.eng.srt"),
            ),
            (
                str(plain),
                str(self.tmpdir / "Movie (2026) - 2160p.srt"),
            ),
        ]
        self.assertEqual(pairs, sorted(expected))
        by_name = {pathlib.Path(sidecar.source).name: sidecar for sidecar in sidecars}
        self.assertEqual(by_name["Movie (2026) - 2160p.chs.ass"].language, "chs")
        self.assertEqual(by_name["Movie (2026) - 2160p.eng.ssa"].language, "eng")
        self.assertEqual(by_name["Movie (2026) - 2160p.ass"].language, "")
        self.assertFalse(by_name["Movie (2026) - 2160p.chs.ass"].forced)

    def test_sidecar_language_and_forced_flags(self):
        self._touch("Movie (2026) - 2160p.eng.forced.ass")
        sidecars = find_external_ass_subtitles(str(self.video))
        self.assertEqual(len(sidecars), 1)
        self.assertEqual(sidecars[0].language, "eng")
        self.assertTrue(sidecars[0].forced)
        self.assertEqual(
            pathlib.Path(sidecars[0].target).name,
            "Movie (2026) - 2160p.eng.forced.srt",
        )

    def test_missing_directory_is_tolerated(self):
        self.assertEqual(find_external_ass_subtitles("/nonexistent/dir/Movie.mkv"), [])

    def test_plugin_output_marker_is_never_converted(self):
        self._touch("Movie (2026) - 2160p.zh.机翻.ass")
        self.assertEqual(find_external_ass_subtitles(str(self.video)), [])


class FindEmbeddedAssStreamsTest(unittest.TestCase):
    def _meta(self, streams):
        return {"streams": streams}

    def test_indexes_count_all_subtitle_streams(self):
        meta = self._meta(
            [
                {"codec_type": "video", "codec_name": "h264"},
                {"codec_type": "audio", "codec_name": "aac"},
                # image-based subtitle counts towards the ffmpeg subtitle index
                {"codec_type": "subtitle", "codec_name": "hdmv_pgs_subtitle", "width": 1920},
                {"codec_type": "subtitle", "codec_name": "ass", "tags": {"language": "eng"}},
                {"codec_type": "subtitle", "codec_name": "subrip", "tags": {"language": "chi"}},
                {"codec_type": "subtitle", "codec_name": "ssa", "tags": {"language": "jpn"}},
            ]
        )
        streams = find_embedded_ass_streams(meta)
        self.assertEqual([stream.index for stream in streams], [1, 3])
        self.assertEqual([stream.language for stream in streams], ["eng", "jpn"])

    def test_forced_streams_are_flagged_and_returned_last(self):
        meta = self._meta(
            [
                {
                    "codec_type": "subtitle",
                    "codec_name": "ass",
                    "disposition": {"forced": True},
                    "tags": {"language": "chi"},
                },
                {"codec_type": "subtitle", "codec_name": "ass", "tags": {"language": "eng"}},
            ]
        )
        streams = find_embedded_ass_streams(meta)
        self.assertEqual([stream.index for stream in streams], [1, 0])
        self.assertEqual([stream.language for stream in streams], ["eng", "chi"])
        self.assertEqual([stream.is_forced for stream in streams], [False, True])

    def test_default_stream_comes_first(self):
        meta = self._meta(
            [
                {"codec_type": "subtitle", "codec_name": "ass", "tags": {"language": "eng"}},
                {
                    "codec_type": "subtitle",
                    "codec_name": "ass",
                    "tags": {"language": "chi"},
                    "disposition": {"default": True},
                },
            ]
        )
        streams = find_embedded_ass_streams(meta)
        self.assertEqual([stream.language for stream in streams], ["chi", "eng"])
        self.assertEqual([stream.index for stream in streams], [1, 0])
        self.assertTrue(streams[0].is_default)

    def test_tolerates_broken_metadata(self):
        self.assertEqual(find_embedded_ass_streams(None), [])
        self.assertEqual(find_embedded_ass_streams({"streams": "nope"}), [])
        self.assertEqual(
            find_embedded_ass_streams({"streams": [None, {"codec_type": "subtitle"}]}),
            [],
        )
        self.assertIn("ass", ASS_CODECS)


if __name__ == "__main__":
    unittest.main()

"""VideoTranscoder ffprobe 解析与展示格式化测试（纯标准库）。

运行：``python3 plugins.v2/videotranscoder/tests/test_media.py``
"""

from __future__ import annotations

import pathlib
import sys
import unittest
from fractions import Fraction

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from media import (  # noqa: E402
    MediaInfo,
    bit_depth_from_pix_fmt,
    format_bitrate,
    format_duration,
    format_size,
    fps_text,
    is_bitmap_subtitle,
    is_text_subtitle,
    parse_ffprobe_json,
    probe,
)


def sample_payload() -> dict:
    return {
        "streams": [
            {
                "index": 0,
                "codec_type": "video",
                "codec_name": "hevc",
                "profile": "Main 10",
                "width": 3840,
                "height": 2160,
                "pix_fmt": "yuv420p10le",
                "avg_frame_rate": "24000/1001",
                "r_frame_rate": "24000/1001",
                "color_transfer": "smpte2084",
                "color_primaries": "bt2020",
                "color_space": "bt2020nc",
                "bit_rate": "15000000",
                "side_data_list": [
                    {"side_data_type": "Mastering display metadata"},
                    {"side_data_type": "DOVI configuration record", "dv_profile": 8},
                ],
            },
            {
                "index": 1,
                "codec_type": "audio",
                "codec_name": "dts",
                "channels": 6,
                "channel_layout": "5.1(side)",
                "bit_rate": "768000",
                "tags": {"language": "eng", "title": "DTS"},
            },
            {
                "index": 2,
                "codec_type": "audio",
                "codec_name": "aac",
                "channels": 2,
                "tags": {"language": "chi"},
            },
            {
                "index": 3,
                "codec_type": "subtitle",
                "codec_name": "subrip",
                "tags": {"language": "chi", "title": "简体"},
            },
            {
                "index": 4,
                "codec_type": "subtitle",
                "codec_name": "hdmv_pgs_subtitle",
                "tags": {"language": "eng"},
            },
            {
                "index": 5,
                "codec_type": "attachment",
                "codec_name": "ttf",
            },
        ],
        "format": {
            "format_name": "matroska,webm",
            "duration": "7200.5",
            "size": "12345678900",
            "bit_rate": "13717421",
        },
        "chapters": [{"start_time": "0.0"}, {"start_time": "60.0"}],
    }


class BitDepthTest(unittest.TestCase):
    def test_bit_depth_from_pix_fmt(self):
        self.assertEqual(bit_depth_from_pix_fmt("yuv420p"), 8)
        self.assertEqual(bit_depth_from_pix_fmt("yuv420p10le"), 10)
        self.assertEqual(bit_depth_from_pix_fmt("yuv420p12le"), 12)
        self.assertEqual(bit_depth_from_pix_fmt("p010le"), 10)
        self.assertEqual(bit_depth_from_pix_fmt("p016le"), 16)
        self.assertEqual(bit_depth_from_pix_fmt("nv12"), 8)
        self.assertEqual(bit_depth_from_pix_fmt("gbrp10le"), 10)
        self.assertEqual(bit_depth_from_pix_fmt(""), 8)

    def test_subtitle_kind(self):
        self.assertTrue(is_text_subtitle("subrip"))
        self.assertTrue(is_text_subtitle("ass"))
        self.assertTrue(is_text_subtitle("mov_text"))
        self.assertFalse(is_text_subtitle("hdmv_pgs_subtitle"))
        self.assertTrue(is_bitmap_subtitle("hdmv_pgs_subtitle"))
        self.assertTrue(is_bitmap_subtitle("dvd_subtitle"))
        self.assertFalse(is_bitmap_subtitle("subrip"))

    def test_fps_text(self):
        self.assertEqual(fps_text(Fraction(24000, 1001)), "23.976")
        self.assertEqual(fps_text(Fraction(30, 1)), "30")
        self.assertEqual(fps_text(None), "-")


class ParseFfprobeTest(unittest.TestCase):
    def test_full_sample(self):
        info = parse_ffprobe_json(sample_payload(), "/media/movie.mkv")
        self.assertIsInstance(info, MediaInfo)
        self.assertEqual(info.container, "mkv")
        self.assertEqual(info.duration, 7200.5)
        self.assertEqual(info.size, 12345678900)
        self.assertEqual(info.video.width, 3840)
        self.assertEqual(info.video.height, 2160)
        self.assertEqual(info.video.bit_depth, 10)
        self.assertEqual(info.video.fps_text, "23.976")
        self.assertTrue(info.video.hdr)
        self.assertTrue(info.video.dolby_vision)
        self.assertEqual(len(info.audio), 2)
        self.assertEqual(info.audio[0].language, "eng")
        self.assertEqual(len(info.subtitles), 2)
        self.assertTrue(info.subtitles[0].text_based)
        self.assertFalse(info.subtitles[1].text_based)
        self.assertEqual(info.attachments, 1)
        self.assertEqual(info.chapters, 2)
        self.assertTrue(any("Dolby Vision" in warning for warning in info.warnings))
        self.assertTrue(any("HDR" in warning for warning in info.warnings))

        payload = info.to_dict()
        self.assertEqual(payload["video"]["resolution"], "3840x2160")
        self.assertEqual(payload["duration_text"], "2:00:00")
        self.assertTrue(payload["hdr"])
        self.assertEqual(payload["audio"][0]["label"], "dts / 6ch / eng / DTS")

    def test_mp4_container_detection(self):
        payload = sample_payload()
        payload["format"]["format_name"] = "mov,mp4,m4a,3gp,3g2,mj2"
        info = parse_ffprobe_json(payload, "/media/movie.mp4")
        self.assertEqual(info.container, "mp4")

    def test_no_video_stream_raises(self):
        with self.assertRaises(ValueError):
            parse_ffprobe_json({"streams": [{"codec_type": "audio"}]}, "/media/a.mkv")

    def test_no_audio_warning(self):
        payload = sample_payload()
        payload["streams"] = [payload["streams"][0]]
        info = parse_ffprobe_json(payload, "/media/a.mkv")
        self.assertEqual(info.audio, [])
        self.assertTrue(any("音频流" in warning for warning in info.warnings))

    def test_probe_missing_file(self):
        info, error = probe("ffprobe", "/nonexistent/a.mkv")
        self.assertIsNone(info)
        self.assertIn("文件不存在", error)


class FormatTest(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(format_size(0), "-")
        self.assertEqual(format_size(1024), "1.0 KB")
        self.assertEqual(format_size(10 * 1024 ** 3), "10.0 GB")

    def test_format_duration(self):
        self.assertEqual(format_duration(0), "-")
        self.assertEqual(format_duration(59), "0:59")
        self.assertEqual(format_duration(3661), "1:01:01")

    def test_format_bitrate(self):
        self.assertEqual(format_bitrate(0), "-")
        self.assertEqual(format_bitrate(768000), "768 kbps")
        self.assertEqual(format_bitrate(15000000), "15.0 Mbps")


if __name__ == "__main__":
    unittest.main(verbosity=2)

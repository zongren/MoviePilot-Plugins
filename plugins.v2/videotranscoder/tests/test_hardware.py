"""VideoTranscoder 硬件能力探测测试（含假 ffmpeg 子进程）。

运行：``python3 plugins.v2/videotranscoder/tests/test_hardware.py``
"""

from __future__ import annotations

import os
import pathlib
import stat
import sys
import tempfile
import unittest
from unittest import mock

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

import hardware  # noqa: E402


FAKE_FFMPEG = """#!/usr/bin/env python3
import sys

def main():
    args = sys.argv[1:]
    if "-version" in args:
        print("ffmpeg version 9.9-fake Copyright (c) fake")
        return 0
    if "-encoders" in args:
        print("Encoders:")
        print(" V....D h264_nvenc           NVIDIA NVENC H.264 encoder (codec h264)")
        print(" V....D hevc_nvenc           NVIDIA NVENC hevc encoder (codec hevc)")
        print(" V....D av1_nvenc            NVIDIA NVENC av1 encoder (codec av1)")
        print(" V....D libx264              libx264 H.264 (codec h264)")
        print(" V....D libx265              libx265 H.265 (codec hevc)")
        print(" V....D libsvtav1            SVT-AV1 encoder (codec av1)")
        print(" V....D libvpx-vp9           libvpx VP9 (codec vp9)")
        print(" A....D aac                  AAC (Advanced Audio Coding)")
        return 0
    if "-hwaccels" in args:
        print("Hardware acceleration methods:")
        print("cuda")
        print("vaapi")
        return 0
    if "-filters" in args:
        print("Filters:")
        print(" .. scale             V->V       Scale the input video size")
        print(" .. fps               V->V       Force constant framerate")
        print(" .. zscale            V->V       Apply resizing")
        print(" .. tonemap           V->V       Conversion to/from different dynamic ranges")
        print(" .. format            V->V       Convert the input video")
        return 0
    encoder = ""
    pix_fmt = ""
    for index, item in enumerate(args):
        if item == "-c:v" and index + 1 < len(args):
            encoder = args[index + 1]
        if item == "-pix_fmt" and index + 1 < len(args):
            pix_fmt = args[index + 1]
    if encoder == "av1_nvenc":
        print("No capable devices found", file=sys.stderr)
        return 1
    if encoder == "hevc_nvenc" and pix_fmt == "p010le":
        print("10 bit encode not supported", file=sys.stderr)
        return 1
    if encoder.endswith("_nvenc"):
        return 0
    print(f"Unknown encoder {encoder}", file=sys.stderr)
    return 1

if __name__ == "__main__":
    sys.exit(main())
"""

FAKE_FFPROBE = """#!/usr/bin/env python3
import sys
if "-version" in sys.argv[1:]:
    print("ffprobe version 9.9-fake Copyright (c) fake")
    sys.exit(0)
sys.exit(1)
"""


class ParseTest(unittest.TestCase):
    def test_parse_encoders(self):
        text = (
            "Encoders:\n"
            " V....D h264_nvenc           NVIDIA NVENC H.264\n"
            " V..... libx265             libx265\n"
            " A....D aac                 AAC\n"
            "not a line\n"
        )
        self.assertEqual(hardware.parse_encoders(text), {"h264_nvenc", "libx265", "aac"})

    def test_parse_hwaccels(self):
        text = "Hardware acceleration methods:\ncuda\nvaapi\nvdpau\n"
        self.assertEqual(hardware.parse_hwaccels(text), {"cuda", "vaapi", "vdpau"})

    def test_parse_filters(self):
        text = (
            "Filters:\n"
            " .. scale             V->V       Scale\n"
            " .S zscale            V->V       zscale\n"
            " ... hwupload         V->V       upload\n"
        )
        self.assertEqual(hardware.parse_filters(text), {"scale", "zscale", "hwupload"})

    def test_versions(self):
        self.assertEqual(hardware.parse_ffmpeg_version("ffmpeg version 7.0.2-static Copyright"), "7.0.2-static")
        self.assertEqual(hardware.parse_ffprobe_version("ffprobe version 8.1.1 Copyright"), "8.1.1")
        self.assertEqual(hardware.parse_ffmpeg_version(""), "")

    def test_explain_nvenc_error(self):
        self.assertIn("AV1", hardware.explain_nvenc_error("No capable devices found", "av1_nvenc"))
        self.assertIn("10-bit", hardware.explain_nvenc_error("10 bit encode not supported", "hevc_nvenc"))
        self.assertIn("驱动库", hardware.explain_nvenc_error("Cannot load libnvidia-encode.so.1"))
        self.assertIn("驱动库", hardware.explain_nvenc_error("Cannot load libcuda.so.1"))
        self.assertIn("会话", hardware.explain_nvenc_error("OpenEncodeSessionEx failed: out of memory (10)"))

    def test_gpu_family_hints(self):
        hints = hardware.gpu_family_hints([{"name": "NVIDIA GeForce GTX 1080 Ti"}])
        self.assertTrue(any("Pascal" in hint and "10-bit" in hint for hint in hints))
        hints = hardware.gpu_family_hints([{"name": "NVIDIA GeForce RTX 4070"}])
        self.assertTrue(any("Ada" in hint for hint in hints))
        self.assertEqual(hardware.gpu_family_hints([]), [])


class DetectTest(unittest.TestCase):
    def setUp(self):
        hardware.clear_cache()
        self.temp = tempfile.TemporaryDirectory(prefix="videotranscoder-hardware-")
        root = pathlib.Path(self.temp.name)
        self.ffmpeg = root / "ffmpeg"
        self.ffprobe = root / "ffprobe"
        self.ffmpeg.write_text(FAKE_FFMPEG)
        self.ffprobe.write_text(FAKE_FFPROBE)
        self.ffmpeg.chmod(self.ffmpeg.stat().st_mode | stat.S_IXUSR)
        self.ffprobe.chmod(self.ffprobe.stat().st_mode | stat.S_IXUSR)

    def tearDown(self):
        hardware.clear_cache()
        self.temp.cleanup()

    @mock.patch("hardware._probe_nvidia_smi")
    def test_detect_nvenc_and_cpu(self, nvidia_smi):
        nvidia_smi.return_value = (
            True,
            [{"index": "0", "name": "NVIDIA GeForce GTX 1080 Ti", "memory": "11264 MB", "driver": "550.163.01"}],
            "",
        )
        caps = hardware.detect(str(self.ffmpeg), str(self.ffprobe), force=True)
        self.assertTrue(caps.ffmpeg_available)
        self.assertEqual(caps.ffmpeg_version, "9.9-fake")
        self.assertTrue(caps.ffprobe_available)
        self.assertEqual(caps.ffprobe_version, "9.9-fake")
        self.assertIn("cuda", caps.hwaccels)
        self.assertTrue(caps.nvenc_available("h264"))
        self.assertFalse(caps.nvenc["h264"].ten_bit)
        self.assertTrue(caps.nvenc_available("hevc"))
        self.assertFalse(caps.nvenc_available("hevc", need_10bit=True))
        self.assertIn("10-bit", caps.nvenc["hevc"].ten_bit_reason)
        self.assertFalse(caps.nvenc_available("av1"))
        self.assertIn("AV1", caps.nvenc["av1"].reason)
        self.assertEqual(caps.cpu_encoder("h264"), "libx264")
        self.assertEqual(caps.cpu_encoder("hevc"), "libx265")
        self.assertEqual(caps.cpu_encoder("av1"), "libsvtav1")
        self.assertEqual(caps.cpu_encoder("vp9"), "libvpx-vp9")
        payload = caps.to_dict()
        self.assertEqual(payload["available_nvenc_codecs"], ["h264", "hevc"])
        self.assertTrue(payload["gpu"]["visible"])
        self.assertTrue(any("Pascal" in note for note in payload["notes"]))
        self.assertFalse(any("未检测到" in warning for warning in payload["warnings"]))

    @mock.patch("hardware._probe_nvidia_smi")
    def test_detect_caches(self, nvidia_smi):
        nvidia_smi.return_value = (True, [], "")
        first = hardware.detect(str(self.ffmpeg), str(self.ffprobe), force=True)
        second = hardware.detect(str(self.ffmpeg), str(self.ffprobe), force=False)
        self.assertIs(first, second)

    @mock.patch("hardware._probe_nvidia_smi")
    def test_detect_missing_ffmpeg(self, nvidia_smi):
        nvidia_smi.return_value = (False, [], "容器内没有 nvidia-smi")
        caps = hardware.detect("/nonexistent/ffmpeg", "/nonexistent/ffprobe", force=True)
        self.assertFalse(caps.ffmpeg_available)
        self.assertFalse(caps.ffprobe_available)
        self.assertTrue(any("未找到可用的 ffmpeg" in warning for warning in caps.warnings))
        self.assertFalse(caps.nvenc_available("h264"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

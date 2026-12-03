"""VideoTranscoder 编码方案与 ffmpeg 命令测试（不需要 GPU）。

运行：``python3 plugins.v2/videotranscoder/tests/test_plan.py``
"""

from __future__ import annotations

import pathlib
import sys
import unittest

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from config import JobOptions, PluginConfig  # noqa: E402
from hardware import Capabilities, EncoderSupport  # noqa: E402
from media import AudioStream, MediaInfo, SubtitleStream, VideoStream  # noqa: E402
from plan import (  # noqa: E402
    PlanError,
    build_attempts,
    build_command,
    build_plan,
    build_plan_preview,
)


def fake_caps(
    *,
    nvenc_h264: bool = True,
    nvenc_hevc: bool = True,
    hevc_10bit: bool = True,
    nvenc_av1: bool = False,
    av1_10bit: bool = False,
    cuda: bool = True,
    filters: set | None = None,
) -> Capabilities:
    filters = filters if filters is not None else {"scale", "fps", "zscale", "tonemap", "format"}
    return Capabilities(
        ffmpeg_available=True,
        ffprobe_available=True,
        ffmpeg_version="8.1.3-fake",
        hwaccels={"cuda"} if cuda else set(),
        filters=filters,
        nvenc={
            "h264": EncoderSupport("h264_nvenc", nvenc_h264, "" if nvenc_h264 else "不可用", False),
            "hevc": EncoderSupport(
                "hevc_nvenc", nvenc_hevc, "" if nvenc_hevc else "不可用", hevc_10bit,
                "" if hevc_10bit else "显卡不支持 10-bit",
            ),
            "av1": EncoderSupport(
                "av1_nvenc", nvenc_av1, "" if nvenc_av1 else "当前 ffmpeg 构建未包含 av1_nvenc", av1_10bit
            ),
        },
        cpu={
            "h264": {"encoder": "libx264", "available": True},
            "hevc": {"encoder": "libx265", "available": True},
            "av1": {"encoder": "libsvtav1", "available": True},
            "vp9": {"encoder": "libvpx-vp9", "available": True},
        },
    )


def fake_media(
    *,
    bit_depth: int = 8,
    hdr: bool = False,
    audio_codecs: list | None = None,
    subtitles: list | None = None,
    attachments: int = 0,
    codec: str = "h264",
) -> MediaInfo:
    return MediaInfo(
        path="/medias/Movies/movie (2024).mkv",
        container="mkv",
        duration=7200,
        size=10 * 1024 ** 3,
        video=VideoStream(
            index=0,
            codec=codec,
            width=3840,
            height=2160,
            pix_fmt="yuv420p10le" if bit_depth >= 10 else "yuv420p",
            bit_depth=bit_depth,
            fps=23.976,
            fps_text="23.976",
            hdr=hdr,
            color_transfer="smpte2084" if hdr else "",
            color_primaries="bt2020" if hdr else "",
            color_space="bt2020nc" if hdr else "",
        ),
        audio=[
            AudioStream(index=index + 1, codec=codec_name, channels=6)
            for index, codec_name in enumerate(audio_codecs or ["ac3"])
        ],
        subtitles=subtitles or [],
        attachments=attachments,
    )


def base_options(**overrides):
    data = {
        "container": "mkv",
        "codec": "hevc",
        "quality_mode": "crf",
        "quality": 23,
        "preset": "medium",
        "resolution": "keep",
        "fps": "keep",
        "audio_codec": "copy",
        "audio_bitrate": 192,
        "audio_streams": "all",
        "subtitle_mode": "copy",
        "pixel_format": "auto",
        "hdr": "keep",
        "acceleration": "auto",
        "hw_decode": "auto",
        "output_mode": "sibling",
        "filename_suffix": ".transcoded",
    }
    data.update(overrides)
    return JobOptions.from_dict(data)


class EncoderSelectionTest(unittest.TestCase):
    def setUp(self):
        self.config = PluginConfig()

    def test_auto_uses_nvenc_for_h264_and_hevc(self):
        caps = fake_caps()
        plan = build_plan(fake_media(), base_options(codec="h264"), self.config, caps)
        self.assertEqual(plan.encoder, "h264_nvenc")
        self.assertEqual(plan.encoder_kind, "nvenc")
        self.assertTrue(plan.hw_decode)
        plan = build_plan(fake_media(), base_options(codec="hevc"), self.config, caps)
        self.assertEqual(plan.encoder, "hevc_nvenc")
        self.assertEqual(plan.bit_depth, 8)

    def test_auto_uses_nvenc_10bit_for_10bit_source(self):
        caps = fake_caps(hevc_10bit=True)
        plan = build_plan(fake_media(bit_depth=10, hdr=True), base_options(codec="hevc"), self.config, caps)
        self.assertEqual(plan.encoder, "hevc_nvenc")
        self.assertEqual(plan.bit_depth, 10)
        self.assertEqual(plan.pix_fmt, "p010le")
        self.assertIn("-profile:v", plan.preset_args)
        self.assertIn("main10", plan.preset_args)

    def test_auto_falls_back_cpu_when_10bit_nvenc_unsupported(self):
        caps = fake_caps(hevc_10bit=False)
        plan = build_plan(fake_media(bit_depth=10, hdr=True), base_options(codec="hevc"), self.config, caps)
        self.assertEqual(plan.encoder, "libx265")
        self.assertEqual(plan.encoder_kind, "cpu")
        self.assertEqual(plan.bit_depth, 10)
        self.assertEqual(plan.pix_fmt, "yuv420p10le")
        self.assertTrue(plan.fallback_reason)
        self.assertTrue(any("10-bit" in warning for warning in plan.warnings))

    def test_force_nvenc_errors_when_unsupported(self):
        caps = fake_caps(hevc_10bit=False)
        with self.assertRaises(PlanError):
            build_plan(
                fake_media(bit_depth=10, hdr=True),
                base_options(codec="hevc", acceleration="nvenc"),
                self.config,
                caps,
            )
        caps = fake_caps(nvenc_av1=False)
        with self.assertRaises(PlanError):
            build_plan(
                fake_media(),
                base_options(codec="av1", acceleration="nvenc"),
                self.config,
                caps,
            )

    def test_av1_falls_back_cpu_and_vp9_always_cpu(self):
        caps = fake_caps()
        plan = build_plan(fake_media(), base_options(codec="av1"), self.config, caps)
        self.assertEqual(plan.encoder, "libsvtav1")
        self.assertEqual(plan.encoder_kind, "cpu")
        self.assertIn("AV1", plan.fallback_reason)
        plan = build_plan(fake_media(), base_options(codec="vp9"), self.config, caps)
        self.assertEqual(plan.encoder, "libvpx-vp9")
        self.assertIn("VP9", plan.fallback_reason)
        with self.assertRaises(PlanError):
            build_plan(fake_media(), base_options(codec="vp9", acceleration="nvenc"), self.config, caps)

    def test_cpu_acceleration(self):
        caps = fake_caps()
        plan = build_plan(
            fake_media(bit_depth=10),
            base_options(codec="hevc", acceleration="cpu", pixel_format="10bit"),
            self.config,
            caps,
        )
        self.assertEqual(plan.encoder, "libx265")
        # acceleration=cpu 只限制编码；hw_decode 默认 auto 时仍可尝试 NVDEC
        self.assertTrue(plan.hw_decode)
        plan = build_plan(
            fake_media(bit_depth=10),
            base_options(codec="hevc", acceleration="cpu", hw_decode="cpu"),
            self.config,
            caps,
        )
        self.assertFalse(plan.hw_decode)

    def test_h264_10bit_forced_to_8bit(self):
        caps = fake_caps()
        plan = build_plan(fake_media(bit_depth=10), base_options(codec="h264", pixel_format="10bit"), self.config, caps)
        self.assertEqual(plan.bit_depth, 8)
        self.assertTrue(any("10-bit" in warning for warning in plan.warnings))

    def test_no_cpu_encoder_fallback_error(self):
        caps = fake_caps(nvenc_hevc=False)
        caps.cpu["hevc"] = {"encoder": "", "available": False}
        with self.assertRaises(PlanError):
            build_plan(fake_media(), base_options(codec="hevc"), self.config, caps)


class AudioSubtitleTest(unittest.TestCase):
    def setUp(self):
        self.config = PluginConfig()
        self.caps = fake_caps()

    def test_mp4_unsafe_audio_is_transcoded(self):
        media = fake_media(audio_codecs=["dts", "truehd"])
        plan = build_plan(media, base_options(container="mp4"), self.config, self.caps)
        self.assertEqual(plan.audio_codec, "aac")
        self.assertIn("-c:a", plan.audio_args)
        self.assertIn("aac", plan.audio_args)
        self.assertTrue(any("MP4" in warning for warning in plan.warnings))

    def test_mp4_copy_safe_audio(self):
        media = fake_media(audio_codecs=["aac", "ac3"])
        plan = build_plan(media, base_options(container="mp4"), self.config, self.caps)
        self.assertEqual(plan.audio_codec, "copy")
        self.assertEqual(plan.audio_args, ["-c:a", "copy"])

    def test_mp4_subtitles_only_text(self):
        media = fake_media(
            subtitles=[
                SubtitleStream(index=2, codec="subrip", text_based=True),
                SubtitleStream(index=3, codec="hdmv_pgs_subtitle", text_based=False),
            ]
        )
        plan = build_plan(media, base_options(container="mp4"), self.config, self.caps)
        self.assertEqual(plan.subtitle_mode, "copy")
        self.assertEqual(plan.subtitle_codec, "mov_text")
        self.assertEqual(plan.subtitle_indices, [2])
        self.assertTrue(any("位图字幕" in warning for warning in plan.warnings))

    def test_mkv_subtitles_and_attachments(self):
        media = fake_media(
            subtitles=[SubtitleStream(index=2, codec="ass", text_based=True)],
            attachments=2,
        )
        plan = build_plan(media, base_options(container="mkv"), self.config, self.caps)
        self.assertEqual(plan.subtitle_mode, "copy")
        self.assertEqual(plan.subtitle_indices, [])
        self.assertTrue(plan.map_attachments)
        command = build_command(plan, media, base_options(container="mkv"), self.config, "/tmp/out.mkv")
        self.assertIn("0:s?", command)
        self.assertIn("0:t?", command)
        self.assertIn("copy", command)

    def test_drop_subtitles(self):
        media = fake_media(subtitles=[SubtitleStream(index=2, codec="subrip", text_based=True)])
        options = base_options(subtitle_mode="drop")
        plan = build_plan(media, options, self.config, self.caps)
        self.assertEqual(plan.subtitle_mode, "drop")
        command = build_command(plan, media, options, self.config, "/tmp/out.mkv")
        self.assertIn("-sn", command)

    def test_no_audio(self):
        media = fake_media()
        media.audio = []
        plan = build_plan(media, base_options(), self.config, self.caps)
        self.assertEqual(plan.audio_mode, "none")
        self.assertEqual(plan.audio_args, ["-an"])
        command = build_command(plan, media, base_options(), self.config, "/tmp/out.mkv")
        self.assertIn("-an", command)


class FilterCommandTest(unittest.TestCase):
    def setUp(self):
        self.config = PluginConfig()
        self.caps = fake_caps()

    def test_scale_and_fps_filters(self):
        options = base_options(codec="h264", resolution="1080p", fps="30")
        plan = build_plan(fake_media(), options, self.config, self.caps)
        self.assertEqual(plan.video_filters[0], (
            "scale=w=min(1920\\,iw):h=min(1080\\,ih):"
            "force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos"
        ))
        self.assertEqual(plan.video_filters[1], "fps=30")
        command = build_command(plan, fake_media(), options, self.config, "/tmp/out.mkv")
        self.assertIn("-vf", command)
        self.assertIn("fps=30", command[command.index("-vf") + 1])

    def test_custom_width_filter(self):
        options = base_options(codec="h264", resolution="custom", custom_width=1280)
        plan = build_plan(fake_media(), options, self.config, self.caps)
        self.assertIn("min(1280\\,iw)", plan.video_filters[0])

    def test_tonemap_chain(self):
        options = base_options(codec="hevc", hdr="tonemap")
        media = fake_media(bit_depth=10, hdr=True)
        plan = build_plan(media, options, self.config, self.caps)
        self.assertEqual(plan.bit_depth, 8)
        self.assertIn("tonemap=tonemap=hable:desat=0", plan.video_filters)
        self.assertIn("-color_primaries", plan.color_args)
        self.assertIn("bt709", plan.color_args)
        self.assertTrue(any("CPU" in warning for warning in plan.warnings))

    def test_tonemap_requires_filters(self):
        caps = fake_caps(filters={"scale", "fps"})
        with self.assertRaises(PlanError):
            build_plan(fake_media(bit_depth=10, hdr=True), base_options(hdr="tonemap"), self.config, caps)

    def test_hdr_color_args_preserved(self):
        media = fake_media(bit_depth=10, hdr=True)
        options = base_options(codec="hevc", pixel_format="10bit")
        plan = build_plan(media, options, self.config, self.caps)
        self.assertIn("bt2020", plan.color_args)
        self.assertIn("smpte2084", plan.color_args)
        self.assertIn("bt2020nc", plan.color_args)

    def test_nvenc_command(self):
        media = fake_media(bit_depth=10)
        options = base_options(codec="hevc", pixel_format="10bit", resolution="1080p", fps="30")
        plan = build_plan(media, options, self.config, self.caps)
        command = build_command(plan, media, options, self.config, "/tmp/out.mkv")
        self.assertIn("-hwaccel", command)
        self.assertIn("cuda", command)
        self.assertIn("hevc_nvenc", command)
        self.assertIn("p010le", command)
        self.assertIn("-rc", command)
        self.assertIn("vbr", command)
        self.assertIn("-cq", command)
        self.assertIn("p5", command)
        self.assertIn("main10", command)
        self.assertIn("-map", command)
        self.assertIn("0:v:0", command)
        self.assertIn("0:a?", command)
        self.assertEqual(command[-1], "/tmp/out.mkv")
        self.assertEqual(command[-3:-1], ["-f", "matroska"])

    def test_mp4_command_faststart(self):
        media = fake_media(subtitles=[SubtitleStream(index=2, codec="subrip", text_based=True)])
        options = base_options(container="mp4", codec="h264")
        plan = build_plan(media, options, self.config, self.caps)
        command = build_command(plan, media, options, self.config, "/tmp/out.mp4")
        self.assertIn("-movflags", command)
        self.assertIn("+faststart", command)
        self.assertIn("mov_text", command)
        self.assertEqual(command[-3:-1], ["-f", "mp4"])
        self.assertEqual(command[-1], "/tmp/out.mp4")

    def test_bitrate_quality(self):
        options = base_options(codec="h264", quality_mode="bitrate", quality=4000)
        plan = build_plan(fake_media(), options, self.config, self.caps)
        self.assertIn("-b:v", plan.quality_args)
        self.assertIn("4000k", plan.quality_args)

    def test_cpu_preset_and_quality(self):
        options = base_options(codec="hevc", acceleration="cpu", quality_mode="crf", quality=20, preset="slow")
        plan = build_plan(fake_media(), options, self.config, self.caps)
        self.assertEqual(plan.encoder, "libx265")
        self.assertIn("-preset", plan.preset_args)
        self.assertIn("slow", plan.preset_args)
        self.assertIn("-x265-params", plan.preset_args)
        self.assertIn("-crf", plan.quality_args)
        self.assertIn("20", plan.quality_args)

    def test_svt_av1_preset(self):
        options = base_options(codec="av1", preset="veryfast")
        plan = build_plan(fake_media(), options, self.config, self.caps)
        self.assertEqual(plan.encoder, "libsvtav1")
        self.assertIn("10", plan.preset_args)


class AttemptsTest(unittest.TestCase):
    def setUp(self):
        self.config = PluginConfig()
        self.caps = fake_caps()

    def test_attempt_order(self):
        media = fake_media(bit_depth=8)
        options = base_options(codec="hevc", acceleration="auto")
        attempts = build_attempts(media, options, self.config, self.caps)
        self.assertGreaterEqual(len(attempts), 2)
        self.assertEqual(attempts[0].encoder, "hevc_nvenc")
        self.assertTrue(attempts[0].hw_decode)
        self.assertEqual(attempts[1].encoder, "hevc_nvenc")
        self.assertFalse(attempts[1].hw_decode)
        self.assertEqual(attempts[-1].encoder, "libx265")
        self.assertFalse(attempts[-1].hw_decode)

    def test_cpu_attempts_do_not_duplicate(self):
        options = base_options(codec="av1", acceleration="auto")
        attempts = build_attempts(fake_media(), options, self.config, self.caps)
        self.assertEqual(len(attempts), 2)  # NVDEC 与 CPU 解码
        self.assertTrue(all(plan.encoder == "libsvtav1" for plan in attempts))

    def test_strict_nvenc_attempts_exclude_cpu(self):
        options = base_options(codec="hevc", acceleration="nvenc")
        attempts = build_attempts(fake_media(), options, self.config, self.caps)
        self.assertTrue(all(plan.encoder == "hevc_nvenc" for plan in attempts))

    def test_preview(self):
        preview = build_plan_preview(fake_media(), base_options(), self.config, self.caps)
        self.assertTrue(preview["success"])
        self.assertEqual(preview["plan"]["encoder"], "hevc_nvenc")
        self.assertIn("attempts", preview)


class CopyVideoTest(unittest.TestCase):
    def setUp(self):
        self.config = PluginConfig()
        self.caps = fake_caps()

    def test_copy_video_does_not_need_encoder(self):
        caps = fake_caps(nvenc_h264=False, nvenc_hevc=False)
        caps.cpu = {}
        media = fake_media(codec="hevc", bit_depth=10)
        options = base_options(video_mode="copy")
        plan = build_plan(media, options, self.config, caps)
        self.assertTrue(plan.copy_video)
        self.assertEqual(plan.video_mode, "copy")
        self.assertEqual(plan.encoder, "copy")
        self.assertEqual(plan.encoder_kind, "copy")
        self.assertFalse(plan.hw_decode)
        self.assertEqual(plan.bit_depth, 10)
        self.assertEqual(plan.quality_args, [])
        self.assertEqual(plan.preset_args, [])
        self.assertIsNone(plan.pix_fmt)
        self.assertIn("复制原视频流", plan.summary())
        self.assertIn("复制原视频流", plan.encoder_label)
        command = build_command(plan, media, options, self.config, "/tmp/out.mkv")
        self.assertIn("-c:v", command)
        self.assertEqual(command[command.index("-c:v") + 1], "copy")
        self.assertNotIn("-vf", command)
        self.assertNotIn("-crf", command)
        self.assertNotIn("-preset", command)
        self.assertNotIn("hevc_nvenc", command)
        self.assertNotIn("-pix_fmt", command)

    def test_copy_video_attempts_are_single(self):
        attempts = build_attempts(
            fake_media(), base_options(video_mode="copy"), self.config, self.caps
        )
        self.assertEqual(len(attempts), 1)
        self.assertTrue(attempts[0].copy_video)

    def test_copy_video_transcodes_audio_only(self):
        media = fake_media(audio_codecs=["dts", "truehd"])
        options = base_options(
            video_mode="copy", audio_codec="aac", audio_bitrate=256, container="mp4"
        )
        plan = build_plan(media, options, self.config, self.caps)
        self.assertEqual(plan.audio_mode, "encode")
        self.assertEqual(plan.audio_codec, "aac")
        self.assertIn("aac", plan.audio_args)
        self.assertIn("256k", plan.audio_args)
        command = build_command(plan, media, options, self.config, "/tmp/out.mp4")
        self.assertEqual(command[command.index("-c:v") + 1], "copy")
        self.assertIn("-c:a", command)
        self.assertIn("aac", command)
        self.assertIn("+faststart", command)

    def test_copy_video_warns_about_ignored_encode_options(self):
        caps = fake_caps(filters=set())
        media = fake_media(bit_depth=10, hdr=True)
        options = base_options(
            video_mode="copy",
            resolution="1080p",
            fps="30",
            pixel_format="8bit",
            hdr="tonemap",
            preset="slow",
        )
        plan = build_plan(media, options, self.config, caps)
        self.assertTrue(any("不会生效" in warning for warning in plan.warnings))
        self.assertEqual(plan.video_filters, [])
        command = build_command(plan, media, options, self.config, "/tmp/out.mkv")
        self.assertNotIn("-vf", command)

    def test_copy_video_mp4_compatibility_warning(self):
        media = fake_media(codec="vp9")
        options = base_options(video_mode="copy", container="mp4")
        plan = build_plan(media, options, self.config, self.caps)
        self.assertTrue(any("MP4" in warning for warning in plan.warnings))

        media = fake_media(codec="h264")
        plan = build_plan(media, options, self.config, self.caps)
        self.assertFalse(any("兼容性较差" in warning for warning in plan.warnings))

    def test_copy_video_keeps_rotation_metadata(self):
        media = fake_media()
        media.video.rotation = 90
        options = base_options(video_mode="copy")
        plan = build_plan(media, options, self.config, self.caps)
        command = build_command(plan, media, options, self.config, "/tmp/out.mkv")
        self.assertNotIn("rotate=0", command)

    def test_copy_video_remux_without_audio_transcode(self):
        media = fake_media(audio_codecs=["eac3"])
        options = base_options(video_mode="copy", audio_codec="copy")
        plan = build_plan(media, options, self.config, self.caps)
        self.assertEqual(plan.audio_mode, "copy")
        command = build_command(plan, media, options, self.config, "/tmp/out.mkv")
        self.assertIn("-c:a", command)
        self.assertEqual(command[command.index("-c:a") + 1], "copy")

    def test_copy_video_preview(self):
        media = fake_media(codec="hevc", bit_depth=10)
        preview = build_plan_preview(media, base_options(video_mode="copy"), self.config, self.caps)
        self.assertTrue(preview["success"])
        self.assertTrue(preview["plan"]["copy_video"])
        self.assertEqual(preview["plan"]["encoder"], "copy")
        self.assertEqual(len(preview["attempts"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

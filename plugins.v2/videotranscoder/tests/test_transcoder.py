"""VideoTranscoder 队列状态机、进度解析与回退流程测试。

假 ffmpeg 脚本会输出真实格式的 ``-progress`` 行并写入输出文件，因此不需要 GPU，
也不依赖真实编码器。

运行：``python3 plugins.v2/videotranscoder/tests/test_transcoder.py``
"""

from __future__ import annotations

import os
import pathlib
import stat
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

from config import JobOptions, PluginConfig  # noqa: E402
from hardware import Capabilities, EncoderSupport  # noqa: E402
from media import AudioStream, MediaInfo, VideoStream  # noqa: E402
from transcoder import (  # noqa: E402
    TranscodeManager,
    expected_frame_count,
    format_ffmpeg_error,
    normalize_job_ids,
    parse_number,
    parse_out_time,
    parse_speed,
)


FAKE_FFMPEG = """#!/usr/bin/env python3
import os
import sys
import time

def main():
    args = sys.argv[1:]
    output = args[-1] if args else ""
    state = os.environ.get("FAKE_FFMPEG_STATE", "")
    fails = int(os.environ.get("FAKE_FFMPEG_FAILS", "0") or 0)
    sleep_seconds = float(os.environ.get("FAKE_FFMPEG_SLEEP", "0") or 0)
    stderr_payload = os.environ.get("FAKE_FFMPEG_STDERR", "")
    if stderr_payload:
        sys.stderr.write(stderr_payload)
        sys.stderr.flush()
        return 1
    count = 0
    if state:
        try:
            count = int(open(state).read().strip() or "0")
        except Exception:
            count = 0
        count += 1
        open(state, "w").write(str(count))
    if count and count <= fails:
        print("NVENC failed: provided device cannot encode (fake)", file=sys.stderr)
        return 1
    if sleep_seconds > 0:
        deadline = time.time() + sleep_seconds
        while time.time() < deadline:
            print("out_time=00:00:00.500000")
            print("speed=1.0x")
            print("fps=30.0")
            print("bitrate=1000.0kbits/s")
            print("progress=continue")
            sys.stdout.flush()
            time.sleep(0.1)
    else:
        print("out_time=00:00:01.000000")
        print("speed=2.0x")
        print("fps=30.0")
        print("bitrate=1234.5kbits/s")
        print("progress=continue")
        print("out_time=00:00:02.000000")
        print("speed=2.0x")
        print("progress=continue")
        print("out_time=00:00:02.000000")
        print("progress=end")
    sys.stdout.flush()
    with open(output, "wb") as handle:
        handle.write(b"fake-encoded-output")
    return 0

if __name__ == "__main__":
    sys.exit(main())
"""


def fake_caps(nvenc: bool = True) -> Capabilities:
    return Capabilities(
        ffmpeg_available=True,
        ffprobe_available=True,
        ffmpeg_version="fake",
        hwaccels={"cuda"} if nvenc else set(),
        filters={"scale", "fps", "format"},
        nvenc={
            "h264": EncoderSupport("h264_nvenc", nvenc, "" if nvenc else "不可用", False),
            "hevc": EncoderSupport("hevc_nvenc", nvenc, "" if nvenc else "不可用", False),
            "av1": EncoderSupport("av1_nvenc", False, "不可用", False),
        },
        cpu={
            "h264": {"encoder": "libx264", "available": True},
            "hevc": {"encoder": "libx265", "available": True},
            "av1": {"encoder": "libsvtav1", "available": True},
            "vp9": {"encoder": "libvpx-vp9", "available": True},
        },
    )


def fake_media(path: str) -> MediaInfo:
    return MediaInfo(
        path=path,
        container="mkv",
        duration=2.0,
        size=1024,
        video=VideoStream(index=0, codec="h264", width=640, height=360, pix_fmt="yuv420p", bit_depth=8, fps=30, fps_text="30"),
        audio=[AudioStream(index=1, codec="aac", channels=2)],
    )


class ProgressParsingTest(unittest.TestCase):
    def test_parse_out_time(self):
        self.assertEqual(parse_out_time("00:00:10.500000"), 10.5)
        self.assertEqual(parse_out_time("01:02:03.250000"), 3723.25)
        self.assertEqual(parse_out_time("1000000"), 1.0)
        self.assertIsNone(parse_out_time("N/A"))
        self.assertIsNone(parse_out_time(""))

    def test_parse_speed_and_number(self):
        self.assertEqual(parse_speed("2.35x"), 2.35)
        self.assertIsNone(parse_speed("N/A"))
        self.assertEqual(parse_number("30.00"), 30.0)
        self.assertEqual(parse_number("1234.5kbits/s"), 1234.5)
        self.assertIsNone(parse_number("N/A"))

    def test_handle_progress_line(self):
        manager = TranscodeManager(
            config_getter=PluginConfig,
            load_jobs=lambda: [],
            save_jobs=lambda jobs: None,
        )
        job = {"id": "test", "progress": 0}
        state = {}
        manager._handle_progress_line(job, "out_time=00:00:10.000000\n", 100, state)
        manager._handle_progress_line(job, "speed=2.0x\n", 100, state)
        manager._handle_progress_line(job, "fps=30.0\n", 100, state)
        manager._handle_progress_line(job, "progress=continue\n", 100, state)
        self.assertEqual(job["progress"], 10.0)
        self.assertEqual(job["speed"], 2.0)
        self.assertEqual(job["fps"], 30.0)
        self.assertEqual(job["eta_seconds"], 45)
        self.assertEqual(state["progress"], "continue")
        manager.stop()


class FfmpegErrorSummaryTest(unittest.TestCase):
    """失败日志需要保留根因行，而不是只取最后几行连锁报错。"""

    # 来自真实失败任务的报错链：根因在最前面，后面是 vf 线程连锁报错
    ROOT_CAUSE = "[matroska @ 0x55b0] Subtitle codec 94213 is not supported."
    CHAIN = [
        "[out#0/matroska @ 0x55b0] Could not write header (incorrect codec parameters ?): Function not implemented",
        "[vf#0:0 @ 0x55b0] Error sending frames to consumers: Function not implemented",
        "[vf#0:0 @ 0x55b0] Task finished with error code: -38 (Function not implemented)",
        "[vf#0:0 @ 0x55b0] Terminating thread with return code -38 (Function not implemented)",
        "Nothing was written into output file, because at least one of its streams received no packets.",
    ]

    def test_root_cause_kept_when_cascading_errors_follow(self):
        stderr = [self.ROOT_CAUSE] + self.CHAIN + ["Conversion failed!"]
        # 旧实现只保留最后 4 行，根因行会被挤掉
        self.assertNotIn(self.ROOT_CAUSE, " | ".join(stderr[-4:]))
        text = format_ffmpeg_error(stderr, 1)
        self.assertIn("Subtitle codec 94213 is not supported", text)
        self.assertIn("可能是字幕编码与目标容器不兼容", text)
        self.assertIn("mov_text", text)
        # 同时保留最终失败点作为上下文
        self.assertIn("Conversion failed!", text)

    def test_fallback_to_last_lines_without_error_keywords(self):
        lines = ["frame=1", "frame=2", "frame=3", "frame=4", "frame=5"]
        text = format_ffmpeg_error(lines, 3)
        self.assertEqual(text, " | ".join(lines[-4:]))

    def test_duplicate_lines_are_deduped(self):
        lines = ["Error: same failure"] * 8 + ["frame=1"]
        text = format_ffmpeg_error(lines, 1)
        self.assertEqual(text.count("Error: same failure"), 1)

    def test_no_space_hint(self):
        text = format_ffmpeg_error(
            ["[out#0/matroska @ 0x1] Error writing trailer: No space left on device"], 1
        )
        self.assertIn("No space left", text)
        self.assertIn("目标磁盘空间不足", text)

    def test_nvenc_error_keeps_original_text(self):
        text = format_ffmpeg_error(
            ["[h264_nvenc @ 0x1] Cannot load libnvidia-encode.so.1"], 1
        )
        self.assertIn("Cannot load libnvidia-encode.so.1", text)
        self.assertNotIn("字幕编码与目标容器不兼容", text)

    def test_empty_stderr_keeps_exit_code(self):
        self.assertEqual(format_ffmpeg_error([], 7), "ffmpeg 退出码 7")
        self.assertEqual(format_ffmpeg_error(["", "  "], 9), "ffmpeg 退出码 9")


class ManagerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="videotranscoder-manager-")
        self.root = pathlib.Path(self.temp.name)
        self.source = self.root / "source.mkv"
        self.source.write_bytes(b"source-data")
        self.output = self.root / "out"
        self.fake_ffmpeg = self.root / "ffmpeg"
        self.fake_ffmpeg.write_text(FAKE_FFMPEG)
        self.fake_ffmpeg.chmod(self.fake_ffmpeg.stat().st_mode | stat.S_IXUSR)
        self.state_file = self.root / "state.txt"
        self.jobs = []
        self.messages = []
        self.manager = None

    def tearDown(self):
        if self.manager:
            self.manager.stop()
        self.temp.cleanup()

    def make_config(self, **overrides) -> PluginConfig:
        data = {
            "enabled": True,
            "notify": True,
            "allowed_roots": [str(self.root)],
            "ffmpeg_path": str(self.fake_ffmpeg),
            "ffprobe_path": "ffprobe",
            "output_mode": "directory",
            "output_dir": str(self.output),
            # 输出到独立目录并保留 .transcoded 后缀，便于断言输出文件与源文件
            "filename_suffix": ".transcoded",
            "acceleration": "auto",
            "notify": True,
        }
        data.update(overrides)
        return PluginConfig.from_dict(data)

    def make_manager(self, config: PluginConfig, caps: Capabilities | None = None) -> TranscodeManager:
        def load():
            return self.jobs

        def save(items):
            self.jobs[:] = items

        self.manager = TranscodeManager(
            config_getter=lambda: config,
            load_jobs=load,
            save_jobs=save,
            notify=lambda title, text: self.messages.append((title, text)),
            probe_func=lambda ffprobe, path: (fake_media(path), ""),
            caps_func=lambda ffmpeg, ffprobe, force=False, log=None: caps or fake_caps(),
            verify_func=lambda path: (os.path.isfile(path) and os.path.getsize(path) > 1, "空输出"),
        )
        return self.manager

    def wait_status(self, statuses, timeout: float = 15.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            snapshot = self.manager.snapshot()
            if snapshot["jobs"] and snapshot["jobs"][0]["status"] in statuses:
                return snapshot["jobs"][0]
            time.sleep(0.05)
        self.fail(f"等待状态 {statuses} 超时：{self.manager.snapshot()}")

    def test_cpu_job_completes(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        result = manager.add_jobs(
            [str(self.source)],
            {"container": "mkv", "codec": "h264", "preset": "veryfast", "audio_codec": "copy"},
        )
        self.assertTrue(result["success"], result)
        self.assertEqual(len(result["created"]), 1)
        job = self.wait_status({"completed", "failed", "cancelled"})
        self.assertEqual(job["status"], "completed")
        self.assertEqual(job["progress"], 100.0)
        self.assertEqual(job["encoder"], "libx264")
        self.assertTrue((self.output / "source.transcoded.mkv").is_file())
        self.assertTrue(any("完成" in title for title, _ in self.messages))

    def test_fallback_to_cpu_after_nvenc_failures(self):
        config = self.make_config(acceleration="auto")
        manager = self.make_manager(config, fake_caps(nvenc=True))
        with mock.patch.dict(
            os.environ,
            {
                "FAKE_FFMPEG_STATE": str(self.state_file),
                "FAKE_FFMPEG_FAILS": "2",
            },
        ):
            result = manager.add_jobs([str(self.source)], {"container": "mkv", "codec": "hevc"})
            self.assertTrue(result["success"], result)
            job = self.wait_status({"completed", "failed", "cancelled"}, timeout=20)
        self.assertEqual(job["status"], "completed", job)
        self.assertEqual(job["attempt"], 3)
        self.assertTrue(job["fallback_used"])
        self.assertEqual(job["encoder"], "libx265")
        self.assertEqual(len(job["attempt_history"]), 2)
        self.assertTrue(any("自动重试" in warning for warning in job["warnings"]))
        self.assertTrue(any("完成" in title for title, _ in self.messages))

    def test_failed_job_and_retry(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        with mock.patch.dict(os.environ, {"FAKE_FFMPEG_STATE": str(self.state_file), "FAKE_FFMPEG_FAILS": "10"}):
            result = manager.add_jobs([str(self.source)], {"container": "mkv", "codec": "h264"})
            self.assertTrue(result["success"], result)
            job = self.wait_status({"failed"}, timeout=20)
        self.assertEqual(job["status"], "failed")
        self.assertIn("fake", job["error"])
        job_id = job["id"]
        with mock.patch.dict(os.environ, {"FAKE_FFMPEG_STATE": str(self.state_file), "FAKE_FFMPEG_FAILS": "0"}):
            retry = manager.retry(job_id)
            self.assertTrue(retry["success"], retry)
            job = self.wait_status({"completed", "failed"}, timeout=20)
        self.assertEqual(job["status"], "completed")
        self.assertEqual(job["error"], "")
        self.assertTrue(manager.remove(job_id)["success"])
        self.assertEqual(manager.snapshot()["jobs"], [])

    def test_failure_error_contains_root_cause(self):
        """真实报错链（mov_text 字幕复制进 MKV）应把根因写进任务错误。"""
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        stderr_text = "\n".join(
            [FfmpegErrorSummaryTest.ROOT_CAUSE]
            + FfmpegErrorSummaryTest.CHAIN
            + ["Conversion failed!"]
        ) + "\n"
        with mock.patch.dict(os.environ, {"FAKE_FFMPEG_STDERR": stderr_text}):
            result = manager.add_jobs([str(self.source)], {"container": "mkv", "codec": "h264"})
            self.assertTrue(result["success"], result)
            job = self.wait_status({"failed"}, timeout=20)
        self.assertEqual(job["status"], "failed")
        self.assertIn("Subtitle codec 94213 is not supported", job["error"])
        self.assertIn("字幕编码与目标容器不兼容", job["error"])
        history = job["attempt_history"]
        self.assertTrue(history)
        self.assertIn("Subtitle codec 94213 is not supported", history[-1]["error"])

    def test_cancel_running_job(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        with mock.patch.dict(os.environ, {"FAKE_FFMPEG_SLEEP": "20"}):
            result = manager.add_jobs([str(self.source)], {"container": "mkv", "codec": "h264"})
            self.assertTrue(result["success"], result)
            deadline = time.time() + 5
            while time.time() < deadline:
                snapshot = manager.snapshot()
                if snapshot["jobs"] and snapshot["jobs"][0]["status"] == "running":
                    break
                time.sleep(0.05)
            else:
                self.fail("任务没有进入 running 状态")
            job_id = snapshot["jobs"][0]["id"]
            cancel = manager.cancel(job_id)
            self.assertTrue(cancel["success"], cancel)
            job = self.wait_status({"cancelled"}, timeout=10)
        self.assertEqual(job["status"], "cancelled")
        self.assertEqual(list(self.output.glob("*.part")), [])

    def test_add_validation(self):
        config = self.make_config(acceleration="auto")
        manager = self.make_manager(config, fake_caps(nvenc=False))
        self.assertFalse(manager.add_jobs([], None)["success"])
        # 路径不在允许根目录
        outside = pathlib.Path("/tmp/outside-vt-test.mkv")
        outside.write_bytes(b"x")
        try:
            result = manager.add_jobs([str(outside)], None)
            self.assertFalse(result["success"])
            self.assertTrue(result["skipped"])
        finally:
            outside.unlink(missing_ok=True)
        # 非视频后缀
        text = self.root / "a.txt"
        text.write_text("x")
        result = manager.add_jobs([str(text)], None)
        self.assertFalse(result["success"])
        self.assertTrue(any("视频" in item["message"] for item in result["skipped"]))
        # 强制 NVENC + 显卡不支持 AV1
        result = manager.add_jobs([str(self.source)], {"codec": "av1", "acceleration": "nvenc"})
        self.assertFalse(result["success"])
        self.assertTrue(any("AV1" in item["message"] for item in result["skipped"]))

    def test_remove_source_after_success(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        result = manager.add_jobs(
            [str(self.source)],
            {"container": "mkv", "codec": "h264", "remove_source": True},
        )
        self.assertTrue(result["success"], result)
        job = self.wait_status({"completed", "failed", "cancelled"})
        self.assertEqual(job["status"], "completed")
        self.assertTrue(job["source_removed"])
        self.assertFalse(self.source.exists())
        self.assertTrue((self.output / "source.transcoded.mkv").is_file())

    def test_failure_keeps_source(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        with mock.patch.dict(os.environ, {"FAKE_FFMPEG_STATE": str(self.state_file), "FAKE_FFMPEG_FAILS": "10"}):
            result = manager.add_jobs(
                [str(self.source)],
                {"container": "mkv", "codec": "h264", "remove_source": True},
            )
            self.assertTrue(result["success"], result)
            job = self.wait_status({"failed"}, timeout=20)
        self.assertFalse(job["source_removed"])
        self.assertTrue(self.source.exists())

    def test_clear_finished(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        result = manager.add_jobs([str(self.source)], {"container": "mkv", "codec": "h264"})
        self.assertTrue(result["success"], result)
        self.wait_status({"completed"})
        cleared = manager.clear_finished()
        self.assertTrue(cleared["success"])
        self.assertEqual(cleared["removed"], 1)
        self.assertEqual(manager.snapshot()["jobs"], [])

    # ------------------------------------------------------------------
    # 批量取消 / 移除
    # ------------------------------------------------------------------
    def batch_job(self, job_id: str, status: str, index: int = 0) -> dict:
        return {
            "id": job_id,
            "source": str(self.root / f"batch-{index}.mkv"),
            "dest": str(self.output / f"batch-{index}.mkv"),
            "status": status,
            "progress": 0,
            "created_at": float(index),
            "options": {},
        }

    def make_batch_manager(self, jobs):
        """构造只加载给定任务、不启动工作线程的管理器，便于同步验证批量状态机。"""
        self.batch_saves = []
        config = self.make_config(acceleration="cpu")
        persisted = [dict(item) for item in jobs]

        def load():
            return [dict(item) for item in persisted]

        def save(items):
            self.batch_saves.append(list(items))

        manager = TranscodeManager(
            config_getter=lambda: config,
            load_jobs=load,
            save_jobs=save,
            probe_func=lambda ffprobe, path: (fake_media(path), ""),
            caps_func=lambda ffmpeg, ffprobe, force=False, log=None: fake_caps(),
            verify_func=lambda path: (True, ""),
        )
        self.manager = manager
        return manager

    def mark_running(self, manager, job_ids):
        """把已加载的排队任务切换为运行中并挂上取消事件。"""
        events = {}
        targets = set(job_ids)
        with manager._lock:
            for job in manager._jobs:
                if job["id"] in targets:
                    job["status"] = "running"
                    event = threading.Event()
                    manager._cancel_events[job["id"]] = event
                    events[job["id"]] = event
        return events

    def test_normalize_job_ids(self):
        self.assertEqual(normalize_job_ids(None), [])
        self.assertEqual(normalize_job_ids(""), [])
        self.assertEqual(normalize_job_ids("a, b\na"), ["a", "b"])
        self.assertEqual(normalize_job_ids(["b", "a", "b", "", None]), ["b", "a"])
        self.assertEqual(normalize_job_ids(("a", "b")), ["a", "b"])
        self.assertEqual(normalize_job_ids({"a"}), ["a"])

    def test_cancel_many_handles_mixed_states(self):
        manager = self.make_batch_manager(
            [
                self.batch_job("q1", "queued", 1),
                self.batch_job("q2", "queued", 2),
                self.batch_job("r1", "queued", 3),
                self.batch_job("done", "completed", 4),
                self.batch_job("failed", "failed", 5),
            ]
        )
        events = self.mark_running(manager, ["r1"])
        result = manager.cancel_many(["q1", "q1", "r1", "done", "missing"])
        self.assertTrue(result["success"], result)
        self.assertEqual(result["cancelled"], 1)
        self.assertEqual(result["stopping"], 1)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["not_found"], 1)
        self.assertIn("已取消 1 个排队任务", result["message"])
        self.assertIn("正在停止 1 个运行中任务", result["message"])
        self.assertIn("跳过 1 个不可取消任务", result["message"])
        self.assertIn("1 个任务不存在", result["message"])
        jobs = {job["id"]: job for job in manager.snapshot()["jobs"]}
        self.assertEqual(jobs["q1"]["status"], "cancelled")
        self.assertEqual(jobs["q1"]["error"], "用户取消")
        self.assertIsNotNone(jobs["q1"]["finished_at"])
        self.assertFalse(jobs["q1"]["cancel_requested"])
        self.assertEqual(jobs["q2"]["status"], "queued")
        self.assertEqual(jobs["r1"]["status"], "running")
        self.assertTrue(jobs["r1"]["cancel_requested"])
        self.assertTrue(events["r1"].is_set())
        self.assertEqual(jobs["done"]["status"], "completed")
        self.assertEqual(jobs["failed"]["status"], "failed")
        # 持久化快照里排队任务已是 cancelled，运行中任务已带取消标记
        saved = {job["id"]: job for job in self.batch_saves[-1]}
        self.assertEqual(saved["q1"]["status"], "cancelled")
        self.assertEqual(saved["q1"]["error"], "用户取消")
        self.assertIsNotNone(saved["q1"]["finished_at"])
        self.assertTrue(saved["r1"]["cancel_requested"])
        self.assertEqual(saved["q2"]["status"], "queued")

    def test_cancel_many_noop_cases(self):
        manager = self.make_batch_manager(
            [
                self.batch_job("done", "completed", 1),
                self.batch_job("failed", "failed", 2),
                self.batch_job("cancelled", "cancelled", 3),
            ]
        )
        skipped = manager.cancel_many(["done", "failed", "cancelled"])
        self.assertFalse(skipped["success"])
        self.assertEqual(
            (
                skipped["cancelled"],
                skipped["stopping"],
                skipped["skipped"],
                skipped["not_found"],
            ),
            (0, 0, 3, 0),
        )
        self.assertEqual(skipped["message"], "所选任务均不可取消")
        self.assertEqual(self.batch_saves, [])

        unknown = manager.cancel_many(["nope1", "nope2"])
        self.assertFalse(unknown["success"])
        self.assertEqual(unknown["not_found"], 2)
        self.assertEqual(unknown["message"], "所选任务不存在")

        mixed = manager.cancel_many(["done", "nope"])
        self.assertFalse(mixed["success"])
        self.assertEqual(mixed["skipped"], 1)
        self.assertEqual(mixed["not_found"], 1)
        self.assertIn("所选任务均不可取消", mixed["message"])
        self.assertIn("1 个任务不存在", mixed["message"])

        empty = manager.cancel_many([])
        self.assertFalse(empty["success"])
        self.assertEqual(empty["message"], "没有可取消的任务")
        invalid = manager.cancel_many([None, "", "  "])
        self.assertFalse(invalid["success"])
        self.assertEqual(invalid["message"], "没有可取消的任务")
        self.assertEqual(self.batch_saves, [])

    def test_cancel_all_cancels_queued_and_running(self):
        manager = self.make_batch_manager(
            [
                self.batch_job("q1", "queued", 1),
                self.batch_job("q2", "queued", 2),
                self.batch_job("r1", "queued", 3),
                self.batch_job("done", "completed", 4),
            ]
        )
        events = self.mark_running(manager, ["r1"])
        result = manager.cancel_all()
        self.assertEqual(
            set(result),
            {"success", "cancelled", "stopping", "skipped", "not_found", "message"},
        )
        self.assertTrue(result["success"], result)
        self.assertEqual(result["cancelled"], 2)
        self.assertEqual(result["stopping"], 1)
        self.assertEqual(result["skipped"], 0)
        self.assertEqual(result["not_found"], 0)
        self.assertIn("已取消 2 个排队任务", result["message"])
        self.assertIn("正在停止 1 个运行中任务", result["message"])
        jobs = {job["id"]: job for job in manager.snapshot()["jobs"]}
        self.assertEqual(jobs["q1"]["status"], "cancelled")
        self.assertEqual(jobs["q2"]["status"], "cancelled")
        self.assertEqual(jobs["q1"]["error"], "用户取消")
        self.assertIsNotNone(jobs["q2"]["finished_at"])
        self.assertTrue(jobs["r1"]["cancel_requested"])
        self.assertTrue(events["r1"].is_set())
        self.assertEqual(jobs["done"]["status"], "completed")
        saved = {job["id"]: job for job in self.batch_saves[-1]}
        self.assertEqual(saved["q1"]["status"], "cancelled")
        self.assertEqual(saved["q2"]["status"], "cancelled")
        self.assertTrue(saved["r1"]["cancel_requested"])

    def test_cancel_all_without_actionable_jobs(self):
        manager = self.make_batch_manager([self.batch_job("done", "completed", 1)])
        expected = {
            "success": False,
            "message": "没有可取消的任务",
            "cancelled": 0,
            "stopping": 0,
            "skipped": 0,
            "not_found": 0,
        }
        self.assertEqual(manager.cancel_all(), expected)
        empty_manager = self.make_batch_manager([])
        self.assertEqual(empty_manager.cancel_all(), expected)
        self.assertEqual(self.batch_saves, [])

    def test_remove_many_removes_non_running_and_skips_running(self):
        manager = self.make_batch_manager(
            [
                self.batch_job("q1", "queued", 1),
                self.batch_job("c1", "completed", 2),
                self.batch_job("f1", "failed", 3),
                self.batch_job("x1", "cancelled", 4),
                self.batch_job("r1", "queued", 5),
            ]
        )
        self.mark_running(manager, ["r1"])
        result = manager.remove_many(["q1", "q1", "c1", "f1", "x1", "r1", "missing"])
        self.assertTrue(result["success"], result)
        self.assertEqual(result["removed"], 4)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["not_found"], 1)
        self.assertIn("已移除 4 条任务记录", result["message"])
        self.assertIn("跳过 1 个运行中任务", result["message"])
        self.assertIn("1 个任务不存在", result["message"])
        self.assertEqual([job["id"] for job in manager.snapshot()["jobs"]], ["r1"])
        self.assertEqual([job["id"] for job in self.batch_saves[-1]], ["r1"])

        # 只选运行中任务：全部跳过，success 为 False
        only_running = manager.remove_many(["r1"])
        self.assertFalse(only_running["success"])
        self.assertEqual(only_running["removed"], 0)
        self.assertEqual(only_running["skipped"], 1)
        self.assertEqual(only_running["not_found"], 0)
        self.assertEqual(only_running["message"], "所选任务正在运行，请先取消后再删除")
        self.assertEqual([job["id"] for job in manager.snapshot()["jobs"]], ["r1"])

        # 运行中 + 不存在：提示先取消，同时说明不存在的数量
        mixed = manager.remove_many(["r1", "ghost"])
        self.assertFalse(mixed["success"])
        self.assertEqual(mixed["skipped"], 1)
        self.assertEqual(mixed["not_found"], 1)
        self.assertIn("所选任务正在运行，请先取消后再删除", mixed["message"])
        self.assertIn("1 个任务不存在", mixed["message"])

    def test_remove_many_noop_cases(self):
        manager = self.make_batch_manager([self.batch_job("done", "completed", 1)])
        unknown = manager.remove_many(["nope1", "nope2"])
        self.assertFalse(unknown["success"])
        self.assertEqual(unknown["removed"], 0)
        self.assertEqual(unknown["skipped"], 0)
        self.assertEqual(unknown["not_found"], 2)
        self.assertEqual(unknown["message"], "所选任务不存在")
        self.assertEqual(self.batch_saves, [])

        empty = manager.remove_many([])
        self.assertFalse(empty["success"])
        self.assertEqual(empty["message"], "没有可移除的任务记录")
        invalid = manager.remove_many([None, "", "  "])
        self.assertFalse(invalid["success"])
        self.assertEqual(invalid["message"], "没有可移除的任务记录")
        self.assertEqual(self.batch_saves, [])
        self.assertEqual(len(manager.snapshot()["jobs"]), 1)

    def test_remove_all_removes_non_running_records(self):
        manager = self.make_batch_manager(
            [
                self.batch_job("q1", "queued", 1),
                self.batch_job("c1", "completed", 2),
                self.batch_job("f1", "failed", 3),
                self.batch_job("x1", "cancelled", 4),
                self.batch_job("r1", "queued", 5),
            ]
        )
        self.mark_running(manager, ["r1"])
        result = manager.remove_all()
        self.assertTrue(result["success"], result)
        self.assertEqual(result["removed"], 4)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["not_found"], 0)
        self.assertIn("已移除 4 条任务记录", result["message"])
        self.assertIn("跳过 1 个运行中任务", result["message"])
        self.assertEqual([job["id"] for job in manager.snapshot()["jobs"]], ["r1"])
        self.assertEqual([job["id"] for job in self.batch_saves[-1]], ["r1"])

        # 仅剩运行中任务：不可移除，返回 skipped 计数
        only_running = manager.remove_all()
        self.assertFalse(only_running["success"])
        self.assertEqual(only_running["removed"], 0)
        self.assertEqual(only_running["skipped"], 1)
        self.assertEqual(only_running["not_found"], 0)
        self.assertIn("仅剩运行中的任务，请先取消后再删除", only_running["message"])
        self.assertIn("1", only_running["message"])
        self.assertEqual([job["id"] for job in manager.snapshot()["jobs"]], ["r1"])

    def test_remove_all_noop_cases(self):
        manager = self.make_batch_manager([])
        self.assertEqual(
            manager.remove_all(),
            {
                "success": False,
                "removed": 0,
                "skipped": 0,
                "not_found": 0,
                "message": "没有可移除的任务记录",
            },
        )
        self.assertEqual(self.batch_saves, [])

    def test_single_cancel_and_remove_remain_compatible(self):
        manager = self.make_batch_manager([self.batch_job("q1", "queued", 1)])
        cancelled = manager.cancel("q1")
        self.assertTrue(cancelled["success"])
        self.assertEqual(cancelled["message"], "已取消")
        job = manager.snapshot()["jobs"][0]
        self.assertEqual(job["status"], "cancelled")
        self.assertEqual(job["error"], "用户取消")
        removed = manager.remove("q1")
        self.assertTrue(removed["success"])
        self.assertEqual(manager.snapshot()["jobs"], [])

    def test_persisted_running_job_marked_failed(self):
        config = self.make_config(acceleration="cpu")
        persisted = [
            {
                "id": "old",
                "source": str(self.source),
                "dest": str(self.output / "old.mkv"),
                "status": "running",
                "progress": 50,
                "created_at": 1,
                "options": {},
            }
        ]
        manager = TranscodeManager(
            config_getter=lambda: config,
            load_jobs=lambda: persisted,
            save_jobs=lambda jobs: None,
            probe_func=lambda ffprobe, path: (fake_media(path), ""),
            caps_func=lambda ffmpeg, ffprobe, force=False, log=None: fake_caps(),
        )
        self.manager = manager
        snapshot = manager.snapshot()
        self.assertEqual(snapshot["jobs"][0]["status"], "failed")
        self.assertIn("中断", snapshot["jobs"][0]["error"])


    def wait_all_finished(self, expected: int, timeout: float = 25.0):
        deadline = time.time() + timeout
        while time.time() < deadline:
            snapshot = self.manager.snapshot()
            jobs = snapshot["jobs"]
            if len(jobs) >= expected and all(
                job["status"] in {"completed", "failed", "cancelled"} for job in jobs
            ):
                return jobs
            time.sleep(0.05)
        self.fail(f"等待任务结束超时：{self.manager.snapshot()}")

    def make_library(self) -> pathlib.Path:
        library = self.root / "library"
        (library / "sub").mkdir(parents=True)
        (library / "a.mkv").write_bytes(b"a")
        (library / "sub" / "b.mkv").write_bytes(b"b")
        (library / "notes.txt").write_text("x")
        return library

    def test_add_jobs_from_folder_recursively(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        library = self.make_library()
        result = manager.add_jobs([str(library)], {"container": "mkv", "codec": "h264"})
        self.assertTrue(result["success"], result)
        self.assertEqual(len(result["created"]), 2)
        self.assertEqual(
            {item["source"] for item in result["created"]},
            {str(library / "a.mkv"), str(library / "sub" / "b.mkv")},
        )
        jobs = self.wait_all_finished(2)
        self.assertTrue(all(job["status"] == "completed" for job in jobs))
        self.assertTrue((self.output / "a.transcoded.mkv").is_file())
        self.assertTrue((self.output / "b.transcoded.mkv").is_file())

    def test_add_jobs_folder_skips_transcoded_outputs(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        library = self.make_library()
        (library / "a.transcoded.mkv").write_bytes(b"previous output")
        (library / "sub" / "b.transcoded (2).mkv").write_bytes(b"previous output")
        result = manager.add_jobs([str(library)], {"container": "mkv", "codec": "h264"})
        self.assertTrue(result["success"], result)
        self.assertEqual(len(result["created"]), 2)
        self.assertEqual(
            {item["source"] for item in result["created"]},
            {str(library / "a.mkv"), str(library / "sub" / "b.mkv")},
        )

    def test_add_jobs_folder_and_file_deduplicated(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        library = self.make_library()
        result = manager.add_jobs(
            [str(library), str(library / "a.mkv")], {"container": "mkv", "codec": "h264"}
        )
        self.assertTrue(result["success"], result)
        self.assertEqual(len(result["created"]), 2)

    def test_add_jobs_empty_folder(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        empty = self.root / "empty"
        empty.mkdir()
        result = manager.add_jobs([str(empty)], None)
        self.assertFalse(result["success"])
        self.assertTrue(any("没有找到视频文件" in item["message"] for item in result["skipped"]))

    def test_add_jobs_folder_truncates_at_limit(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        library = self.make_library()
        with mock.patch("transcoder.MAX_BATCH_JOBS", 1):
            result = manager.add_jobs([str(library)], {"container": "mkv", "codec": "h264"})
        self.assertTrue(result["success"], result)
        self.assertEqual(len(result["created"]), 1)
        self.assertTrue(any("超出部分" in item["message"] for item in result["skipped"]))

    def test_probe_preview_expands_folder(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        library = self.make_library()
        preview = manager.probe_preview([str(library)], {"container": "mkv", "codec": "h264"})
        self.assertTrue(preview["success"], preview)
        self.assertEqual(preview["total"], 2)
        self.assertFalse(preview["truncated"])
        self.assertEqual(
            {item["path"] for item in preview["items"]},
            {str(library / "a.mkv"), str(library / "sub" / "b.mkv")},
        )
        self.assertTrue(all(item["ok"] for item in preview["items"]))

    def test_copy_video_job(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        result = manager.add_jobs(
            [str(self.source)],
            {"video_mode": "copy", "audio_codec": "aac", "container": "mkv"},
        )
        self.assertTrue(result["success"], result)
        created = result["created"][0]
        self.assertEqual(created["video_mode"], "copy")
        self.assertTrue(created["copy_video"])
        self.assertEqual(created["encoder"], "copy")
        self.assertIn("复制原视频流", created["encoder_label"])
        self.assertIn("复制原视频流", created["codec_label"])
        job = self.wait_status({"completed", "failed", "cancelled"})
        self.assertEqual(job["status"], "completed")
        self.assertTrue((self.output / "source.transcoded.mkv").is_file())


    def test_handle_progress_line_falls_back_to_frame(self):
        manager = TranscodeManager(
            config_getter=PluginConfig,
            load_jobs=lambda: [],
            save_jobs=lambda jobs: None,
        )
        job = {"id": "test", "progress": 0, "started_at": time.time() - 10}
        state = {}
        for line in (
            "frame=250\n",
            "fps=600.0\n",
            "out_time=N/A\n",
            "speed=N/A\n",
            "progress=continue\n",
        ):
            manager._handle_progress_line(
                job, line, 100, state, expected_frames=1000, frame_fps=10.0
            )
        self.assertEqual(job["progress"], 25.0)
        self.assertEqual(job["out_time"], 25.0)
        self.assertEqual(job["fps"], 600.0)
        self.assertIsNotNone(job["speed"])
        self.assertGreater(job["speed"], 2.0)
        self.assertLess(job["speed"], 3.0)
        self.assertIsNotNone(job["eta_seconds"])
        self.assertGreater(job["eta_seconds"], 0)
        manager.stop()

    def test_handle_progress_line_frame_beats_stalled_out_time(self):
        manager = TranscodeManager(
            config_getter=PluginConfig,
            load_jobs=lambda: [],
            save_jobs=lambda jobs: None,
        )
        job = {"id": "test", "progress": 0, "started_at": time.time() - 20}
        state = {}
        for line in (
            "frame=500\n",
            "out_time=00:00:25.000000\n",
            "speed=5.0x\n",
            "progress=continue\n",
        ):
            manager._handle_progress_line(
                job, line, 100, state, expected_frames=1000, frame_fps=10.0
            )
        # out_time 停在 25%，但帧数已到 50%，应以帧数为准
        self.assertEqual(job["progress"], 50.0)
        self.assertEqual(job["out_time"], 50.0)
        manager.stop()

    def test_expected_frame_count(self):
        media = fake_media("/medias/test.mkv")
        frames, fps = expected_frame_count(media, JobOptions.from_dict({}))
        self.assertEqual(frames, 60)
        self.assertEqual(fps, 30.0)

        # 复制视频流时不使用“目标帧率”选项（该选项不会生效）
        options = JobOptions.from_dict({"video_mode": "copy", "fps": "60"})
        frames, fps = expected_frame_count(media, options)
        self.assertEqual(frames, 60)
        self.assertEqual(fps, 30.0)

        # 重新编码且修改帧率时，按目标帧率估算输出帧数
        options = JobOptions.from_dict({"fps": "60"})
        frames, fps = expected_frame_count(media, options)
        self.assertEqual(frames, 120)
        self.assertEqual(fps, 60.0)

        media.duration = 0
        self.assertEqual(expected_frame_count(media, JobOptions.from_dict({})), (0, 0.0))


    def test_inplace_replace_source_after_success(self):
        config = self.make_config(
            acceleration="cpu", output_mode="sibling", output_dir="", filename_suffix=""
        )
        manager = self.make_manager(config)
        self.assertEqual(self.source.read_bytes(), b"source-data")
        result = manager.add_jobs(
            [str(self.source)],
            {
                "container": "mkv",
                "codec": "h264",
                "filename_suffix": "",
                "remove_source": True,
            },
        )
        self.assertTrue(result["success"], result)
        self.assertEqual(
            pathlib.Path(result["created"][0]["dest"]).resolve(), self.source.resolve()
        )
        job = self.wait_status({"completed", "failed", "cancelled"})
        self.assertEqual(job["status"], "completed", job)
        # 源文件被同名输出原子替换，不产生额外文件
        self.assertEqual(self.source.read_bytes(), b"fake-encoded-output")
        leftovers = [
            item.name
            for item in self.root.iterdir()
            if item.is_file() and item.name.startswith("source")
        ]
        self.assertEqual(leftovers, ["source.mkv"])

    def test_inplace_replace_failure_keeps_source(self):
        config = self.make_config(
            acceleration="cpu", output_mode="sibling", output_dir="", filename_suffix=""
        )
        manager = self.make_manager(config)
        with mock.patch.dict(
            os.environ,
            {"FAKE_FFMPEG_STATE": str(self.state_file), "FAKE_FFMPEG_FAILS": "10"},
        ):
            result = manager.add_jobs(
                [str(self.source)],
                {
                    "container": "mkv",
                    "codec": "h264",
                    "filename_suffix": "",
                    "remove_source": True,
                },
            )
            self.assertTrue(result["success"], result)
            job = self.wait_status({"failed"}, timeout=20)
        self.assertEqual(job["status"], "failed")
        self.assertEqual(self.source.read_bytes(), b"source-data")

    def test_empty_suffix_without_remove_source_rejected(self):
        config = self.make_config(acceleration="cpu")
        manager = self.make_manager(config)
        result = manager.add_jobs(
            [str(self.source)],
            {
                "container": "mkv",
                "codec": "h264",
                "output_mode": "sibling",
                "filename_suffix": "",
                "remove_source": False,
            },
        )
        self.assertFalse(result["success"])
        self.assertIn("原地替换", result["message"])

    def test_default_options_inplace_replace(self):
        """默认配置（空后缀 + 成功后删除源文件）端到端原地替换源文件。"""
        config = PluginConfig.from_dict(
            {
                "enabled": True,
                "allowed_roots": [str(self.root)],
                "ffmpeg_path": str(self.fake_ffmpeg),
                "ffprobe_path": "ffprobe",
                "acceleration": "cpu",
            }
        )
        self.assertEqual(config.output_mode, "sibling")
        self.assertEqual(config.filename_suffix, "")
        self.assertTrue(config.remove_source)
        manager = self.make_manager(config)
        # 不显式指定后缀与删除源文件，完全使用插件默认值
        result = manager.add_jobs([str(self.source)], {"container": "mkv", "codec": "h264"})
        self.assertTrue(result["success"], result)
        created = result["created"][0]
        self.assertEqual(created["options"]["filename_suffix"], "")
        self.assertTrue(created["options"]["remove_source"])
        self.assertEqual(pathlib.Path(created["dest"]).resolve(), self.source.resolve())
        job = self.wait_status({"completed", "failed", "cancelled"})
        self.assertEqual(job["status"], "completed", job)
        self.assertEqual(self.source.read_bytes(), b"fake-encoded-output")
        leftovers = sorted(
            item.name
            for item in self.root.iterdir()
            if item.is_file() and item.name.startswith("source")
        )
        self.assertEqual(leftovers, ["source.mkv"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

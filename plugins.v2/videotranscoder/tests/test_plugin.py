"""VideoTranscoder 插件装载、表单与 API 测试（MoviePilot 环境用桩替代）。

运行：``python3 plugins.v2/videotranscoder/tests/test_plugin.py``
"""

from __future__ import annotations

import pathlib
import sys
import unittest

TESTS_DIR = pathlib.Path(__file__).resolve().parent
PLUGIN_DIR = TESTS_DIR.parent
PLUGIN_PARENT = PLUGIN_DIR.parent

sys.path.insert(0, str(TESTS_DIR))
sys.path.insert(0, str(PLUGIN_PARENT))

import stubs  # noqa: E402

stubs.install_stubs()

import videotranscoder as plugin_module  # noqa: E402
from videotranscoder import VideoTranscoder  # noqa: E402


def iter_form_models(node):
    if isinstance(node, dict):
        props = node.get("props")
        if isinstance(props, dict) and "model" in props:
            yield props["model"]
        for value in node.values():
            yield from iter_form_models(value)
    elif isinstance(node, (list, tuple)):
        for item in node:
            yield from iter_form_models(item)


def find_form_node(node, model):
    if isinstance(node, dict):
        if isinstance(node.get("props"), dict) and node["props"].get("model") == model:
            return node
        for value in node.values():
            found = find_form_node(value, model)
            if found:
                return found
    elif isinstance(node, (list, tuple)):
        for item in node:
            found = find_form_node(item, model)
            if found:
                return found
    return None


class FakeManager:
    def __init__(self):
        self.calls = []

    def capabilities_dict(self, force=False):
        self.calls.append(("capabilities", force))
        return {"success": True, "force": force}

    def probe_preview(self, paths, options=None):
        self.calls.append(("probe", paths, options))
        return {"success": True, "items": []}

    def snapshot(self):
        self.calls.append(("snapshot",))
        return {"success": True, "jobs": []}

    def add_jobs(self, paths, options=None):
        self.calls.append(("add", paths, options))
        return {"success": True}

    def cancel(self, job_id):
        self.calls.append(("cancel", job_id))
        return {"success": True}

    def retry(self, job_id):
        self.calls.append(("retry", job_id))
        return {"success": True}

    def remove(self, job_id):
        self.calls.append(("remove", job_id))
        return {"success": True}

    def clear_finished(self):
        self.calls.append(("clear",))
        return {"success": True, "removed": 1}

    def stop(self):
        self.calls.append(("stop",))

    def start(self):
        self.calls.append(("start",))


class MetadataTest(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(VideoTranscoder.plugin_name, "视频转码")
        self.assertTrue(VideoTranscoder.plugin_version)
        self.assertEqual(VideoTranscoder.plugin_config_prefix, "videotranscoder_")
        self.assertTrue(VideoTranscoder.plugin_icon.endswith(".png"))
        self.assertEqual(VideoTranscoder.plugin_author, "zongren")
        self.assertEqual(VideoTranscoder.auth_level, 1)
        self.assertTrue(VideoTranscoder.__doc__)

    def test_render_mode_and_dist_artifacts(self):
        mode, dist = VideoTranscoder.get_render_mode()
        self.assertEqual(mode, "vue")
        self.assertEqual(dist, "dist/assets")
        remote_entry = PLUGIN_DIR / dist / "remoteEntry.js"
        self.assertTrue(remote_entry.is_file(), f"缺少前端构建产物：{remote_entry}")
        self.assertTrue((PLUGIN_DIR / "dist" / "index.html").is_file())

    def test_get_page_returns_empty_for_vue(self):
        plugin = VideoTranscoder()
        self.assertEqual(plugin.get_page(), [])


class FormTest(unittest.TestCase):
    def setUp(self):
        self.plugin = VideoTranscoder()

    def test_form_contains_core_fields_and_defaults(self):
        form, model = self.plugin.get_form()
        self.assertIsInstance(form, list)
        self.assertTrue(form)
        models = set(iter_form_models(form))
        for key in (
            "enabled",
            "ffmpeg_path",
            "acceleration",
            "hw_decode",
            "default_container",
            "default_codec",
            "default_video_mode",
            "default_resolution",
            "default_fps",
            "default_audio_codec",
            "default_subtitle_mode",
            "output_mode",
            "output_dir",
            "allowed_roots",
            "remove_source",
        ):
            self.assertIn(key, models)
        self.assertIn("enabled", model)
        self.assertEqual(model["default_codec"], "hevc")
        self.assertEqual(model["default_container"], "mkv")
        self.assertEqual(model["default_video_mode"], "encode")
        self.assertFalse(model["remove_source"])
        self.assertEqual(model["allowed_roots"], ["/medias"])

        codec_select = find_form_node(form, "default_codec")
        values = {item["value"] for item in codec_select["props"]["items"]}
        self.assertEqual(values, {"h264", "hevc", "av1", "vp9"})

        video_mode_select = find_form_node(form, "default_video_mode")
        values = {item["value"] for item in video_mode_select["props"]["items"]}
        self.assertEqual(values, {"encode", "copy"})

        acceleration_select = find_form_node(form, "acceleration")
        values = {item["value"] for item in acceleration_select["props"]["items"]}
        self.assertEqual(values, {"auto", "nvenc", "cpu"})

    def test_form_reflects_stored_config(self):
        plugin = VideoTranscoder()
        plugin._config = plugin_module.PluginConfig.from_dict(
            {
                "enabled": True,
                "default_codec": "av1",
                "default_video_mode": "copy",
                "remove_source": True,
            }
        )
        _, model = plugin.get_form()
        self.assertTrue(model["enabled"])
        self.assertEqual(model["default_codec"], "av1")
        self.assertEqual(model["default_video_mode"], "copy")
        self.assertTrue(model["remove_source"])


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.plugin = VideoTranscoder()
        self.manager = FakeManager()
        self.plugin._manager = self.manager

    def test_api_routes(self):
        routes = {item["path"]: item for item in self.plugin.get_api()}
        self.assertEqual(
            set(routes),
            {
                "/capabilities",
                "/capabilities/refresh",
                "/probe",
                "/jobs",
                "/jobs/add",
                "/job/cancel",
                "/job/retry",
                "/job/remove",
                "/jobs/clear",
            },
        )
        self.assertEqual(routes["/jobs"]["methods"], ["GET"])
        self.assertEqual(routes["/jobs/add"]["methods"], ["POST"])
        self.assertEqual(routes["/capabilities"]["auth"], "bear")

    def test_api_delegates_to_manager(self):
        self.plugin.api_capabilities()
        self.plugin.api_refresh_capabilities()
        self.plugin.api_probe({"paths": ["/medias/a.mkv"], "options": {"codec": "h264"}})
        self.plugin.api_jobs()
        self.plugin.api_add_jobs({"paths": ["/medias/a.mkv"], "options": {"codec": "av1"}})
        self.plugin.api_cancel_job({"job_id": "abc"})
        self.plugin.api_retry_job({"job_id": "abc"})
        self.plugin.api_remove_job({"job_id": "abc"})
        self.plugin.api_clear_jobs()
        self.assertIn(("capabilities", False), self.manager.calls)
        self.assertIn(("capabilities", True), self.manager.calls)
        self.assertIn(("probe", ["/medias/a.mkv"], {"codec": "h264"}), self.manager.calls)
        self.assertIn(("add", ["/medias/a.mkv"], {"codec": "av1"}), self.manager.calls)
        self.assertIn(("cancel", "abc"), self.manager.calls)
        self.assertIn(("retry", "abc"), self.manager.calls)
        self.assertIn(("remove", "abc"), self.manager.calls)
        self.assertIn(("clear",), self.manager.calls)

    def test_api_requires_job_id(self):
        self.assertEqual(self.plugin.api_cancel_job({})["success"], False)
        self.assertEqual(self.plugin.api_retry_job({})["success"], False)
        self.assertEqual(self.plugin.api_remove_job({})["success"], False)

    def test_api_not_ready(self):
        plugin = VideoTranscoder()
        self.assertEqual(plugin.api_capabilities()["success"], False)
        self.assertEqual(plugin.api_jobs()["success"], False)


class LifecycleTest(unittest.TestCase):
    def tearDown(self):
        plugin = getattr(self, "plugin", None)
        if plugin is not None:
            plugin.stop_service()

    def test_init_disabled_and_stop(self):
        self.plugin = VideoTranscoder()
        self.plugin.init_plugin({"enabled": False})
        self.assertFalse(self.plugin.get_state())
        self.assertIsNotNone(self.plugin._manager)
        self.plugin.stop_service()
        self.assertIsNotNone(self.plugin._manager)

    def test_notify_respects_switch(self):
        stubs.POSTED_MESSAGES.clear()
        self.plugin = VideoTranscoder()
        self.plugin._config = plugin_module.PluginConfig.from_dict({"notify": True})
        self.plugin._notify("标题", "正文")
        self.assertEqual(len(stubs.POSTED_MESSAGES), 1)
        self.assertEqual(stubs.POSTED_MESSAGES[0]["title"], "标题")
        self.plugin._config = plugin_module.PluginConfig.from_dict({"notify": False})
        self.plugin._notify("标题", "正文")
        self.assertEqual(len(stubs.POSTED_MESSAGES), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)

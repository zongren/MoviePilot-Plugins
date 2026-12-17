"""VideoTranscoder 插件装载、表单与 API 测试（MoviePilot 环境用桩替代）。

运行：``python3 plugins.v2/videotranscoder/tests/test_plugin.py``
"""

from __future__ import annotations

import json
import pathlib
import sys
import unittest
from unittest import mock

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

    def cancel_many(self, job_ids):
        self.calls.append(("cancel_many", list(job_ids)))
        return {"success": True, "cancelled": len(job_ids)}

    def cancel_all(self):
        self.calls.append(("cancel_all",))
        return {"success": True, "cancelled": 2}

    def remove_many(self, job_ids):
        self.calls.append(("remove_many", list(job_ids)))
        return {"success": True, "removed": len(job_ids)}

    def remove_all(self):
        self.calls.append(("remove_all",))
        return {"success": True, "removed": 2}

    def clear_finished(self):
        self.calls.append(("clear",))
        return {"success": True, "removed": 1}

    def stop(self):
        self.calls.append(("stop",))

    def start(self):
        self.calls.append(("start",))


class FakeScanner:
    """媒体库扫描器桩：只记录委托调用。"""

    def __init__(self):
        self.calls = []

    def start(self, roots, filters=None):
        self.calls.append(("start", roots, filters))
        return {"success": True, "scan_id": "a1b2c3", "message": "扫描已开始", "scan": {}}

    def status(self, scan_id="", include_rows=False):
        self.calls.append(("status", scan_id, include_rows))
        return {"success": True, "scan": {"id": scan_id, "status": "completed"}}

    def cancel(self, scan_id=""):
        self.calls.append(("cancel", scan_id))
        return {"success": True, "message": "正在停止扫描"}

    def stop(self):
        self.calls.append(("stop",))


class MetadataTest(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(VideoTranscoder.plugin_name, "视频转码")
        # 版本号由 Lead 统一管理，这里只校验纯数字 MAJOR.MINOR.PATCH 格式
        self.assertRegex(VideoTranscoder.plugin_version, r"^\d+\.\d+\.\d+$")
        self.assertEqual(VideoTranscoder.plugin_config_prefix, "videotranscoder_")
        self.assertTrue(VideoTranscoder.plugin_icon.endswith(".png"))
        self.assertEqual(VideoTranscoder.plugin_author, "zongren")
        self.assertEqual(VideoTranscoder.auth_level, 1)
        self.assertTrue(VideoTranscoder.__doc__)
        self.assertIn("媒体库", VideoTranscoder.plugin_desc)
        self.assertIn("分辨率", VideoTranscoder.plugin_desc)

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
            "filename_suffix",
            "allowed_roots",
            "scan_roots",
            "remove_source",
        ):
            self.assertIn(key, models)
        self.assertIn("enabled", model)
        self.assertIn("scan_roots", model)
        self.assertEqual(model["scan_roots"], [])
        self.assertEqual(model["default_codec"], "hevc")
        self.assertEqual(model["default_container"], "mkv")
        self.assertEqual(model["default_video_mode"], "encode")
        # 默认：空后缀 + 成功后删除源文件 = 原地替换
        self.assertEqual(model["filename_suffix"], "")
        self.assertTrue(model["remove_source"])
        self.assertEqual(model["allowed_roots"], ["/medias"])

        scan_roots_input = find_form_node(form, "scan_roots")
        self.assertEqual(scan_roots_input["component"], "VTextarea")
        self.assertIn("媒体库扫描根目录", scan_roots_input["props"]["label"])
        self.assertEqual(scan_roots_input["props"]["rows"], 2)
        self.assertIn("/medias/Movies", scan_roots_input["props"]["placeholder"])

        codec_select = find_form_node(form, "default_codec")
        values = {item["value"] for item in codec_select["props"]["items"]}
        self.assertEqual(values, {"h264", "hevc", "av1", "vp9"})

        video_mode_select = find_form_node(form, "default_video_mode")
        values = {item["value"] for item in video_mode_select["props"]["items"]}
        self.assertEqual(values, {"encode", "copy"})

        acceleration_select = find_form_node(form, "acceleration")
        values = {item["value"] for item in acceleration_select["props"]["items"]}
        self.assertEqual(values, {"auto", "nvenc", "cpu"})

        suffix_input = find_form_node(form, "filename_suffix")
        self.assertIsNotNone(suffix_input)
        self.assertIn("原地替换", suffix_input["props"]["placeholder"])
        self.assertIn("原地替换", suffix_input["props"]["hint"])
        self.assertIn("成功", suffix_input["props"]["hint"])
        remove_source_switch = find_form_node(form, "remove_source")
        self.assertIn("默认开启", remove_source_switch["props"]["hint"])
        self.assertIn("原地替换", remove_source_switch["props"]["hint"])
        self.assertNotIn("默认关闭", remove_source_switch["props"]["hint"])
        form_text = json.dumps(form, ensure_ascii=False)
        self.assertIn("默认行为是原地替换源文件", form_text)
        self.assertIn("保留原片", form_text)
        self.assertNotIn("建议先关闭该选项", form_text)

    def test_form_reflects_stored_config(self):
        plugin = VideoTranscoder()
        plugin._config = plugin_module.PluginConfig.from_dict(
            {
                "enabled": True,
                "default_codec": "av1",
                "default_video_mode": "copy",
                "filename_suffix": ".small",
                "remove_source": False,
            }
        )
        _, model = plugin.get_form()
        self.assertTrue(model["enabled"])
        self.assertEqual(model["default_codec"], "av1")
        self.assertEqual(model["default_video_mode"], "copy")
        self.assertEqual(model["filename_suffix"], ".small")
        self.assertFalse(model["remove_source"])


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.plugin = VideoTranscoder()
        self.manager = FakeManager()
        self.scanner = FakeScanner()
        self.plugin._manager = self.manager
        self.plugin._scanner = self.scanner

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
                "/jobs/cancel",
                "/jobs/remove",
                "/jobs/clear",
                "/scan/roots",
                "/scan/start",
                "/scan/status",
                "/scan/cancel",
            },
        )
        self.assertEqual(routes["/jobs"]["methods"], ["GET"])
        self.assertEqual(routes["/jobs/add"]["methods"], ["POST"])
        self.assertEqual(routes["/jobs/cancel"]["methods"], ["POST"])
        self.assertEqual(routes["/jobs/remove"]["methods"], ["POST"])
        for path in ("/job/cancel", "/job/remove", "/jobs/cancel", "/jobs/remove", "/jobs/clear"):
            self.assertEqual(routes[path]["methods"], ["POST"])
            self.assertEqual(routes[path]["auth"], "bear")
            self.assertTrue(routes[path]["summary"])
        self.assertEqual(routes["/capabilities"]["auth"], "bear")
        self.assertEqual(routes["/scan/roots"]["methods"], ["GET"])
        self.assertEqual(routes["/scan/start"]["methods"], ["POST"])
        self.assertEqual(routes["/scan/status"]["methods"], ["POST"])
        self.assertEqual(routes["/scan/cancel"]["methods"], ["POST"])
        for path in ("/scan/roots", "/scan/start", "/scan/status", "/scan/cancel"):
            self.assertEqual(routes[path]["auth"], "bear")
            self.assertTrue(routes[path]["summary"])

    def test_api_delegates_to_manager(self):
        self.plugin.api_capabilities()
        self.plugin.api_refresh_capabilities()
        self.plugin.api_probe({"paths": ["/medias/a.mkv"], "options": {"codec": "h264"}})
        self.plugin.api_jobs()
        self.plugin.api_add_jobs({"paths": ["/medias/a.mkv"], "options": {"codec": "av1"}})
        self.plugin.api_cancel_job({"job_id": "abc"})
        self.plugin.api_retry_job({"job_id": "abc"})
        self.plugin.api_remove_job({"job_id": "abc"})
        self.plugin.api_cancel_jobs({"job_ids": ["job1", "job2"]})
        self.plugin.api_cancel_jobs({"all": True})
        self.plugin.api_remove_jobs({"job_ids": ["job1"]})
        self.plugin.api_remove_jobs({"all": True})
        self.plugin.api_clear_jobs()
        self.assertIn(("capabilities", False), self.manager.calls)
        self.assertIn(("capabilities", True), self.manager.calls)
        self.assertIn(("probe", ["/medias/a.mkv"], {"codec": "h264"}), self.manager.calls)
        self.assertIn(("add", ["/medias/a.mkv"], {"codec": "av1"}), self.manager.calls)
        self.assertIn(("cancel", "abc"), self.manager.calls)
        self.assertIn(("retry", "abc"), self.manager.calls)
        self.assertIn(("remove", "abc"), self.manager.calls)
        self.assertIn(("cancel_many", ["job1", "job2"]), self.manager.calls)
        self.assertIn(("cancel_all",), self.manager.calls)
        self.assertIn(("remove_many", ["job1"]), self.manager.calls)
        self.assertIn(("remove_all",), self.manager.calls)
        self.assertIn(("clear",), self.manager.calls)

    def test_api_requires_job_id(self):
        self.assertEqual(self.plugin.api_cancel_job({})["success"], False)
        self.assertEqual(self.plugin.api_retry_job({})["success"], False)
        self.assertEqual(self.plugin.api_remove_job({})["success"], False)

    def test_api_cancel_jobs_all_truthy_values(self):
        for value in (True, "true", "TRUE", "1", "yes", "on", 1):
            result = self.plugin.api_cancel_jobs({"all": value})
            self.assertTrue(result["success"], (value, result))
        self.assertEqual(
            [call for call in self.manager.calls if call[0] == "cancel_all"],
            [("cancel_all",)] * 7,
        )

    def test_api_cancel_jobs_job_ids_coercion(self):
        cases = [
            ({"all": False, "job_ids": ["a", "b"]}, ["a", "b"]),
            ({"all": "false", "job_ids": "c,d"}, ["c", "d"]),
            ({"job_ids": ("e",)}, ["e"]),
            ({"job_ids": {"f"}}, ["f"]),
            ({"job_ids": "g\ng"}, ["g"]),
        ]
        for payload, expected in cases:
            self.assertTrue(self.plugin.api_cancel_jobs(payload)["success"])
            self.assertIn(("cancel_many", expected), self.manager.calls)
        self.assertNotIn(("cancel_all",), self.manager.calls)

    def test_api_cancel_jobs_requires_job_ids(self):
        for payload in (
            None,
            {},
            {"all": False},
            {"all": "0"},
            {"job_ids": []},
            {"job_ids": ""},
            {"job_ids": [None, " "]},
        ):
            result = self.plugin.api_cancel_jobs(payload)
            self.assertEqual(result, {"success": False, "message": "缺少任务 ID"})
        self.assertEqual(self.manager.calls, [])

    def test_api_remove_jobs_all_truthy_values(self):
        for value in (True, "true", "1", "yes", "on"):
            result = self.plugin.api_remove_jobs({"all": value})
            self.assertTrue(result["success"], (value, result))
        self.assertEqual(
            [call for call in self.manager.calls if call[0] == "remove_all"],
            [("remove_all",)] * 5,
        )

    def test_api_remove_jobs_job_ids_coercion(self):
        self.plugin.api_remove_jobs({"job_ids": ["a", "b"]})
        self.plugin.api_remove_jobs({"all": False, "job_ids": "c"})
        self.plugin.api_remove_jobs({"job_ids": ("d", "d")})
        self.assertIn(("remove_many", ["a", "b"]), self.manager.calls)
        self.assertIn(("remove_many", ["c"]), self.manager.calls)
        self.assertIn(("remove_many", ["d"]), self.manager.calls)
        self.assertNotIn(("remove_all",), self.manager.calls)

    def test_api_remove_jobs_requires_job_ids(self):
        for payload in (
            None,
            {},
            {"all": "off"},
            {"job_ids": []},
            {"job_ids": "  "},
            {"job_ids": [None, ""]},
        ):
            result = self.plugin.api_remove_jobs(payload)
            self.assertEqual(result, {"success": False, "message": "缺少任务 ID"})
        self.assertEqual(self.manager.calls, [])

    def test_api_scan_delegates_to_scanner(self):
        filters = {"min_resolution": "2160p", "min_bitrate": 10}
        start = self.plugin.api_scan_start(
            {"roots": ["/medias/Movies"], "filters": filters}
        )
        self.assertTrue(start["success"])
        self.assertEqual(start["scan_id"], "a1b2c3")
        self.assertIn(("start", ["/medias/Movies"], filters), self.scanner.calls)

        status = self.plugin.api_scan_status({"scan_id": "a1b2c3", "include_rows": True})
        self.assertTrue(status["success"])
        self.assertIn(("status", "a1b2c3", True), self.scanner.calls)
        # 字符串形式的 include_rows 也兼容
        self.plugin.api_scan_status({"scan_id": "a1b2c3", "include_rows": "false"})
        self.assertIn(("status", "a1b2c3", False), self.scanner.calls)

        cancel = self.plugin.api_scan_cancel({"scan_id": "a1b2c3"})
        self.assertTrue(cancel["success"])
        self.assertIn(("cancel", "a1b2c3"), self.scanner.calls)

    def test_api_scan_roots(self):
        result = self.plugin.api_scan_roots()
        self.assertTrue(result["success"])
        self.assertIn("roots", result)
        self.assertIn("warnings", result)
        self.assertEqual(result["configured"], [])
        self.assertEqual(result["allowed_roots"], ["/medias"])
        self.assertEqual(result["limits"]["max_files"], 20000)
        self.assertEqual(result["limits"]["max_results"], 2000)
        self.assertEqual(result["limits"]["workers"], 4)
        # 无 MoviePilot 环境时回退到 allowed_roots
        if result["roots"]:
            root = result["roots"][0]
            self.assertEqual(root["source"], "allowed_roots")
            # v1.2.2 新增字段：key/priority/media_category/shared/aliases
            for field in ("key", "priority", "media_category", "shared", "aliases"):
                self.assertIn(field, root)
            self.assertEqual(root["key"], f'{root["path"]}::{root["name"]}')
            self.assertEqual(root["priority"], 999)
            self.assertFalse(root["shared"])
            self.assertEqual(root["aliases"], [])

    def test_api_scan_roots_passes_through_detected_roots(self):
        detected = [
            {
                "path": "/medias/Movies", "name": "Anime_Movies",
                "media_type": "电影", "media_category": "Anime",
                "key": "/medias/Movies::Anime_Movies", "priority": 2,
                "storage": "local", "source": "library", "allowed": True,
                "exists": True, "shared": True, "aliases": ["Movies"],
            },
            {
                "path": "/medias/Movies", "name": "Movies",
                "media_type": "电影", "media_category": "Movies",
                "key": "/medias/Movies::Movies", "priority": 4,
                "storage": "local", "source": "library", "allowed": True,
                "exists": True, "shared": True, "aliases": ["Anime_Movies"],
            },
        ]
        with mock.patch.object(
            plugin_module, "detect_library_roots", return_value=(detected, ["提示"])
        ):
            result = self.plugin.api_scan_roots()
        self.assertTrue(result["success"])
        self.assertEqual(result["roots"], detected)
        self.assertEqual(result["warnings"], ["提示"])

    def test_api_scan_start_accepts_object_roots(self):
        roots = [
            {
                "path": "/medias/Movies", "name": "Movies",
                "media_type": "电影", "media_category": "Movies",
            }
        ]
        result = self.plugin.api_scan_start({"roots": roots, "filters": {}})
        self.assertTrue(result["success"])
        self.assertIn(("start", roots, {}), self.scanner.calls)

    def test_api_scan_not_ready(self):
        plugin = VideoTranscoder()
        self.assertEqual(plugin.api_scan_roots()["success"], False)
        self.assertEqual(plugin.api_scan_start({})["success"], False)
        self.assertEqual(plugin.api_scan_status({})["success"], False)
        self.assertEqual(plugin.api_scan_cancel({})["success"], False)

    def test_api_not_ready_without_manager(self):
        plugin = VideoTranscoder()
        self.assertEqual(plugin.api_capabilities()["success"], False)
        self.assertEqual(plugin.api_jobs()["success"], False)
        for result in (
            plugin.api_cancel_jobs({"job_ids": ["abc"]}),
            plugin.api_cancel_jobs({"all": True}),
            plugin.api_remove_jobs({"job_ids": ["abc"]}),
            plugin.api_remove_jobs({"all": True}),
        ):
            self.assertFalse(result["success"])
            self.assertIn("尚未初始化", result["message"])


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
        self.assertIsNotNone(self.plugin._scanner)
        self.assertFalse(self.plugin._scanner.running)
        self.plugin.stop_service()
        self.assertIsNotNone(self.plugin._manager)
        self.assertIsNotNone(self.plugin._scanner)

    def test_stop_service_stops_scanner(self):
        self.plugin = VideoTranscoder()
        self.plugin._manager = FakeManager()
        self.plugin._scanner = FakeScanner()
        self.plugin.stop_service()
        self.assertIn(("stop",), self.plugin._manager.calls)
        self.assertIn(("stop",), self.plugin._scanner.calls)

    def test_init_plugin_keeps_existing_scanner(self):
        self.plugin = VideoTranscoder()
        scanner = FakeScanner()
        self.plugin._scanner = scanner
        self.plugin.init_plugin({"enabled": False})
        self.assertIs(self.plugin._scanner, scanner)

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

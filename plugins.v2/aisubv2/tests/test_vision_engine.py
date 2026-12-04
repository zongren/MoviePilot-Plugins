"""Offline unit tests for the vision subtitle engine."""

import json
import os
import pathlib
import sys
import tempfile
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # plugins.v2/aisubv2

from translate.subtitle_render import RenderedCue  # noqa: E402
from translate.vision_engine import (  # noqa: E402
    VISION_BATCH_SIZE,
    VisionCue,
    VisionSubtitleTranslator,
    build_vision_prompt,
    compose_srt,
    parse_vision_response,
)


class FakeProvider:
    """按图片数量生成响应，便于验证分批与补发逻辑。"""

    def __init__(self, responder):
        self.responder = responder
        self.calls = []
        self.last_usage = types.SimpleNamespace(prompt_tokens=10, completion_tokens=5)

    def complete_images(self, system, user, images):
        self.calls.append({"system": system, "user": user, "count": len(images)})
        return self.responder(len(images), len(self.calls))


def full_json(count, prefix="译", empty_ids=()):
    return json.dumps(
        [
            {"n": index, "t": "" if index in empty_ids else f"{prefix}{index}"}
            for index in range(1, count + 1)
        ],
        ensure_ascii=False,
    )


class ParseVisionResponseTest(unittest.TestCase):
    def test_bare_array(self):
        mapping = parse_vision_response('[{"n":1,"t":"甲"},{"n":2,"t":"乙"}]')
        self.assertEqual(mapping, {1: "甲", 2: "乙"})

    def test_fenced_array_with_prose(self):
        text = '下面是结果：\n```json\n[{"n": 1, "t": "甲"}]\n```\n完成'
        self.assertEqual(parse_vision_response(text), {1: "甲"})

    def test_mapping_form_and_empty_text(self):
        mapping = parse_vision_response('{"1": "甲", "2": ""}')
        self.assertEqual(mapping, {1: "甲", 2: ""})

    def test_invalid_returns_empty(self):
        self.assertEqual(parse_vision_response("not json"), {})
        self.assertEqual(parse_vision_response(""), {})


class ComposeSrtTest(unittest.TestCase):
    def test_compose(self):
        text = compose_srt(
            [VisionCue(1000, 2500, "第一行"), VisionCue(61_000, 62_000, "第二行")]
        )
        self.assertEqual(
            text,
            "1\n00:00:01,000 --> 00:00:02,500\n第一行\n\n"
            "2\n00:01:01,000 --> 00:01:02,000\n第二行\n",
        )

    def test_empty(self):
        self.assertEqual(compose_srt([]), "")


class TranslatorTest(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="aisubv2-vision-engine-")
        self.addCleanup(self._cleanup)

    def _cleanup(self):
        import shutil

        shutil.rmtree(self.tmpdir, True)

    def _cues(self, count):
        cues = []
        for index in range(count):
            path = os.path.join(self.tmpdir, f"frame_{index}.png")
            with open(path, "wb") as fh:
                fh.write(b"png")
            cues.append(RenderedCue(index * 1000, index * 1000 + 900, path))
        return cues

    def test_batches_and_maps_translations(self):
        provider = FakeProvider(lambda count, calls: full_json(count))
        translator = VisionSubtitleTranslator(provider)

        entries = translator.translate_cues(self._cues(VISION_BATCH_SIZE + 2))

        self.assertEqual(len(entries), VISION_BATCH_SIZE + 2)
        self.assertEqual(translator.result.requests, 2)
        self.assertEqual([cue.text for cue in entries[:2]], ["译1", "译2"])
        self.assertEqual(entries[-1].text, "译2")  # 第二批的本地序号
        self.assertEqual(translator.result.prompt_tokens, 20)
        self.assertEqual(translator.result.completion_tokens, 10)
        self.assertIn("共有 2 张字幕截图", provider.calls[1]["user"])
        # 时间轴来自渲染结果，模型只提供文本
        self.assertEqual((entries[0].start_ms, entries[0].end_ms), (0, 900))

    def test_empty_translation_is_dropped_without_retry(self):
        provider = FakeProvider(lambda count, calls: full_json(count, empty_ids=(2,)))
        translator = VisionSubtitleTranslator(provider)

        entries = translator.translate_cues(self._cues(2))

        self.assertEqual(len(entries), 1)
        self.assertEqual(translator.result.requests, 1)
        self.assertEqual(translator.result.empty, 1)
        self.assertEqual(translator.result.failed, 0)

    def test_missing_ids_are_retried_only_for_missing_images(self):
        def responder(count, calls):
            if calls == 1:
                return json.dumps([{"n": 1, "t": "译1"}], ensure_ascii=False)
            return full_json(count)

        provider = FakeProvider(responder)
        translator = VisionSubtitleTranslator(provider)

        entries = translator.translate_cues(self._cues(2))

        self.assertEqual([cue.text for cue in entries], ["译1", "译1"])
        self.assertEqual(translator.result.requests, 2)
        self.assertEqual(provider.calls[1]["count"], 1, "补发时只发送缺失的图片")

    def test_provider_failure_retries_then_marks_failed(self):
        def responder(count, calls):
            raise RuntimeError("vision endpoint down")

        provider = FakeProvider(responder)
        translator = VisionSubtitleTranslator(provider, max_retries=2)

        entries = translator.translate_cues(self._cues(2))

        self.assertEqual(entries, [])
        self.assertEqual(translator.result.requests, 3)
        self.assertEqual(translator.result.failed, 2)

    def test_missing_image_file_is_failed(self):
        cues = self._cues(1)
        os.remove(cues[0].image_path)
        provider = FakeProvider(lambda count, calls: full_json(count))
        translator = VisionSubtitleTranslator(provider)

        self.assertEqual(translator.translate_cues(cues), [])
        self.assertEqual(translator.result.failed, 1)
        self.assertEqual(translator.result.requests, 0)


class PromptTest(unittest.TestCase):
    def test_build_prompt(self):
        prompt = build_vision_prompt(6)
        self.assertIn("6 张", prompt)
        self.assertIn("图6", prompt)


if __name__ == "__main__":
    unittest.main()

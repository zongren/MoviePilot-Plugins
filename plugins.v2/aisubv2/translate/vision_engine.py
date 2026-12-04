"""视觉模型字幕识别引擎：把字幕截图交给多模态大模型，直接得到中文译文。

与 ``srt_engine`` 的文本翻译引擎互补：

* 输入是 ``subtitle_render.RenderedCue``（时间轴 + 图片路径），时间轴完全由
  渲染阶段决定，模型只负责"读图 + 翻译"；
* 多张图片可以按批发送（默认每批 6 张），响应按图片序号严格对应；
* 模型明确返回空文本表示"这张图里没有可读字幕"，对应字幕会被丢弃而不是重试；
* 缺序号时只对缺失的图片补发请求，仍失败则跳过该条并记录 warning。

只依赖标准库与 provider 的多模态接口，便于离线单测。
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence

from .ass_engine import format_timestamp
from .subtitle_render import RenderedCue

#: 每批发送的图片数：批量过大会增加模型串位风险，过小则请求数/成本偏高。
VISION_BATCH_SIZE = 6

VISION_SYSTEM_PROMPT = (
    "你是一名专业的字幕翻译。用户会按顺序给你若干张来自同一个视频的字幕画面截图，"
    "每张图里最多只有一条可见字幕（也可能是画面上的文字、招牌、歌词等）。请逐张完成：\n"
    "1. 读出图中的字幕文字（可能是任意语言），并翻译成自然、口语化的简体中文；\n"
    "2. 若图中文字本身已是简体中文，原样输出即可；\n"
    "3. 若图中没有任何可读文字（纯图形、特效、空白），该条的 t 必须返回空字符串；\n"
    "4. 严格按图片顺序一一对应：输出 JSON 数组，形如 [{\"n\":1,\"t\":\"译文\"}, ...]，"
    "n 是图片序号（从 1 开始），数组长度必须等于图片数量，禁止合并、拆分、增删或遗漏；\n"
    "5. 只输出 JSON 数组本身，不要输出 markdown 代码块、解释说明或任何多余文字。"
)


class VisionError(Exception):
    """视觉字幕识别失败。"""


@dataclass(frozen=True)
class VisionCue:
    """一条识别/翻译好的字幕。"""

    start_ms: int
    end_ms: int
    text: str


@dataclass
class VisionTranslationResult:
    """一次视觉字幕识别的统计信息。"""

    total: int = 0
    translated: int = 0
    empty: int = 0
    failed: int = 0
    requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    elapsed: float = 0.0


def build_vision_prompt(image_count: int) -> str:
    """构造每次请求的 user 文案。"""
    return (
        f"共有 {image_count} 张字幕截图，请按图片顺序（图1 到 图{image_count}）"
        "逐张识别并翻译，按图片序号返回 JSON 数组。"
    )


def _iter_objects(value: Any) -> Any:
    """递归遍历 JSON 结构，产出 dict 节点。"""
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from _iter_objects(nested)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_objects(item)


def _coerce_id(value: Any) -> Optional[int]:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and value.strip().lstrip("+-").isdigit():
        return int(value.strip())
    return None


def parse_vision_response(text: str) -> Dict[int, str]:
    """从模型响应中解析 ``{图片序号: 译文}``，空字符串表示"图中没有文字"。

    容忍 markdown 代码块、前后说明文字、``{"1": "..."}`` 映射写法；解析失败
    返回空字典（调用方会补发请求）。
    """
    if not text or not text.strip():
        return {}
    raw = text.strip()
    candidates: List[str] = [raw]
    fenced = re.findall(r"```[ \t]*(?:json|JSON)?[ \t]*\r?\n?(.*?)```", raw, re.DOTALL)
    candidates.extend(fenced)
    if "[" in raw and "]" in raw:
        candidates.append(raw[raw.find("["): raw.rfind("]") + 1])
    if "{" in raw and "}" in raw:
        candidates.append(raw[raw.find("{"): raw.rfind("}") + 1])

    mapping: Dict[int, str] = {}
    for candidate in candidates:
        try:
            payload = json.loads(candidate)
        except (TypeError, ValueError):
            continue
        for node in _iter_objects(payload):
            pairs: List[tuple] = []
            raw_id = None
            for key in ("n", "id", "index", "no", "number"):
                if key in node:
                    raw_id = node.get(key)
                    break
            if raw_id is not None:
                image_id = _coerce_id(raw_id)
                value = None
                for key in ("t", "text", "translation", "zh", "译文", "content"):
                    if key in node:
                        value = node.get(key)
                        break
                if image_id is not None and isinstance(value, str):
                    pairs.append((image_id, value))
            else:
                for key, value in node.items():
                    image_id = _coerce_id(key)
                    if image_id is not None and isinstance(value, str):
                        pairs.append((image_id, value))
            for image_id, value in pairs:
                if image_id not in mapping or (value and not mapping[image_id]):
                    mapping[image_id] = value
        if mapping:
            return mapping
    return mapping


def compose_srt(cues: Sequence[VisionCue]) -> str:
    """把识别结果序列化为 SRT 文本。"""
    blocks: List[str] = []
    for index, cue in enumerate(cues, start=1):
        blocks.append(
            f"{index}\n"
            f"{format_timestamp(cue.start_ms)} --> {format_timestamp(cue.end_ms)}\n"
            f"{cue.text}"
        )
    if not blocks:
        return ""
    return "\n\n".join(blocks) + "\n"


def _chunks(items: Sequence[Any], size: int) -> List[List[Any]]:
    size = max(1, int(size))
    return [list(items[start:start + size]) for start in range(0, len(items), size)]


class VisionSubtitleTranslator:
    """按批把字幕截图交给视觉模型，返回按时间轴排序的中文条目。"""

    def __init__(
        self,
        provider: Any,
        *,
        batch_size: int = VISION_BATCH_SIZE,
        max_retries: int = 3,
        logger: Any = None,
        interrupt_check: Any = None,
    ) -> None:
        self.provider = provider
        self.batch_size = max(1, int(batch_size or VISION_BATCH_SIZE))
        self.max_retries = max(1, int(max_retries or 1))
        self.logger = logger
        self.interrupt_check = interrupt_check
        self.result = VisionTranslationResult()

    # -- helpers -----------------------------------------------------------
    def _log(self, level: str, message: str) -> None:
        if self.logger is None:
            return
        handler = getattr(self.logger, level, None) or getattr(self.logger, "info", None)
        if handler is not None:
            handler(message)

    def _check_interrupt(self) -> None:
        if self.interrupt_check is not None:
            self.interrupt_check()

    def _account_usage(self) -> None:
        usage = getattr(self.provider, "last_usage", None)
        if usage is None:
            return
        self.result.prompt_tokens += int(getattr(usage, "prompt_tokens", 0) or 0)
        self.result.completion_tokens += int(getattr(usage, "completion_tokens", 0) or 0)

    @staticmethod
    def _read_image(path: str) -> Optional[bytes]:
        try:
            with open(path, "rb") as fh:
                return fh.read()
        except OSError:
            return None

    def _request(self, images: Sequence[bytes]) -> Dict[int, str]:
        self._check_interrupt()
        self.result.requests += 1
        try:
            text = self.provider.complete_images(
                VISION_SYSTEM_PROMPT, build_vision_prompt(len(images)), list(images)
            )
        except Exception as exc:  # noqa: BLE001 - 由调用方重试/降级
            self._log("warning", f"视觉模型请求失败（{len(images)} 张图片）：{exc}")
            return {}
        self._account_usage()
        return parse_vision_response(text or "")

    def translate_cues(self, cues: Sequence[RenderedCue]) -> List[VisionCue]:
        self.result = VisionTranslationResult(total=len(cues))
        started = time.time()
        try:
            payloads: List[Optional[bytes]] = [self._read_image(cue.image_path) for cue in cues]
            resolved: List[Optional[str]] = [None] * len(cues)
            pending = [index for index, payload in enumerate(payloads) if payload]
            for batch in _chunks(pending, self.batch_size):
                remaining = list(batch)
                for attempt in range(self.max_retries + 1):
                    if not remaining:
                        break
                    if attempt:
                        self._log("warning", f"补发视觉识别请求：{len(remaining)} 张图片")
                    batch_payloads = [payloads[index] for index in remaining]
                    mapping = self._request(batch_payloads)
                    still: List[int] = []
                    for offset, index in enumerate(remaining):
                        local_id = offset + 1
                        if local_id in mapping:
                            resolved[index] = str(mapping[local_id]).strip()
                        else:
                            still.append(index)
                    remaining = still
                if remaining:
                    self._log(
                        "warning",
                        f"有 {len(remaining)} 张字幕图片未能识别，已跳过",
                    )

            entries: List[VisionCue] = []
            empty = 0
            failed = 0
            for index, cue in enumerate(cues):
                text = resolved[index]
                if text is None:
                    failed += 1
                elif not text:
                    empty += 1
                else:
                    entries.append(VisionCue(cue.start_ms, cue.end_ms, text))
            self.result.translated = len(entries)
            self.result.empty = empty
            self.result.failed = failed
            entries.sort(key=lambda cue: (cue.start_ms, cue.end_ms))
            return entries
        finally:
            self.result.elapsed = time.time() - started


__all__ = [
    "VISION_BATCH_SIZE",
    "VISION_SYSTEM_PROMPT",
    "VisionCue",
    "VisionError",
    "VisionSubtitleTranslator",
    "VisionTranslationResult",
    "build_vision_prompt",
    "compose_srt",
    "parse_vision_response",
]

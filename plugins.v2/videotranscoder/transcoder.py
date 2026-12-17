"""转码任务队列、进度解析与 ffmpeg 进程管理。

任务持久化、通知、路径校验由插件层注入；本模块只关心队列状态机与执行流程，
便于在 MoviePilot 进程外做单元测试。

状态机：

    queued ──► running ──► completed
                 │  │
                 │  └──► failed
                 └─────► cancelled / failed（插件停止）

执行策略：

1. 首选方案（可能是 NVDEC + NVENC）；
2. NVDEC 失败时关闭硬件解码重试（仍可用 NVENC 编码）；
3. ``acceleration=auto`` 时 NVENC 编码失败则回退 CPU 编码。
"""

from __future__ import annotations

import copy
import logging
import os
import re
import shutil
import signal
import subprocess
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

try:  # 作为插件包导入
    from .config import (
        MAX_BATCH_JOBS,
        JobOptions,
        PluginConfig,
        build_output_path,
        ensure_directory,
        expand_video_sources,
        normalize_path_list,
        validate_source_path,
    )
    from .hardware import Capabilities, detect
    from .media import MediaInfo, format_duration, format_size, probe
    from .plan import PlanError, build_attempts, build_command, build_plan_preview
except ImportError:  # 单元测试直接以顶层模块导入
    from config import (  # type: ignore
        MAX_BATCH_JOBS,
        JobOptions,
        PluginConfig,
        build_output_path,
        ensure_directory,
        expand_video_sources,
        normalize_path_list,
        validate_source_path,
    )
    from hardware import Capabilities, detect  # type: ignore
    from media import MediaInfo, format_duration, format_size, probe  # type: ignore
    from plan import PlanError, build_attempts, build_command, build_plan_preview  # type: ignore


JOB_STATUS_TEXT = {
    "queued": "等待中",
    "running": "转码中",
    "completed": "已完成",
    "failed": "失败",
    "cancelled": "已取消",
}
FINISHED_STATUSES = {"completed", "failed", "cancelled"}
MAX_WORKERS = 4
PROGRESS_SAVE_INTERVAL = 2.0
PROGRESS_STALL_SECONDS = 1800.0
# ffmpeg 失败时保留的 stderr 行数：真实根因往往在前面，后面是 vf 线程等连锁报错
STDERR_MAX_LINES = 200
STDERR_ERROR_LINES = 6
STDERR_CONTEXT_LINES = 2
# 用于从 stderr 中挑选“根因”行的关键词（大小写不敏感）
FFMPEG_ERROR_PATTERN = re.compile(
    r"error|invalid|could not|not supported|unsupported|failed|no space|"
    r"permission denied|unable|does not support|unknown encoder|not implemented",
    re.IGNORECASE,
)


def _now() -> float:
    return time.time()


def _dedupe_text_lines(lines: Iterable[Any]) -> List[str]:
    """去掉空行与重复行，保持原顺序。"""
    result: List[str] = []
    seen: set = set()
    for line in lines:
        text = str(line or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def normalize_job_ids(job_ids: Any) -> List[str]:
    """把批量请求里的任务 ID 归一成去重、去空且保持顺序的列表。

    兼容列表/元组/集合以及逗号、换行分隔的字符串，避免前端或脚本传入形式不一致。
    """
    if job_ids is None:
        return []
    if isinstance(job_ids, str):
        raw: List[Any] = job_ids.replace("\r", "\n").replace("\n", ",").split(",")
    elif isinstance(job_ids, (list, tuple, set)):
        raw = list(job_ids)
    else:
        try:
            raw = list(job_ids)
        except TypeError:
            raw = [job_ids]
    result: List[str] = []
    seen: set = set()
    for item in raw:
        if item is None:
            continue
        text = str(item).strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def format_ffmpeg_error(stderr_lines: Iterable[Any], returncode: int) -> str:
    """把 ffmpeg 的 stderr 汇总成可诊断的错误文本。

    ffmpeg 的根因（例如字幕编码不被目标容器支持）通常出现在前面，后面跟着
    vf 线程的连锁报错；只截取最后几行会把根因挤掉，用户只能看到无意义的
    "Function not implemented"。这里按关键词优先保留错误行，并追加常见根因提示。
    """
    lines = _dedupe_text_lines(stderr_lines)
    matched = [line for line in lines if FFMPEG_ERROR_PATTERN.search(line)]
    if matched:
        selected = matched[-STDERR_ERROR_LINES:]
        # 补充最近几行上下文，便于看到最终失败点
        for line in lines[-STDERR_CONTEXT_LINES:]:
            if line not in selected:
                selected.append(line)
    else:
        selected = lines[-4:]
    text = " | ".join(selected) if selected else f"ffmpeg 退出码 {returncode}"

    hints: List[str] = []
    lowered = text.lower()
    if "subtitle" in lowered and ("not supported" in lowered or "not implemented" in lowered):
        hints.append("可能是字幕编码与目标容器不兼容（例如 MP4 的 mov_text 字幕复制到 MKV）")
    if "no space left" in lowered:
        hints.append("目标磁盘空间不足")
    if hints:
        text = text + "；" + "；".join(hints)
    return text


def _safe_text(value: Any, limit: int = 2000) -> str:
    text = str(value or "").strip()
    if len(text) > limit:
        return text[: limit - 1] + "…"
    return text


def parse_out_time(value: Any) -> Optional[float]:
    """解析 ffmpeg ``out_time`` / ``out_time_us`` / ``out_time_ms``。"""
    text = str(value or "").strip()
    if not text:
        return None
    if ":" in text:
        try:
            parts = text.split(":")
            if len(parts) != 3:
                return None
            hours, minutes, seconds = parts
            return int(hours) * 3600 + int(minutes) * 60 + float(seconds)
        except (TypeError, ValueError):
            return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    # ffmpeg 的 out_time_ms 实际也是微秒；out_time_us 明确为微秒
    return number / 1_000_000


def parse_speed(value: Any) -> Optional[float]:
    text = str(value or "").strip().lower().replace("x", "")
    if not text:
        return None
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def parse_number(value: Any) -> Optional[float]:
    """解析 ffmpeg progress 里的 fps / bitrate 等数值（允许带单位后缀）。"""
    text = str(value or "").strip()
    if not text:
        return None
    match = re.match(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0))
    except (TypeError, ValueError):
        return None


def _default_log() -> Any:
    return logging.getLogger("videotranscoder")


def expected_frame_count(
    media: MediaInfo, options: JobOptions
) -> Tuple[int, float]:
    """估算输出视频总帧数与帧率。

    ffmpeg 的 ``-progress`` 在拷贝字幕/字体附件时不会正常报告 ``out_time``：
    字幕流结束后 ``out_time`` 会停住，存在附件流时直接是 ``N/A``。此时用
    ``frame``（已处理的视频帧数）按总帧数估算进度，因此需要先算出总帧数。
    """
    fps = 0.0
    if media.video and media.video.fps:
        fps = float(media.video.fps)
    # 复制视频流时帧率保持不变；重新编码时以目标帧率为准
    if options.video_mode != "copy" and options.fps != "keep":
        target = options.target_fps
        if target:
            fps = float(target)
    duration = float(media.duration or 0.0)
    if duration <= 0 or fps <= 0:
        return 0, 0.0
    return int(round(duration * fps)), fps


class TranscodeManager:
    """转码任务管理器。"""

    def __init__(
        self,
        config_getter: Callable[[], PluginConfig],
        load_jobs: Callable[[], List[Dict[str, Any]]],
        save_jobs: Callable[[List[Dict[str, Any]]], None],
        notify: Optional[Callable[[str, str], None]] = None,
        log: Any = None,
        probe_func: Optional[Callable[..., Tuple[Optional[MediaInfo], str]]] = None,
        caps_func: Optional[Callable[..., Capabilities]] = None,
        verify_func: Optional[Callable[[str], Tuple[bool, str]]] = None,
    ) -> None:
        self._config_getter = config_getter
        self._load_jobs = load_jobs
        self._save_jobs = save_jobs
        self._notify_cb = notify
        self._log = log or _default_log()
        self._probe_func = probe_func or probe
        self._caps_func = caps_func or detect
        self._verify_func = verify_func

        self._lock = threading.RLock()
        self._persist_lock = threading.Lock()
        self._cv = threading.Condition(self._lock)
        self._jobs: List[Dict[str, Any]] = []
        self._cancel_events: Dict[str, threading.Event] = {}
        self._threads: List[threading.Thread] = []
        self._stop_event = threading.Event()
        self._running = False
        self._active = 0
        self._last_save = 0.0

        self._load_persisted_jobs()
        self._trim_history()

    # ------------------------------------------------------------------
    # 日志 / 通知
    # ------------------------------------------------------------------
    def _log_message(self, level: str, message: str) -> None:
        try:
            getattr(self._log, level)(message)
        except Exception:
            pass

    def _notify(self, title: str, text: str) -> None:
        if not self._notify_cb:
            return
        try:
            self._notify_cb(title, text)
        except Exception as err:
            self._log_message("warning", f"发送转码通知失败：{err}")

    # ------------------------------------------------------------------
    # 配置 / 持久化
    # ------------------------------------------------------------------
    def config(self) -> PluginConfig:
        try:
            return self._config_getter()
        except Exception:
            return PluginConfig()

    def _load_persisted_jobs(self) -> None:
        try:
            raw = self._load_jobs()
        except Exception as err:
            self._log_message("error", f"读取转码任务历史失败：{err}")
            raw = []
        if isinstance(raw, dict):
            raw = list(raw.values())
        if not isinstance(raw, list):
            raw = []
        jobs: List[Dict[str, Any]] = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("source"):
                continue
            job = copy.deepcopy(item)
            job.setdefault("id", uuid.uuid4().hex[:12])
            job.setdefault("status", "failed")
            job.setdefault("progress", 0)
            job.setdefault("created_at", _now())
            job.setdefault("warnings", [])
            job.setdefault("attempt_history", [])
            job.setdefault("options", {})
            if job.get("status") == "running":
                # 上次进程退出时没有机会收尾
                job["status"] = "failed"
                job["error"] = "MoviePilot 或插件重启导致任务中断，可重试"
                job["finished_at"] = job.get("finished_at") or _now()
            if job.get("status") not in JOB_STATUS_TEXT:
                job["status"] = "failed"
                job["error"] = job.get("error") or "任务状态无效"
            job["cancel_requested"] = False
            jobs.append(job)
        with self._lock:
            self._jobs = jobs

    def _persist(self, force: bool = False) -> None:
        with self._persist_lock:
            now = _now()
            with self._lock:
                if not force and now - self._last_save < PROGRESS_SAVE_INTERVAL:
                    return
                self._last_save = now
                snapshot = copy.deepcopy(self._jobs)
            try:
                self._save_jobs(snapshot)
            except Exception as err:
                self._log_message("warning", f"保存转码任务状态失败：{err}")

    def _trim_history(self) -> None:
        with self._lock:
            keep = self.config().keep_history
            if len(self._jobs) <= keep:
                return
            finished = [
                job for job in self._jobs
                if job.get("status") in FINISHED_STATUSES
            ]
            remove_count = len(self._jobs) - keep
            if remove_count <= 0:
                return
            finished.sort(key=lambda item: item.get("finished_at") or item.get("created_at") or 0)
            remove_ids = {job.get("id") for job in finished[:remove_count]}
            if remove_ids:
                self._jobs = [job for job in self._jobs if job.get("id") not in remove_ids]

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self._running

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            self._stop_event.clear()
            self._running = True
            self._threads = [
                threading.Thread(target=self._worker_loop, name=f"VideoTranscoder-{index + 1}", daemon=True)
                for index in range(MAX_WORKERS)
            ]
            for thread in self._threads:
                thread.start()
        self._log_message("info", "视频转码任务队列已启动")
        with self._cv:
            self._cv.notify_all()

    def stop(self) -> None:
        with self._lock:
            if not self._running:
                self._persist(force=True)
                return
            self._stop_event.set()
            for event in self._cancel_events.values():
                event.set()
            self._running = False
            with self._cv:
                self._cv.notify_all()
        for thread in list(self._threads):
            thread.join(timeout=8)
        with self._lock:
            for job in self._jobs:
                if job.get("status") == "running":
                    job["status"] = "cancelled"
                    job["error"] = "插件已停止，任务中断"
                    job["finished_at"] = _now()
                    job["cancel_requested"] = False
            self._threads = []
            self._active = 0
        self._persist(force=True)
        self._log_message("info", "视频转码任务队列已停止")

    # ------------------------------------------------------------------
    # 任务入队 / 查询
    # ------------------------------------------------------------------
    def add_jobs(self, paths: Any, options: Any = None) -> Dict[str, Any]:
        config = self.config()
        if not config.enabled:
            return {"success": False, "message": "插件尚未启用，请先在配置页启用插件"}
        path_list = normalize_path_list(paths)
        if not path_list:
            return {"success": False, "message": "请至少提供一个视频文件或文件夹路径"}

        base_options = config.default_options()
        job_options = JobOptions.from_dict(options or {}, fallback=base_options)
        errors = job_options.validate()
        if errors:
            return {"success": False, "message": "；".join(errors)}

        caps = self.capabilities()
        if not caps.ffmpeg_available:
            return {"success": False, "message": f"ffmpeg 不可用：{caps.ffmpeg_error or caps.ffmpeg_path}"}
        if not caps.ffprobe_available:
            return {"success": False, "message": "ffprobe 不可用，无法读取视频信息"}

        source_files, path_errors, truncated = expand_video_sources(
            path_list,
            config.effective_allowed_roots,
            limit=MAX_BATCH_JOBS,
            exclude_suffix=job_options.filename_suffix,
        )
        created: List[Dict[str, Any]] = []
        skipped: List[Dict[str, str]] = [
            {"path": item["path"], "message": item["message"]} for item in path_errors
        ]
        if truncated:
            skipped.append(
                {
                    "path": "",
                    "message": f"单次最多处理 {MAX_BATCH_JOBS} 个视频文件，超出部分未加入队列",
                }
            )
        if not source_files:
            return {
                "success": False,
                "created": [],
                "skipped": skipped,
                "message": "没有可加入的视频文件",
            }

        for path in source_files:
            error = validate_source_path(path, config.effective_allowed_roots)
            if error:
                skipped.append({"path": path, "message": error})
                continue
            with self._lock:
                duplicated = any(
                    job.get("source") == path and job.get("status") in {"queued", "running"}
                    for job in self._jobs
                )
            if duplicated:
                skipped.append({"path": path, "message": "该文件已在队列中"})
                continue
            media_info, probe_error = self._probe_func(config.effective_ffprobe, path)
            if not media_info:
                skipped.append({"path": path, "message": probe_error or "读取视频信息失败"})
                continue
            try:
                plans = build_attempts(media_info, job_options, config, caps)
            except PlanError as err:
                skipped.append({"path": path, "message": str(err)})
                continue
            with self._lock:
                reserved = [
                    job.get("dest") for job in self._jobs
                    if job.get("status") in {"queued", "running"} and job.get("dest")
                ]
            dest, path_error = build_output_path(path, job_options, config, reserved=reserved)
            if path_error or not dest:
                skipped.append({"path": path, "message": path_error or "无法生成输出路径"})
                continue
            directory = dest.parent
            ok, dir_error = ensure_directory(directory, config.effective_allowed_roots)
            if not ok:
                skipped.append({"path": path, "message": dir_error})
                continue

            primary = plans[0]
            job = {
                "id": uuid.uuid4().hex[:12],
                "source": path,
                "dest": str(dest),
                "status": "queued",
                "progress": 0.0,
                "created_at": _now(),
                "started_at": None,
                "finished_at": None,
                "elapsed": None,
                "duration": round(media_info.duration, 3),
                "duration_text": format_duration(media_info.duration),
                "source_size": media_info.size,
                "source_size_text": format_size(media_info.size),
                "output_size": None,
                "output_size_text": "",
                "speed": None,
                "fps": None,
                "bitrate": None,
                "eta_seconds": None,
                "container": job_options.container,
                "codec": job_options.codec,
                "codec_label": primary.codec_label,
                "video_mode": job_options.video_mode,
                "copy_video": primary.copy_video,
                "encoder": primary.encoder,
                "encoder_kind": primary.encoder_kind,
                "encoder_label": primary.encoder_label,
                "hw_decode": primary.hw_decode,
                "hw_decode_label": primary.hw_decode_label,
                "bit_depth": primary.bit_depth,
                "attempt": 0,
                "attempt_label": "",
                "attempt_history": [],
                "options": job_options.to_dict(),
                "plan": primary.to_dict(),
                "warnings": list(primary.warnings),
                "error": "",
                "fallback_used": bool(primary.fallback_reason),
                "source_removed": False,
                "cancel_requested": False,
            }
            if primary.fallback_reason:
                job["warnings"].append(primary.fallback_reason)
            with self._lock:
                # 双检：另一个请求可能刚加入同一文件
                if any(
                    item.get("source") == path and item.get("status") in {"queued", "running"}
                    for item in self._jobs
                ):
                    skipped.append({"path": path, "message": "该文件已在队列中"})
                    continue
                self._jobs.append(job)
            created.append(self._public_job(job))
            self._persist(force=True)

        self._trim_history()
        self._persist(force=True)
        if created:
            self.start()
            with self._cv:
                self._cv.notify_all()
        return {
            "success": bool(created),
            "created": created,
            "skipped": skipped,
            "message": (
                f"已加入 {len(created)} 个任务"
                + (f"，跳过 {len(skipped)} 个" if skipped else "")
                if created
                else "没有可加入的任务"
            ),
        }

    def probe_preview(self, paths: Any, options: Any = None) -> Dict[str, Any]:
        config = self.config()
        path_list = normalize_path_list(paths)
        if not path_list:
            return {"success": False, "message": "请提供至少一个视频文件或文件夹路径"}
        caps = self.capabilities()
        base_options = config.default_options()
        job_options = JobOptions.from_dict(options or {}, fallback=base_options)
        source_files, path_errors, truncated = expand_video_sources(
            path_list,
            config.effective_allowed_roots,
            limit=MAX_BATCH_JOBS,
            exclude_suffix=job_options.filename_suffix,
        )
        items: List[Dict[str, Any]] = [
            {"path": item["path"], "ok": False, "message": item["message"]}
            for item in path_errors
        ]
        for path in source_files:
            error = validate_source_path(path, config.effective_allowed_roots)
            if error:
                items.append({"path": path, "ok": False, "message": error})
                continue
            media_info, probe_error = self._probe_func(config.effective_ffprobe, path)
            if not media_info:
                items.append({"path": path, "ok": False, "message": probe_error})
                continue
            preview = build_plan_preview(media_info, job_options, config, caps)
            dest, path_error = build_output_path(path, job_options, config)
            items.append(
                {
                    "path": path,
                    "ok": True,
                    "media": media_info.to_dict(),
                    "plan": preview.get("plan"),
                    "attempts": preview.get("attempts", []),
                    "plan_error": "" if preview.get("success") else preview.get("message"),
                    "dest": str(dest) if dest else "",
                    "dest_error": path_error or "",
                }
            )
        return {
            "success": True,
            "items": items,
            "defaults": job_options.to_dict(),
            "total": len(source_files),
            "truncated": truncated,
            "message": (
                f"视频文件超过单次解析上限（{MAX_BATCH_JOBS} 个），仅显示前 {MAX_BATCH_JOBS} 个"
                if truncated
                else ""
            ),
        }

    def snapshot(self) -> Dict[str, Any]:
        config = self.config()
        with self._lock:
            jobs = [
                self._public_job(job)
                for job in sorted(
                    self._jobs,
                    key=lambda item: (item.get("created_at") or 0, item.get("id") or ""),
                    reverse=True,
                )
            ]
            summary = {"total": len(jobs)}
            for status in JOB_STATUS_TEXT:
                summary[status] = sum(1 for job in jobs if job.get("status") == status)
            return {
                "success": True,
                "jobs": jobs,
                "summary": summary,
                "active": self._active,
                "concurrency": config.effective_concurrency,
                "running": self._running,
                "enabled": config.enabled,
            }

    @staticmethod
    def _public_job(job: Dict[str, Any]) -> Dict[str, Any]:
        data = copy.deepcopy(job)
        status = data.get("status")
        data["status_text"] = JOB_STATUS_TEXT.get(status, status or "")
        progress = data.get("progress")
        try:
            data["progress"] = round(float(progress or 0), 1)
        except (TypeError, ValueError):
            data["progress"] = 0.0
        data["warnings"] = [str(item) for item in (data.get("warnings") or []) if str(item).strip()]
        data["attempt_history"] = [
            item for item in (data.get("attempt_history") or []) if isinstance(item, dict)
        ]
        return data

    def _cancel_queued_locked(self, job: Dict[str, Any], now: float) -> None:
        """把排队任务标记为已取消（调用方必须持有 ``self._lock``）。"""
        job["status"] = "cancelled"
        job["error"] = "用户取消"
        job["finished_at"] = now
        job["cancel_requested"] = False

    def _stop_running_locked(self, job: Dict[str, Any]) -> None:
        """请求停止运行中任务：置取消标记并唤醒其取消事件（调用方必须持有锁）。"""
        job["cancel_requested"] = True
        event = self._cancel_events.get(str(job.get("id") or ""))
        if event:
            event.set()

    def cancel(self, job_id: str) -> Dict[str, Any]:
        target = None
        stopping = False
        with self._lock:
            for job in self._jobs:
                if job.get("id") == job_id:
                    target = job
                    break
            if not target:
                return {"success": False, "message": "任务不存在"}
            status = target.get("status")
            if status == "queued":
                self._cancel_queued_locked(target, _now())
            elif status == "running":
                self._stop_running_locked(target)
                stopping = True
            else:
                return {"success": False, "message": "当前状态不可取消"}
        self._persist(force=True)
        if stopping:
            return {"success": True, "message": "正在停止转码进程"}
        with self._cv:
            self._cv.notify_all()
        return {"success": True, "message": "已取消"}

    @staticmethod
    def _batch_cancel_message(
        cancelled: int,
        stopping: int,
        skipped: int,
        not_found: int,
        ids: List[str],
    ) -> str:
        parts: List[str] = []
        if cancelled:
            parts.append(f"已取消 {cancelled} 个排队任务")
        if stopping:
            parts.append(f"正在停止 {stopping} 个运行中任务")
        if cancelled or stopping:
            if skipped:
                parts.append(f"跳过 {skipped} 个不可取消任务")
            if not_found:
                parts.append(f"{not_found} 个任务不存在")
            return "；".join(parts)
        if not ids:
            return "没有可取消的任务"
        if skipped and not_found:
            return f"所选任务均不可取消；{not_found} 个任务不存在"
        if skipped:
            return "所选任务均不可取消"
        return "所选任务不存在"

    def cancel_many(self, job_ids: Any) -> Dict[str, Any]:
        """批量取消任务：排队任务立即取消，运行中任务请求停止，其余跳过。"""
        ids = normalize_job_ids(job_ids)
        cancelled = 0
        stopping = 0
        skipped = 0
        not_found = 0
        with self._lock:
            by_id = {str(job.get("id") or ""): job for job in self._jobs}
            now = _now()
            for job_id in ids:
                target = by_id.get(job_id)
                if target is None:
                    not_found += 1
                    continue
                status = target.get("status")
                if status == "queued":
                    self._cancel_queued_locked(target, now)
                    cancelled += 1
                elif status == "running":
                    self._stop_running_locked(target)
                    stopping += 1
                else:
                    skipped += 1
            actionable = cancelled + stopping
        if actionable:
            self._persist(force=True)
            with self._cv:
                self._cv.notify_all()
        return {
            "success": actionable > 0,
            "cancelled": cancelled,
            "stopping": stopping,
            "skipped": skipped,
            "not_found": not_found,
            "message": self._batch_cancel_message(
                cancelled, stopping, skipped, not_found, ids
            ),
        }

    def cancel_all(self) -> Dict[str, Any]:
        """取消全部排队/运行中任务；已结束的任务记录保持不变。"""
        cancelled = 0
        stopping = 0
        with self._lock:
            now = _now()
            for job in self._jobs:
                status = job.get("status")
                if status == "queued":
                    self._cancel_queued_locked(job, now)
                    cancelled += 1
                elif status == "running":
                    self._stop_running_locked(job)
                    stopping += 1
            actionable = cancelled + stopping
        if actionable:
            self._persist(force=True)
            with self._cv:
                self._cv.notify_all()
        if not actionable:
            return {
                "success": False,
                "message": "没有可取消的任务",
                "cancelled": 0,
                "stopping": 0,
                "skipped": 0,
                "not_found": 0,
            }
        return {
            "success": True,
            "cancelled": cancelled,
            "stopping": stopping,
            "skipped": 0,
            "not_found": 0,
            "message": self._batch_cancel_message(cancelled, stopping, 0, 0, []),
        }

    @staticmethod
    def _batch_remove_message(
        removed: int, skipped: int, not_found: int
    ) -> str:
        parts: List[str] = []
        if removed:
            parts.append(f"已移除 {removed} 条任务记录")
        if skipped:
            parts.append(f"跳过 {skipped} 个运行中任务")
        if not_found:
            parts.append(f"{not_found} 个任务不存在")
        if removed:
            return "；".join(parts)
        if skipped:
            message = "所选任务正在运行，请先取消后再删除"
            if not_found:
                message += f"；另有 {not_found} 个任务不存在"
            return message
        if not_found:
            return "所选任务不存在"
        return "没有可移除的任务记录"

    def remove_many(self, job_ids: Any) -> Dict[str, Any]:
        """批量移除任务记录：运行中任务跳过，排队与已结束记录直接移除。"""
        ids = normalize_job_ids(job_ids)
        removed = 0
        skipped = 0
        not_found = 0
        with self._lock:
            by_id = {str(job.get("id") or ""): job for job in self._jobs}
            remove_ids: set = set()
            for job_id in ids:
                target = by_id.get(job_id)
                if target is None:
                    not_found += 1
                    continue
                if target.get("status") == "running":
                    skipped += 1
                    continue
                remove_ids.add(job_id)
            if remove_ids:
                before = len(self._jobs)
                self._jobs = [
                    job for job in self._jobs if str(job.get("id") or "") not in remove_ids
                ]
                removed = before - len(self._jobs)
        if removed:
            self._persist(force=True)
        return {
            "success": removed > 0,
            "removed": removed,
            "skipped": skipped,
            "not_found": not_found,
            "message": self._batch_remove_message(removed, skipped, not_found),
        }

    def remove_all(self) -> Dict[str, Any]:
        """移除全部非运行中任务记录；运行中任务保留并跳过。"""
        with self._lock:
            before = len(self._jobs)
            kept = [job for job in self._jobs if job.get("status") == "running"]
            removed = before - len(kept)
            skipped = len(kept)
            if removed:
                self._jobs = kept
        if removed:
            self._persist(force=True)
            message = f"已移除 {removed} 条任务记录"
            if skipped:
                message += f"；跳过 {skipped} 个运行中任务"
            return {
                "success": True,
                "removed": removed,
                "skipped": skipped,
                "not_found": 0,
                "message": message,
            }
        if skipped:
            return {
                "success": False,
                "removed": 0,
                "skipped": skipped,
                "not_found": 0,
                "message": f"仅剩运行中的任务，请先取消后再删除（{skipped} 个）",
            }
        return {
            "success": False,
            "removed": 0,
            "skipped": 0,
            "not_found": 0,
            "message": "没有可移除的任务记录",
        }

    def retry(self, job_id: str) -> Dict[str, Any]:
        config = self.config()
        if not config.enabled:
            return {"success": False, "message": "插件尚未启用，请先在配置页启用插件"}
        with self._lock:
            target = next((job for job in self._jobs if job.get("id") == job_id), None)
            if not target:
                return {"success": False, "message": "任务不存在"}
            if target.get("status") in {"queued", "running"}:
                return {"success": False, "message": "任务正在队列或执行中"}
            error = validate_source_path(str(target.get("source") or ""), config.effective_allowed_roots)
            if error:
                return {"success": False, "message": error}
            target.update(
                {
                    "status": "queued",
                    "progress": 0.0,
                    "started_at": None,
                    "finished_at": None,
                    "elapsed": None,
                    "speed": None,
                    "fps": None,
                    "bitrate": None,
                    "eta_seconds": None,
                    "output_size": None,
                    "output_size_text": "",
                    "attempt": 0,
                    "attempt_label": "",
                    "attempt_history": [],
                    "error": "",
                    "fallback_used": False,
                    "source_removed": False,
                    "cancel_requested": False,
                }
            )
        self._persist(force=True)
        self.start()
        with self._cv:
            self._cv.notify_all()
        return {"success": True, "message": "已重新加入队列"}

    def remove(self, job_id: str) -> Dict[str, Any]:
        with self._lock:
            target = next((job for job in self._jobs if job.get("id") == job_id), None)
            if not target:
                return {"success": False, "message": "任务不存在"}
            if target.get("status") == "running":
                return {"success": False, "message": "任务正在执行，请先取消"}
            self._jobs = [job for job in self._jobs if job.get("id") != job_id]
        self._persist(force=True)
        return {"success": True, "message": "已移除任务记录"}

    def clear_finished(self) -> Dict[str, Any]:
        with self._lock:
            before = len(self._jobs)
            self._jobs = [job for job in self._jobs if job.get("status") not in FINISHED_STATUSES]
            removed = before - len(self._jobs)
        self._persist(force=True)
        return {"success": True, "removed": removed, "message": f"已清理 {removed} 条历史记录"}

    def capabilities(self, force: bool = False) -> Capabilities:
        config = self.config()
        try:
            caps = self._caps_func(
                config.effective_ffmpeg,
                config.effective_ffprobe,
                force=force,
                log=self._log,
            )
        except TypeError:
            # 兼容注入的简化测试函数
            caps = self._caps_func(config.effective_ffmpeg, config.effective_ffprobe, force=force)
        return caps

    def capabilities_dict(self, force: bool = False) -> Dict[str, Any]:
        caps = self.capabilities(force=force)
        config = self.config()
        return {
            "success": True,
            "capabilities": caps.to_dict(),
            "defaults": config.default_options().to_dict(),
            "concurrency": config.effective_concurrency,
            "allowed_roots": config.effective_allowed_roots,
            "enabled": config.enabled,
        }

    # ------------------------------------------------------------------
    # 工作线程
    # ------------------------------------------------------------------
    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            with self._cv:
                while not self._stop_event.is_set() and not self._has_queued_locked():
                    self._cv.wait(timeout=1.0)
                if self._stop_event.is_set():
                    return
                concurrency = self.config().effective_concurrency
                while not self._stop_event.is_set() and self._active >= concurrency:
                    self._cv.wait(timeout=1.0)
                if self._stop_event.is_set():
                    return
                job = self._next_queued_locked()
                if not job:
                    continue
                self._active += 1
                job["status"] = "running"
                job["started_at"] = _now()
                job["progress"] = 0.0
                job["attempt"] = 0
                job["cancel_requested"] = False
                self._cancel_events[job["id"]] = threading.Event()
                cancel_event = self._cancel_events[job["id"]]
            self._persist(force=True)
            try:
                self._process_job(job, cancel_event)
            except Exception as err:  # pragma: no cover - 防御性兜底
                self._log_message("error", f"转码任务执行异常：{err}")
                self._finalize(job, "failed", f"任务执行异常：{err}")
            finally:
                with self._cv:
                    self._active = max(0, self._active - 1)
                    self._cancel_events.pop(job.get("id"), None)
                    self._cv.notify_all()
                self._persist(force=True)

    def _has_queued_locked(self) -> bool:
        return any(job.get("status") == "queued" for job in self._jobs)

    def _next_queued_locked(self) -> Optional[Dict[str, Any]]:
        queued = [job for job in self._jobs if job.get("status") == "queued"]
        if not queued:
            return None
        queued.sort(key=lambda item: (item.get("created_at") or 0, item.get("id") or ""))
        return queued[0]

    # ------------------------------------------------------------------
    # 单个任务执行
    # ------------------------------------------------------------------
    def _process_job(self, job: Dict[str, Any], cancel_event: threading.Event) -> None:
        config = self.config()
        job_id = str(job.get("id") or "")
        source = str(job.get("source") or "")
        self._log_message("info", f"开始处理转码任务 {job_id}：{source}")

        if cancel_event.is_set():
            self._finalize(job, "cancelled", "用户取消")
            return
        path_error = validate_source_path(source, config.effective_allowed_roots)
        if path_error:
            self._finalize(job, "failed", path_error)
            return

        media_info, probe_error = self._probe_func(config.effective_ffprobe, source)
        if not media_info:
            self._finalize(job, "failed", probe_error or "读取视频信息失败")
            return
        if cancel_event.is_set() or self._stop_event.is_set():
            self._finalize(job, "cancelled", "用户取消" if cancel_event.is_set() else "插件已停止")
            return

        with self._lock:
            job["duration"] = round(media_info.duration, 3)
            job["duration_text"] = format_duration(media_info.duration)
            job["source_size"] = media_info.size
            job["source_size_text"] = format_size(media_info.size)

        options = JobOptions.from_dict(job.get("options") or {}, fallback=config.default_options())
        errors = options.validate()
        if errors:
            self._finalize(job, "failed", "；".join(errors))
            return
        # ffmpeg 拷贝字幕/附件时 out_time 不可靠，预计算总帧数以便按帧估算进度
        expected_frames, frame_fps = expected_frame_count(media_info, options)
        caps = self.capabilities()
        try:
            attempts = build_attempts(media_info, options, config, caps)
        except PlanError as err:
            self._finalize(job, "failed", str(err))
            return

        # 输出目录与目标文件
        with self._lock:
            reserved = [
                item.get("dest")
                for item in self._jobs
                if item is not job and item.get("status") in {"queued", "running"} and item.get("dest")
            ]
        dest, dest_error = build_output_path(source, options, config, reserved=reserved)
        if dest_error or not dest:
            self._finalize(job, "failed", dest_error or "无法生成输出路径")
            return
        ok, dir_error = ensure_directory(dest.parent, config.effective_allowed_roots)
        if not ok:
            self._finalize(job, "failed", dir_error)
            return
        with self._lock:
            job["dest"] = str(dest)

        try:
            free_space = shutil.disk_usage(str(dest.parent)).free
        except OSError:
            free_space = 0
        if free_space and free_space < 512 * 1024 * 1024:
            self._finalize(job, "failed", f"输出目录剩余空间不足（{format_size(free_space)}），已停止")
            return
        if free_space and free_space < 2 * 1024 * 1024 * 1024:
            with self._lock:
                job["warnings"].append(f"输出目录剩余空间较少（{format_size(free_space)}）")

        attempt_history: List[Dict[str, Any]] = []
        last_error = ""
        for index, plan in enumerate(attempts):
            if cancel_event.is_set() or self._stop_event.is_set():
                self._finalize(job, "cancelled", "用户取消" if cancel_event.is_set() else "插件已停止")
                return
            with self._lock:
                job["attempt"] = index + 1
                job["attempt_label"] = plan.attempt_label
                job["plan"] = plan.to_dict()
                job["codec_label"] = plan.codec_label
                job["video_mode"] = plan.video_mode
                job["copy_video"] = plan.copy_video
                job["encoder"] = plan.encoder
                job["encoder_kind"] = plan.encoder_kind
                job["encoder_label"] = plan.encoder_label
                job["hw_decode"] = plan.hw_decode
                job["hw_decode_label"] = plan.hw_decode_label
                job["bit_depth"] = plan.bit_depth
                job["fallback_used"] = bool(
                    index > 0 or job.get("fallback_used") or plan.fallback_reason
                )
                job["warnings"] = list(dict.fromkeys(
                    list(job.get("warnings") or []) + list(plan.warnings)
                ))
            self._persist(force=True)

            temp_path = dest.with_name(f".{dest.name}.{job_id}.part")
            try:
                command = build_command(plan, media_info, options, config, str(temp_path))
            except Exception as err:
                last_error = f"构建 ffmpeg 命令失败：{err}"
                attempt_history.append(
                    {"attempt": index + 1, "label": plan.attempt_label, "encoder": plan.encoder, "error": last_error}
                )
                continue
            self._log_message(
                "info",
                f"转码任务 {job_id} 第 {index + 1} 次尝试：{plan.encoder_label}"
                f"（硬件解码={'是' if plan.hw_decode else '否'}），输出：{dest}",
            )
            started = _now()
            ok, error, stats = self._run_ffmpeg(
                command,
                job,
                media_info.duration,
                cancel_event,
                expected_frames=expected_frames,
                frame_fps=frame_fps,
            )
            elapsed = max(0.0, _now() - started)
            if cancel_event.is_set():
                self._cleanup_temp(temp_path)
                self._finalize(job, "cancelled", "用户取消")
                return
            if ok:
                verify_ok, verify_error = self._verify_output(str(temp_path), config.effective_ffprobe)
                if not verify_ok:
                    ok = False
                    error = f"输出校验失败：{verify_error}"

            if ok:
                # 防止并发任务抢占同一目标文件；原地替换时目标就是源文件，无需改名
                final_dest = dest
                inplace_replace = os.path.realpath(str(final_dest)) == os.path.realpath(source)
                if not inplace_replace and final_dest.exists() and not options.overwrite_existing:
                    new_dest, new_error = build_output_path(
                        source, options, config, reserved=[]
                    )
                    if new_error or not new_dest:
                        self._cleanup_temp(temp_path)
                        self._finalize(job, "failed", new_error or "无法生成输出路径")
                        return
                    final_dest = new_dest
                try:
                    os.replace(str(temp_path), str(final_dest))
                except OSError as err:
                    self._cleanup_temp(temp_path)
                    self._finalize(job, "failed", f"写入输出文件失败：{err}")
                    return

                try:
                    output_size = os.path.getsize(str(final_dest))
                except OSError:
                    output_size = 0
                removed = False
                remove_warning = ""
                if options.remove_source:
                    try:
                        if os.path.realpath(source) != os.path.realpath(str(final_dest)):
                            os.remove(source)
                            removed = True
                    except OSError as err:
                        remove_warning = f"删除源文件失败：{err}"
                with self._lock:
                    job["dest"] = str(final_dest)
                    job["output_size"] = output_size
                    job["output_size_text"] = format_size(output_size)
                    job["elapsed"] = round(elapsed, 1)
                    job["source_removed"] = removed
                    if remove_warning:
                        job["warnings"].append(remove_warning)
                    if index > 0:
                        job["warnings"].append(f"已通过第 {index + 1} 次尝试成功（{plan.attempt_label}）")
                self._finalize(job, "completed", "")
                return

            last_error = _safe_text(error or "ffmpeg 执行失败")
            self._cleanup_temp(temp_path)
            attempt_history.append(
                {
                    "attempt": index + 1,
                    "label": plan.attempt_label,
                    "encoder": plan.encoder,
                    "error": last_error,
                }
            )
            with self._lock:
                job["attempt_history"] = list(attempt_history)
            if index + 1 < len(attempts):
                note = f"第 {index + 1} 次尝试（{plan.attempt_label}）失败，将自动重试：{last_error}"
                self._log_message("warning", f"转码任务 {job_id} {note}")
                with self._lock:
                    job["warnings"].append(note)
                self._persist(force=True)

        with self._lock:
            job["attempt_history"] = list(attempt_history)
        self._finalize(job, "failed", last_error or "转码失败")

    def _cleanup_temp(self, path: Path) -> None:
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass

    def _finalize(self, job: Dict[str, Any], status: str, error: str = "") -> None:
        with self._lock:
            job["status"] = status
            job["finished_at"] = _now()
            job["cancel_requested"] = False
            if error:
                job["error"] = _safe_text(error)
            if status == "completed":
                job["progress"] = 100.0
                job["eta_seconds"] = 0
        self._trim_history()
        self._persist(force=True)
        self._send_final_notification(job, status)

    def _send_final_notification(self, job: Dict[str, Any], status: str) -> None:
        name = os.path.basename(str(job.get("source") or ""))
        if status == "completed":
            size_text = job.get("output_size_text") or format_size(job.get("output_size"))
            lines = [
                f"文件：{name}",
                f"输出：{job.get('dest') or '-'}",
                f"编码：{job.get('encoder_label') or job.get('encoder') or '-'}",
                f"大小：{job.get('source_size_text') or '-'} → {size_text}",
                f"耗时：{int(float(job.get('elapsed') or 0))} 秒",
            ]
            if job.get("fallback_used"):
                lines.append("说明：已使用回退方案（详见任务警告）")
            self._notify("【视频转码】完成", "\n".join(lines))
        elif status == "failed":
            lines = [
                f"文件：{name}",
                f"错误：{job.get('error') or '未知错误'}",
            ]
            history = job.get("attempt_history") or []
            if history:
                lines.append("尝试：" + "；".join(
                    f"{item.get('attempt')}. {item.get('label')} {item.get('error')}"
                    for item in history[-3:]
                ))
            self._notify("【视频转码】失败", "\n".join(lines))

    # ------------------------------------------------------------------
    # 进程执行与进度
    # ------------------------------------------------------------------
    def _run_ffmpeg(
        self,
        command: List[str],
        job: Dict[str, Any],
        duration: float,
        cancel_event: threading.Event,
        *,
        expected_frames: int = 0,
        frame_fps: float = 0.0,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
                bufsize=1,
                start_new_session=True,
            )
        except FileNotFoundError:
            return False, f"未找到 ffmpeg：{command[0]}", {}
        except OSError as err:
            return False, f"启动 ffmpeg 失败：{err}", {}

        stderr_lines: deque = deque(maxlen=STDERR_MAX_LINES)
        stats: Dict[str, Any] = {}

        def read_stderr() -> None:
            try:
                for line in process.stderr:  # type: ignore[union-attr]
                    text = line.rstrip()
                    if text:
                        stderr_lines.append(text)
            except Exception:
                pass

        stderr_thread = threading.Thread(target=read_stderr, daemon=True)
        stderr_thread.start()

        last_output_at = _now()
        progress_state: Dict[str, str] = {}
        try:
            while True:
                if cancel_event.is_set():
                    self._terminate_process(process)
                    return False, "已取消", stats
                line = process.stdout.readline() if process.stdout else ""
                if line:
                    self._handle_progress_line(
                        job,
                        line,
                        duration,
                        progress_state,
                        expected_frames=expected_frames,
                        frame_fps=frame_fps,
                    )
                    last_output_at = _now()
                    if progress_state.get("progress") in {"continue", "end"}:
                        self._persist()
                        progress_state.clear()
                    continue
                if process.poll() is not None:
                    break
                if _now() - last_output_at > PROGRESS_STALL_SECONDS:
                    self._terminate_process(process)
                    return False, "长时间没有转码进度输出，已终止进程", stats
                time.sleep(0.1)
            returncode = process.wait()
        finally:
            stderr_thread.join(timeout=2)
            if process.poll() is None:  # pragma: no cover - 防御性
                self._terminate_process(process)

        error_text = ""
        if returncode != 0:
            error_text = _safe_text(format_ffmpeg_error(list(stderr_lines), returncode))
        return returncode == 0, error_text, stats

    @staticmethod
    def _terminate_process(process: subprocess.Popen) -> None:
        try:
            if process.poll() is not None:
                return
            try:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)
            except (AttributeError, ProcessLookupError, PermissionError, OSError):
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                except (AttributeError, ProcessLookupError, PermissionError, OSError):
                    process.kill()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    pass
        except Exception:
            pass

    def _handle_progress_line(
        self,
        job: Dict[str, Any],
        line: str,
        duration: float,
        state: Dict[str, str],
        *,
        expected_frames: int = 0,
        frame_fps: float = 0.0,
    ) -> None:
        text = (line or "").strip()
        if not text or "=" not in text:
            return
        key, value = text.split("=", 1)
        state[key.strip()] = value.strip()
        if key.strip() != "progress":
            return
        out_time = parse_out_time(state.get("out_time"))
        if out_time is None:
            out_time = parse_out_time(state.get("out_time_us") or state.get("out_time_ms"))
        frame = parse_number(state.get("frame"))

        # ffmpeg 在拷贝字幕/字体附件时 out_time 会停住或变成 N/A（字幕结束后
        # 不再前移、附件流没有时间戳），此时改用已处理的视频帧数估算进度。
        time_progress: Optional[float] = None
        if duration and duration > 0 and out_time is not None:
            time_progress = out_time / duration * 100
        frame_progress: Optional[float] = None
        if expected_frames > 0 and frame is not None and frame > 0:
            frame_progress = frame / expected_frames * 100
        candidates = [item for item in (time_progress, frame_progress) if item is not None]
        progress = max(0.0, min(99.9, max(candidates))) if candidates else 0.0

        # 以帧数换算出的已处理时长通常比停住的 out_time 更接近真实进度
        processed = out_time or 0.0
        if frame_fps > 0 and frame is not None and frame > 0:
            processed = max(processed, frame / frame_fps)
        speed: Optional[float] = None
        started_at = job.get("started_at")
        if processed > 0 and started_at:
            elapsed = _now() - float(started_at)
            if elapsed > 0:
                speed = processed / elapsed
        if speed is None:
            speed = parse_speed(state.get("speed"))
        fps = parse_number(state.get("fps"))
        bitrate = parse_number(state.get("bitrate"))
        eta = None
        if speed and duration and duration > 0 and processed > 0 and speed > 0:
            eta = int(max(0.0, duration - processed) / speed)
        with self._lock:
            job["progress"] = round(progress, 1)
            job["speed"] = speed
            job["fps"] = fps
            job["bitrate"] = bitrate
            job["eta_seconds"] = eta
            job["out_time"] = round(processed, 2) if processed > 0 else job.get("out_time")
        self._persist()

    # ------------------------------------------------------------------
    # 输出校验
    # ------------------------------------------------------------------
    def _verify_output(self, path: str, ffprobe_path: str) -> Tuple[bool, str]:
        if self._verify_func:
            try:
                return self._verify_func(path)
            except Exception as err:
                return False, str(err)
        target = Path(path)
        try:
            if not target.is_file():
                return False, "输出文件不存在"
            if target.stat().st_size <= 0:
                return False, "输出文件为空"
        except OSError as err:
            return False, f"无法读取输出文件：{err}"
        command = [
            ffprobe_path or "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,width,height",
            "-of",
            "json",
            str(target),
        ]
        try:
            result = subprocess.run(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=20,
                text=True,
                errors="replace",
            )
        except (OSError, subprocess.TimeoutExpired) as err:
            return False, f"校验输出失败：{err}"
        if result.returncode != 0:
            return False, _safe_text(result.stderr or "ffprobe 校验失败", 300)
        try:
            import json

            payload = json.loads(result.stdout or "{}")
            streams = payload.get("streams") or []
            if not streams:
                return False, "输出文件没有视频流"
        except Exception:
            return False, "输出文件校验结果无法解析"
        return True, ""

"""NVIDIA / FFmpeg 能力探测。

插件运行环境与用户环境差异很大：MoviePilot 容器是否透传了 GPU、容器内的 ffmpeg
是否编译了 NVENC/NVDEC、显卡代数是否支持目标编码，任何一层不满足都会让硬件编码
失败。因此这里不只看 ``ffmpeg -encoders``，而是对每个 NVENC 编码器做一次极小的
真实测试编码，以运行结果为准。
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

CPU_ENCODER_CANDIDATES = {
    "h264": ("libx264",),
    "hevc": ("libx265",),
    "av1": ("libsvtav1", "libaom-av1"),
    "vp9": ("libvpx-vp9",),
}
NVENC_ENCODER_NAMES = {
    "h264": "h264_nvenc",
    "hevc": "hevc_nvenc",
    "av1": "av1_nvenc",
}
RELEVANT_FILTERS = ("scale", "fps", "zscale", "tonemap", "format", "hwupload", "hwdownload")
TEST_ENCODE_SIZE = "256x256"
TEST_ENCODE_FRAMES = "3"


# ---------------------------------------------------------------------------
# 输出解析（独立函数便于单元测试）
# ---------------------------------------------------------------------------

def parse_ffmpeg_version(text: str) -> str:
    match = re.search(r"ffmpeg version (\S+)", text or "")
    if match:
        return match.group(1)
    first = (text or "").strip().splitlines()
    return first[0][:120] if first else ""


def parse_ffprobe_version(text: str) -> str:
    match = re.search(r"ffprobe version (\S+)", text or "")
    if match:
        return match.group(1)
    first = (text or "").strip().splitlines()
    return first[0][:120] if first else ""


def parse_encoders(text: str) -> Set[str]:
    names: Set[str] = set()
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 2 and re.fullmatch(r"[VAS][.A-Z]{5}", parts[0]):
            names.add(parts[1])
    return names


def parse_hwaccels(text: str) -> Set[str]:
    names: Set[str] = set()
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.lower().startswith("hardware acceleration"):
            continue
        if re.fullmatch(r"[A-Za-z0-9_]+", stripped):
            names.add(stripped)
    return names


def parse_filters(text: str) -> Set[str]:
    names: Set[str] = set()
    for line in (text or "").splitlines():
        parts = line.split()
        if len(parts) >= 3 and "->" in parts[2]:
            names.add(parts[1])
    return names


def _short_error(text: str, limit: int = 240) -> str:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    message = lines[-1]
    if len(message) > limit:
        message = message[: limit - 1] + "…"
    return message


def explain_nvenc_error(message: str, encoder: str = "") -> str:
    """把常见 NVENC 报错翻译成可操作的中文提示。"""
    text = (message or "").lower()
    if any(token in text for token in ("libcuda", "libnvidia-encode", "cannot load", "cuda driver", "cuda_error")):
        return (
            "容器内缺少可用的 NVIDIA 驱动库（libcuda / libnvidia-encode），"
            "请检查 --gpus all 与 NVIDIA_DRIVER_CAPABILITIES=compute,video,utility"
        )
    if any(token in text for token in ("no capable devices", "no cuda-capable", "cuda-capable device")):
        if encoder == "av1_nvenc":
            return "显卡不支持 AV1 硬件编码（需要 Ada/RTX 40 系或更新显卡）"
        return "未找到支持该编码的 NVENC 设备（显卡不支持该编码，或 GPU 未正确透传）"
    if "10 bit" in text or "10-bit" in text or "p010" in text:
        return "当前显卡不支持该编码的 10-bit NVENC 模式"
    if any(token in text for token in ("openencodesessionex", "open encode session", "session")):
        return "NVENC 会话创建失败（显卡不支持该编码，或并发会话数已达上限）"
    if any(token in text for token in ("not supported", "unsupported", "not implemented")):
        return "当前显卡/驱动不支持该编码参数（例如 10-bit 或 AV1）"
    if "unknown encoder" in text:
        return "当前 ffmpeg 构建不包含该编码器"
    if "permission denied" in text:
        return "权限不足，无法访问 GPU 设备"
    return message or "NVENC 测试编码失败"


def gpu_family_hints(gpus: List[Dict[str, str]]) -> List[str]:
    """根据显卡型号给出编码能力提示；最终以真实测试编码结果为准。"""
    names = " ".join(str(item.get("name") or "") for item in gpus)
    if not names.strip():
        return []
    hints: List[str] = []
    if re.search(r"GTX\s*10\d0|GTX\s*1050|GTX\s*1060|GTX\s*1070|GTX\s*1080|P4\b|P40\b|P100\b|P2000|P4000|P5000|P6000|Quadro\s+P", names, re.I):
        hints.append(
            "Pascal 架构：通常支持 H.264 与 HEVC 8/10-bit NVENC；AV1、VP9 硬件编码不可用；"
            "AV1 解码不可用（以真实测试编码结果为准）。"
        )
    elif re.search(r"RTX\s*20\d0|GTX\s*16\d0|T4\b|Quadro\s+T", names, re.I):
        hints.append(
            "Turing 架构：通常支持 H.264/HEVC（含 10-bit）NVENC；不支持 AV1 硬件编码/解码。"
        )
    elif re.search(r"RTX\s*30\d0|A100|A40|A10G|A2\b|A16\b|RTX\s*A\d", names, re.I):
        hints.append(
            "Ampere 架构：通常支持 H.264/HEVC（含 10-bit）NVENC 与 AV1 解码；不支持 AV1 硬件编码。"
        )
    elif re.search(r"RTX\s*40\d0|RTX\s*50\d0|L4\b|L40|L20|B\d{2,4}\b", names, re.I):
        hints.append(
            "Ada/Blackwell 架构：通常支持 H.264/HEVC/AV1（含 10-bit）NVENC 与 AV1 解码。"
        )
    hints.append("显卡代数提示仅供参考，插件会以真实测试编码结果决定是否使用 NVENC。")
    return hints


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------

@dataclass
class EncoderSupport:
    name: str
    available: bool = False
    reason: str = ""
    ten_bit: bool = False
    ten_bit_reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "available": self.available,
            "reason": self.reason,
            "ten_bit": self.ten_bit,
            "ten_bit_reason": self.ten_bit_reason,
        }


@dataclass
class Capabilities:
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    ffmpeg_available: bool = False
    ffmpeg_version: str = ""
    ffmpeg_error: str = ""
    ffprobe_available: bool = False
    ffprobe_version: str = ""
    encoders: Set[str] = field(default_factory=set)
    hwaccels: Set[str] = field(default_factory=set)
    filters: Set[str] = field(default_factory=set)
    gpus: List[Dict[str, str]] = field(default_factory=list)
    nvidia_smi_available: bool = False
    nvidia_smi_error: str = ""
    gpu_devices_present: bool = False
    nvenc: Dict[str, EncoderSupport] = field(default_factory=dict)
    cpu: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    detected_at: float = 0.0
    elapsed_ms: int = 0

    # 便捷判断 -----------------------------------------------------------
    @property
    def gpu_visible(self) -> bool:
        return bool(self.gpus) or self.gpu_devices_present

    def nvenc_available(self, codec: str, need_10bit: bool = False) -> bool:
        support = self.nvenc.get(codec)
        if not support or not support.available:
            return False
        return bool(support.ten_bit) if need_10bit else True

    def nvenc_reason(self, codec: str, need_10bit: bool = False) -> str:
        support = self.nvenc.get(codec)
        if not support:
            return f"{codec} 没有对应的 NVENC 编码器"
        if not support.available:
            return support.reason or f"{support.name} 不可用"
        if need_10bit and not support.ten_bit:
            return support.ten_bit_reason or "显卡不支持 10-bit NVENC 编码"
        return ""

    def cpu_encoder(self, codec: str) -> str:
        item = self.cpu.get(codec) or {}
        return str(item.get("encoder") or "") if item.get("available") else ""

    def has_filter(self, name: str) -> bool:
        return name in self.filters

    def to_dict(self) -> Dict[str, Any]:
        available_nvenc = [codec for codec in ("h264", "hevc", "av1") if self.nvenc_available(codec)]
        return {
            "ffmpeg": {
                "path": self.ffmpeg_path,
                "available": self.ffmpeg_available,
                "version": self.ffmpeg_version,
                "error": self.ffmpeg_error,
            },
            "ffprobe": {
                "path": self.ffprobe_path,
                "available": self.ffprobe_available,
                "version": self.ffprobe_version,
            },
            "gpu": {
                "visible": self.gpu_visible,
                "nvidia_smi": self.nvidia_smi_available,
                "nvidia_smi_error": self.nvidia_smi_error,
                "devices_present": self.gpu_devices_present,
                "devices": list(self.gpus),
                "family_hints": gpu_family_hints(self.gpus),
            },
            "nvenc": {
                codec: support.to_dict()
                for codec, support in self.nvenc.items()
            },
            "available_nvenc_codecs": available_nvenc,
            "cpu": self.cpu,
            "hwaccels": sorted(self.hwaccels),
            "filters": sorted(self.filters & set(RELEVANT_FILTERS)),
            "warnings": list(self.warnings),
            "notes": list(self.notes),
            "detected_at": self.detected_at,
            "elapsed_ms": self.elapsed_ms,
        }


# ---------------------------------------------------------------------------
# 探测实现
# ---------------------------------------------------------------------------

def _run(command: List[str], timeout: float = 15.0) -> Tuple[int, str, str]:
    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            text=True,
            errors="replace",
        )
        return result.returncode, result.stdout or "", result.stderr or ""
    except FileNotFoundError as err:
        return 127, "", str(err)
    except subprocess.TimeoutExpired:
        return 124, "", f"命令执行超时：{' '.join(command[:2])}"
    except OSError as err:
        return 1, "", str(err)


def _probe_nvidia_smi() -> Tuple[bool, List[Dict[str, str]], str]:
    path = shutil.which("nvidia-smi")
    if not path:
        return False, [], "容器内没有 nvidia-smi"
    rc, stdout, stderr = _run(
        [
            path,
            "--query-gpu=index,name,memory.total,driver_version",
            "--format=csv,noheader,nounits",
        ],
        timeout=8,
    )
    gpus: List[Dict[str, str]] = []
    if rc == 0:
        for line in stdout.splitlines():
            parts = [part.strip() for part in line.split(",")]
            if len(parts) >= 4 and parts[1]:
                gpus.append(
                    {
                        "index": parts[0],
                        "name": parts[1],
                        "memory": f"{parts[2]} MB" if parts[2] else "",
                        "driver": parts[3],
                    }
                )
        return True, gpus, ""
    # 退回 -L 的宽松解析
    rc2, stdout2, stderr2 = _run([path, "-L"], timeout=8)
    if rc2 == 0:
        for line in stdout2.splitlines():
            match = re.match(r"GPU\s+(\d+):\s*(.+?)\s+\(UUID:", line)
            if match:
                gpus.append({"index": match.group(1), "name": match.group(2), "memory": "", "driver": ""})
        if gpus:
            return True, gpus, ""
    detail = _short_error(stderr) or _short_error(stderr2) or "nvidia-smi 执行失败"
    return False, gpus, detail


def _test_nvenc(
    ffmpeg_path: str,
    encoder: str,
    pix_fmt: Optional[str] = None,
    timeout: float = 20.0,
) -> Tuple[bool, str]:
    command = [
        ffmpeg_path,
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"color=c=black:s={TEST_ENCODE_SIZE}:r=30",
        "-frames:v",
        TEST_ENCODE_FRAMES,
        "-an",
        "-c:v",
        encoder,
    ]
    if pix_fmt:
        command.extend(["-pix_fmt", pix_fmt])
        if encoder == "hevc_nvenc":
            command.extend(["-profile:v", "main10"])
    command.extend(["-f", "null", "-"])
    rc, _stdout, stderr = _run(command, timeout=timeout)
    if rc == 0:
        return True, ""
    detail = _best_error_line(stderr)
    return False, explain_nvenc_error(detail, encoder=encoder) if detail else "NVENC 测试编码失败"


def _best_error_line(text: str) -> str:
    """从 NVENC 输出里挑最有诊断价值的一行，而不是最后一行。"""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    scores = (
        ("openencodesessionex", 100),
        ("no capable devices", 100),
        ("cannot load", 90),
        ("libnvidia-encode", 90),
        ("libcuda", 90),
        ("not support", 80),
        ("unsupported", 80),
        ("10 bit", 80),
        ("not implemented", 70),
        ("error while opening encoder", 60),
        ("could not open encoder", 55),
        ("error", 40),
        ("nothing was written", 5),
        ("task finished", 5),
    )
    best = ""
    best_score = 0
    for line in lines:
        lowered = line.lower()
        score = max((value for token, value in scores if token in lowered), default=1)
        if score > best_score:
            best = line
            best_score = score
    return _short_error(best or lines[0])


def detect(
    ffmpeg_path: str = "ffmpeg",
    ffprobe_path: str = "ffprobe",
    force: bool = False,
    ttl: float = 600.0,
    log: Any = None,
) -> Capabilities:
    """探测并缓存 ffmpeg/ffprobe/GPU 能力（默认缓存 10 分钟）。"""
    key = (str(ffmpeg_path or "ffmpeg"), str(ffprobe_path or "ffprobe"))
    now = time.time()
    with _CACHE_LOCK:
        cached = _CACHE.get(key)
        if cached and not force and now - cached.detected_at < ttl:
            return cached

    # NVENC 测试编码会占用一个编码会话，串行化检测避免并发探测抢会话。
    with _DETECT_LOCK:
        with _CACHE_LOCK:
            cached = _CACHE.get(key)
            if cached and not force and time.time() - cached.detected_at < ttl:
                return cached
        started = time.time()
        caps = _detect_uncached(key[0], key[1], log=log)
        caps.detected_at = time.time()
        caps.elapsed_ms = int((time.time() - started) * 1000)
        with _CACHE_LOCK:
            _CACHE[key] = caps
    return caps


_CACHE: Dict[Tuple[str, str], Capabilities] = {}
_CACHE_LOCK = threading.Lock()
_DETECT_LOCK = threading.Lock()


def clear_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()


def _safe_log(log: Any, level: str, message: str) -> None:
    if not log:
        return
    try:
        getattr(log, level)(message)
    except Exception:
        pass


def _detect_uncached(ffmpeg_path: str, ffprobe_path: str, log: Any = None) -> Capabilities:
    caps = Capabilities(ffmpeg_path=ffmpeg_path, ffprobe_path=ffprobe_path)

    # ffmpeg 基础信息
    rc, stdout, stderr = _run([ffmpeg_path, "-hide_banner", "-version"], timeout=10)
    if rc == 0 and stdout:
        caps.ffmpeg_available = True
        caps.ffmpeg_version = parse_ffmpeg_version(stdout)
    else:
        caps.ffmpeg_error = _short_error(stderr) or f"无法执行 ffmpeg：{ffmpeg_path}"
        caps.warnings.append(f"未找到可用的 ffmpeg（{ffmpeg_path}）：{caps.ffmpeg_error}")

    # ffprobe
    rc, stdout, stderr = _run([ffprobe_path, "-hide_banner", "-version"], timeout=10)
    if rc == 0 and stdout:
        caps.ffprobe_available = True
        caps.ffprobe_version = parse_ffprobe_version(stdout)
    else:
        caps.warnings.append(f"未找到可用的 ffprobe（{ffprobe_path}）")

    if caps.ffmpeg_available:
        rc, stdout, _ = _run([ffmpeg_path, "-hide_banner", "-encoders"], timeout=15)
        if rc == 0:
            caps.encoders = parse_encoders(stdout)
        rc, stdout, _ = _run([ffmpeg_path, "-hide_banner", "-hwaccels"], timeout=10)
        if rc == 0:
            caps.hwaccels = parse_hwaccels(stdout)
        rc, stdout, _ = _run([ffmpeg_path, "-hide_banner", "-filters"], timeout=15)
        if rc == 0:
            caps.filters = parse_filters(stdout)

    # GPU 与驱动
    caps.nvidia_smi_available, caps.gpus, caps.nvidia_smi_error = _probe_nvidia_smi()
    caps.gpu_devices_present = os.path.exists("/dev/nvidiactl") or os.path.exists("/dev/nvidia0")

    # CPU 编码器
    for codec, candidates in CPU_ENCODER_CANDIDATES.items():
        chosen = next((name for name in candidates if name in caps.encoders), "")
        caps.cpu[codec] = {
            "encoder": chosen,
            "available": bool(chosen),
            "candidates": list(candidates),
        }

    # NVENC：先确认 ffmpeg 里有编码器，再做真实测试编码
    for codec, encoder in NVENC_ENCODER_NAMES.items():
        support = EncoderSupport(name=encoder)
        if not caps.ffmpeg_available:
            support.reason = "ffmpeg 不可用"
        elif encoder not in caps.encoders:
            support.reason = f"当前 ffmpeg 构建未包含 {encoder}"
        else:
            ok, reason = _test_nvenc(ffmpeg_path, encoder)
            support.available = ok
            support.reason = "" if ok else (reason or f"{encoder} 不可用")
            if ok and codec in {"hevc", "av1"}:
                ten_ok, ten_reason = _test_nvenc(ffmpeg_path, encoder, pix_fmt="p010le")
                support.ten_bit = ten_ok
                support.ten_bit_reason = "" if ten_ok else (ten_reason or "显卡不支持 10-bit NVENC 编码")
            elif ok:
                support.ten_bit = False
                support.ten_bit_reason = "H.264 NVENC 不支持 10-bit 编码"
        caps.nvenc[codec] = support

    # 汇总提示
    nvenc_listed = [name for name in NVENC_ENCODER_NAMES.values() if name in caps.encoders]
    any_nvenc = any(item.available for item in caps.nvenc.values())
    if caps.ffmpeg_available:
        if "cuda" not in caps.hwaccels:
            caps.warnings.append("当前 ffmpeg 未启用 CUDA/NVDEC 硬件解码，解码将使用 CPU")
        if not any_nvenc:
            if nvenc_listed:
                reasons = "; ".join(
                    f"{codec}: {item.reason}" for codec, item in caps.nvenc.items() if item.name in caps.encoders
                )
                caps.warnings.append(
                    f"当前 ffmpeg 含有 NVENC 编码器，但真实测试编码失败（{reasons}），将使用 CPU 编码"
                )
            elif caps.gpu_visible:
                caps.warnings.append(
                    "检测到 NVIDIA GPU，但当前 ffmpeg 未包含 NVENC 编码器；"
                    "请换用带 NVENC 的 ffmpeg，并把插件配置中的 ffmpeg 路径指向它"
                )
            else:
                caps.warnings.append(
                    "未检测到容器内可见的 NVIDIA GPU（Docker 需要 --gpus all 与 NVIDIA Container Toolkit）；"
                    "将使用 CPU 软件编码"
                )
        elif not caps.gpu_visible:
            caps.warnings.append(
                "NVENC 测试编码成功，但未通过 nvidia-smi 检测到 GPU（可能未安装 nvidia-smi），"
                "硬件编码仍可尝试"
            )
        if not caps.cpu_encoder("h264") and not caps.nvenc_available("h264"):
            caps.warnings.append("H.264 的 CPU/GPU 编码器都不可用，无法输出 H.264")
        if not caps.cpu_encoder("hevc") and not caps.nvenc_available("hevc"):
            caps.warnings.append("HEVC 的 CPU/GPU 编码器都不可用，无法输出 HEVC")
        if not caps.cpu_encoder("av1") and not caps.nvenc_available("av1"):
            caps.warnings.append("AV1 的 CPU/GPU 编码器都不可用，无法输出 AV1")
        available_cpu = [
            codec for codec in ("h264", "hevc", "av1", "vp9") if caps.cpu_encoder(codec)
        ]
        if available_cpu:
            caps.notes.append(
                "CPU 软编码可用：" + "、".join(sorted(available_cpu))
            )
    if caps.gpus:
        caps.notes.extend(gpu_family_hints(caps.gpus))
    _safe_log(
        log,
        "info",
        f"视频转码能力探测完成：ffmpeg={caps.ffmpeg_version or '不可用'}，"
        f"GPU={[item.get('name') for item in caps.gpus] or '不可见'}，"
        f"NVENC={[codec for codec in caps.nvenc if caps.nvenc[codec].available] or '不可用'}",
    )
    return caps

"""视频转码（VideoTranscoder）MoviePilot 插件。

把指定视频转码/压缩到目标容器、编码、分辨率、帧率与质量，优先使用 NVIDIA
NVENC/NVDEC；显卡不支持的编码（例如 Pascal 上的 AV1/VP9/10-bit HEVC）自动回退
CPU 软编码。任务在插件后台线程中执行，支持进度、取消、重试与完成通知。

配置页/管理页使用 MoviePilot Vue 联邦组件渲染，文件选择复用 MoviePilot 的文件
管理器接口。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from app.log import logger
from app.plugins import _PluginBase
from app.schemas.types import NotificationType

from .config import (
    SCAN_MAX_FILES,
    SCAN_MAX_RESULTS,
    SCAN_WORKERS,
    PluginConfig,
)
from .scanner import MediaScanner, detect_library_roots
from .transcoder import TranscodeManager, normalize_job_ids


class VideoTranscoder(_PluginBase):
    """视频转码插件。"""

    # 插件名称
    plugin_name = "视频转码"
    # 插件描述
    plugin_desc = (
        "将指定视频转码/压缩到目标编码、分辨率、帧率与质量；支持选择文件或文件夹"
        "（文件夹递归处理），也可复制原视频流只转码音频/字幕。"
        "支持扫描媒体库/文件夹并按分辨率、帧率、码率筛选视频；"
        "优先使用 NVIDIA NVENC/NVDEC，显卡不支持的编码自动回退 CPU。"
    )
    # 插件图标
    plugin_icon = "convert.png"
    # 主题色（NVIDIA 绿）
    plugin_color = "#76B900"
    # 插件版本
    plugin_version = "1.2.3"
    # 插件作者
    plugin_author = "zongren"
    # 作者主页
    author_url = "https://github.com/zongren/MoviePilot-Plugins"
    # 插件配置项ID前缀
    plugin_config_prefix = "videotranscoder_"
    # 加载顺序
    plugin_order = 31
    # 可使用的用户级别
    auth_level = 1

    def __init__(self):
        super().__init__()
        self._config = PluginConfig()
        self._manager: Optional[TranscodeManager] = None
        self._scanner: Optional[MediaScanner] = None

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    def init_plugin(self, config: dict = None):
        """加载配置并启动任务队列。"""
        self._config = PluginConfig.from_dict(config)
        try:
            if self._scanner is None:
                self._scanner = MediaScanner(
                    config_getter=lambda: self._config, log=logger
                )
            if self._manager is None:
                self._manager = TranscodeManager(
                    config_getter=lambda: self._config,
                    load_jobs=lambda: self.get_data("jobs") or [],
                    save_jobs=lambda jobs: self.save_data("jobs", jobs),
                    notify=self._notify,
                    log=logger,
                )
            if self._config.enabled:
                self._manager.start()
                logger.info(
                    f"视频转码插件已启用：并发 {self._config.effective_concurrency}，"
                    f"ffmpeg={self._config.effective_ffmpeg}"
                )
            else:
                self._manager.stop()
                logger.info("视频转码插件未启用")
        except Exception as err:  # pragma: no cover - 防御性兜底
            logger.error(f"视频转码插件初始化失败：{err}")

    def stop_service(self):
        """停止任务队列（正在执行的任务会被中断，排队任务保留）并停止媒体库扫描。"""
        try:
            if self._manager:
                self._manager.stop()
        except Exception as err:  # pragma: no cover
            logger.error(f"视频转码插件停止失败：{err}")
        try:
            if self._scanner:
                self._scanner.stop()
        except Exception as err:  # pragma: no cover
            logger.error(f"视频转码停止媒体库扫描失败：{err}")

    def get_state(self) -> bool:
        return bool(self._config.enabled and self._manager and self._manager.running)

    @staticmethod
    def get_render_mode() -> Tuple[str, str]:
        """配置页/管理页使用 Vue 联邦组件渲染。"""
        return "vue", "dist/assets"

    # ------------------------------------------------------------------
    # 配置页
    # ------------------------------------------------------------------
    def get_form(self) -> Tuple[List[dict], Dict[str, Any]]:
        """拼装配置页面；硬件能力检测放在管理页，避免打开配置时卡顿。"""
        return [
            {
                "component": "VForm",
                "content": [
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "enabled",
                                            "label": "启用插件",
                                            "color": "primary",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {"model": "notify", "label": "发送完成/失败通知"},
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "concurrency",
                                            "label": "同时转码任务数",
                                            "type": "number",
                                            "min": 1,
                                            "max": 4,
                                            "hint": "默认 1；消费级显卡 NVENC 并发会话有限，建议保持 1",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "keep_history",
                                            "label": "保留历史任务数",
                                            "type": "number",
                                            "min": 10,
                                            "max": 1000,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "ffmpeg_path",
                                            "label": "ffmpeg 路径",
                                            "placeholder": "ffmpeg",
                                            "hint": "容器内 ffmpeg 未包含 NVENC 时，可指向自行安装/挂载的带 NVENC 的 ffmpeg",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "ffprobe_path",
                                            "label": "ffprobe 路径",
                                            "placeholder": "ffprobe",
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "acceleration",
                                            "label": "加速策略",
                                            "items": [
                                                {"title": "自动（GPU 优先，失败回退 CPU）", "value": "auto"},
                                                {"title": "仅 NVENC（失败报错）", "value": "nvenc"},
                                                {"title": "仅 CPU", "value": "cpu"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "hw_decode",
                                            "label": "硬件解码",
                                            "items": [
                                                {"title": "自动（NVDEC 可用时）", "value": "auto"},
                                                {"title": "仅 CPU 解码", "value": "cpu"},
                                            ],
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VAlert",
                        "props": {
                            "type": "info",
                            "variant": "tonal",
                            "density": "compact",
                            "class": "mb-3",
                        },
                        "text": "保存后请在“管理页”查看硬件能力检测：容器未透传 GPU、ffmpeg 未编译 NVENC、显卡不支持目标编码时，插件会自动回退 CPU。",
                    },
                    {
                        "component": "VDivider",
                        "props": {"class": "my-4"},
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_video_mode",
                                            "label": "默认视频处理",
                                            "items": [
                                                {"title": "重新编码视频", "value": "encode"},
                                                {"title": "复制原视频流（不重新编码）", "value": "copy"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 9},
                                "content": [
                                    {
                                        "component": "VAlert",
                                        "props": {
                                            "type": "info",
                                            "variant": "tonal",
                                            "density": "compact",
                                            "class": "mb-3",
                                        },
                                        "text": "“复制原视频流”适合只转码音频/字幕或更换容器：视频流原样复制、不重新编码，分辨率/帧率/位深/HDR/编码器等设置不会生效。",
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_container",
                                            "label": "默认容器",
                                            "items": [
                                                {"title": "MKV", "value": "mkv"},
                                                {"title": "MP4", "value": "mp4"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_codec",
                                            "label": "默认视频编码",
                                            "items": [
                                                {"title": "H.264 / AVC", "value": "h264"},
                                                {"title": "H.265 / HEVC", "value": "hevc"},
                                                {"title": "AV1", "value": "av1"},
                                                {"title": "VP9（仅 CPU）", "value": "vp9"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_quality_mode",
                                            "label": "质量模式",
                                            "items": [
                                                {"title": "恒定质量（CRF/CQ）", "value": "crf"},
                                                {"title": "平均码率", "value": "bitrate"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "default_quality",
                                            "label": "默认质量/码率",
                                            "type": "number",
                                            "hint": "CRF 0-51（AV1/VP9 0-63）；码率 kbps",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_preset",
                                            "label": "速度预设",
                                            "items": [
                                                {"title": "很快", "value": "veryfast"},
                                                {"title": "快", "value": "fast"},
                                                {"title": "中等", "value": "medium"},
                                                {"title": "慢", "value": "slow"},
                                                {"title": "很慢（质量优先）", "value": "veryslow"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_pixel_format",
                                            "label": "位深",
                                            "items": [
                                                {"title": "自动（保持源位深）", "value": "auto"},
                                                {"title": "8-bit", "value": "8bit"},
                                                {"title": "10-bit（HEVC/AV1）", "value": "10bit"},
                                            ],
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_resolution",
                                            "label": "默认分辨率",
                                            "items": [
                                                {"title": "保持源分辨率", "value": "keep"},
                                                {"title": "2160p", "value": "2160p"},
                                                {"title": "1440p", "value": "1440p"},
                                                {"title": "1080p", "value": "1080p"},
                                                {"title": "720p", "value": "720p"},
                                                {"title": "480p", "value": "480p"},
                                                {"title": "自定义宽度", "value": "custom"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "default_custom_width",
                                            "label": "自定义宽度（px）",
                                            "type": "number",
                                            "hint": "仅在分辨率为“自定义宽度”时生效",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_fps",
                                            "label": "默认帧率",
                                            "items": [
                                                {"title": "保持源帧率", "value": "keep"},
                                                {"title": "60", "value": "60"},
                                                {"title": "59.94", "value": "59.94"},
                                                {"title": "50", "value": "50"},
                                                {"title": "30", "value": "30"},
                                                {"title": "29.97", "value": "29.97"},
                                                {"title": "25", "value": "25"},
                                                {"title": "24", "value": "24"},
                                                {"title": "23.976", "value": "23.976"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_hdr",
                                            "label": "HDR 处理",
                                            "items": [
                                                {"title": "保留 HDR", "value": "keep"},
                                                {"title": "HDR→SDR 色调映射（CPU）", "value": "tonemap"},
                                            ],
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_audio_codec",
                                            "label": "默认音频编码",
                                            "items": [
                                                {"title": "复制原音频", "value": "copy"},
                                                {"title": "AAC", "value": "aac"},
                                                {"title": "AC3", "value": "ac3"},
                                                {"title": "EAC3", "value": "eac3"},
                                                {"title": "Opus", "value": "opus"},
                                                {"title": "FLAC（仅 MKV）", "value": "flac"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 2},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "default_audio_bitrate",
                                            "label": "音频码率（kbps）",
                                            "type": "number",
                                            "min": 32,
                                            "max": 640,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_audio_streams",
                                            "label": "音轨保留",
                                            "items": [
                                                {"title": "全部音轨", "value": "all"},
                                                {"title": "仅第一条", "value": "first"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 6, "md": 4},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "default_subtitle_mode",
                                            "label": "字幕处理",
                                            "items": [
                                                {"title": "复制字幕（MP4 自动转文本字幕）", "value": "copy"},
                                                {"title": "不保留字幕", "value": "drop"},
                                            ],
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VDivider",
                        "props": {"class": "my-4"},
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 3},
                                "content": [
                                    {
                                        "component": "VSelect",
                                        "props": {
                                            "model": "output_mode",
                                            "label": "输出位置",
                                            "items": [
                                                {"title": "源文件同目录", "value": "sibling"},
                                                {"title": "指定目录", "value": "directory"},
                                            ],
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 5},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "output_dir",
                                            "label": "输出目录（绝对路径）",
                                            "placeholder": "/medias/Transcoded",
                                            "v-show": "output_mode === 'directory'",
                                            "hint": "必须位于“允许的根目录”内；不存在时会自动创建",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 2},
                                "content": [
                                    {
                                        "component": "VTextField",
                                        "props": {
                                            "model": "filename_suffix",
                                            "label": "文件名后缀",
                                            "placeholder": "留空 = 原地替换（默认）",
                                            "hint": "默认留空：同目录输出且开启“成功后删除源文件”时原地替换源文件（先写临时文件、校验通过后原子替换）；填写后缀（如 .transcoded）则保留源文件；指定目录输出时可留空",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 2},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "overwrite_existing",
                                            "label": "覆盖同名输出",
                                            "color": "warning",
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 4},
                                "content": [
                                    {
                                        "component": "VSwitch",
                                        "props": {
                                            "model": "remove_source",
                                            "label": "成功后删除源文件",
                                            "color": "warning",
                                            "hint": "默认开启：仅在输出文件通过校验后删除源文件（文件名后缀留空时即原地替换源文件）；关闭后同目录输出需填写文件名后缀，否则自动回退为 .transcoded",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                            {
                                "component": "VCol",
                                "props": {"cols": 12, "md": 8},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "allowed_roots",
                                            "label": "允许的根目录（安全阀）",
                                            "rows": 2,
                                            "placeholder": "/medias",
                                            "hint": "每行一个绝对路径；只允许转码/写入这些目录内的文件，默认 /medias",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VRow",
                        "content": [
                            {
                                "component": "VCol",
                                "props": {"cols": 12},
                                "content": [
                                    {
                                        "component": "VTextarea",
                                        "props": {
                                            "model": "scan_roots",
                                            "label": "媒体库扫描根目录（可选）",
                                            "rows": 2,
                                            "placeholder": "/medias/Movies\n/medias/TV",
                                            "hint": "每行一个绝对路径；留空时自动读取 MoviePilot 媒体库目录，读取失败时使用“允许的根目录”",
                                            "persistent-hint": True,
                                        },
                                    }
                                ],
                            },
                        ],
                    },
                    {
                        "component": "VAlert",
                        "props": {
                            "type": "warning",
                            "variant": "tonal",
                            "density": "compact",
                            "class": "mt-3",
                        },
                        "text": "默认行为是原地替换源文件：文件名后缀留空且“成功后删除源文件”开启时，插件先写临时文件、确认输出可被 ffprobe 正常读取后再原子替换源文件；如需保留原片，请填写文件名后缀（如 .transcoded）或关闭“成功后删除源文件”。",
                    },
                ],
            }
        ], self._config.to_dict()

    def get_page(self) -> List[dict]:
        """Vue 模式下由前端联邦组件渲染，返回空列表兼容旧版。"""
        return []

    # ------------------------------------------------------------------
    # 插件 API
    # ------------------------------------------------------------------
    def get_api(self) -> List[Dict[str, Any]]:
        return [
            {
                "path": "/capabilities",
                "endpoint": self.api_capabilities,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "硬件与 ffmpeg 能力检测",
            },
            {
                "path": "/capabilities/refresh",
                "endpoint": self.api_refresh_capabilities,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "重新检测硬件能力",
            },
            {
                "path": "/probe",
                "endpoint": self.api_probe,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "读取视频信息并预览转码方案",
            },
            {
                "path": "/jobs",
                "endpoint": self.api_jobs,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "转码任务列表与进度",
            },
            {
                "path": "/jobs/add",
                "endpoint": self.api_add_jobs,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "添加转码任务",
            },
            {
                "path": "/job/cancel",
                "endpoint": self.api_cancel_job,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "取消转码任务",
            },
            {
                "path": "/job/retry",
                "endpoint": self.api_retry_job,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "重试转码任务",
            },
            {
                "path": "/job/remove",
                "endpoint": self.api_remove_job,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "移除任务记录",
            },
            {
                "path": "/jobs/cancel",
                "endpoint": self.api_cancel_jobs,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "批量取消转码任务",
            },
            {
                "path": "/jobs/remove",
                "endpoint": self.api_remove_jobs,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "批量移除任务记录",
            },
            {
                "path": "/jobs/clear",
                "endpoint": self.api_clear_jobs,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "清理已结束任务记录",
            },
            {
                "path": "/scan/roots",
                "endpoint": self.api_scan_roots,
                "methods": ["GET"],
                "auth": "bear",
                "summary": "媒体库扫描目录",
            },
            {
                "path": "/scan/start",
                "endpoint": self.api_scan_start,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "开始媒体库扫描",
            },
            {
                "path": "/scan/status",
                "endpoint": self.api_scan_status,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "媒体库扫描进度与结果",
            },
            {
                "path": "/scan/cancel",
                "endpoint": self.api_scan_cancel,
                "methods": ["POST"],
                "auth": "bear",
                "summary": "取消媒体库扫描",
            },
        ]

    @staticmethod
    def _not_ready() -> Dict[str, Any]:
        return {"success": False, "message": "插件尚未初始化，请保存配置或重新加载插件"}

    def api_capabilities(self) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        try:
            return self._manager.capabilities_dict(force=False)
        except Exception as err:
            logger.error(f"视频转码获取硬件能力失败：{err}")
            return {"success": False, "message": f"获取硬件能力失败：{err}"}

    def api_refresh_capabilities(self) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        try:
            return self._manager.capabilities_dict(force=True)
        except Exception as err:
            logger.error(f"视频转码重新检测硬件能力失败：{err}")
            return {"success": False, "message": f"检测硬件能力失败：{err}"}

    def api_probe(self, payload: dict = None) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        payload = payload or {}
        try:
            return self._manager.probe_preview(payload.get("paths"), payload.get("options"))
        except Exception as err:
            logger.error(f"视频转码读取视频信息失败：{err}")
            return {"success": False, "message": f"读取视频信息失败：{err}"}

    def api_jobs(self) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        try:
            return self._manager.snapshot()
        except Exception as err:
            logger.error(f"视频转码读取任务列表失败：{err}")
            return {"success": False, "message": f"读取任务列表失败：{err}"}

    def api_add_jobs(self, payload: dict = None) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        payload = payload or {}
        try:
            return self._manager.add_jobs(payload.get("paths"), payload.get("options"))
        except Exception as err:
            logger.error(f"视频转码添加任务失败：{err}")
            return {"success": False, "message": f"添加任务失败：{err}"}

    def api_cancel_job(self, payload: dict = None) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        job_id = str((payload or {}).get("job_id") or "")
        if not job_id:
            return {"success": False, "message": "缺少任务 ID"}
        try:
            return self._manager.cancel(job_id)
        except Exception as err:
            logger.error(f"视频转码取消任务失败：{err}")
            return {"success": False, "message": str(err)}

    def api_retry_job(self, payload: dict = None) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        job_id = str((payload or {}).get("job_id") or "")
        if not job_id:
            return {"success": False, "message": "缺少任务 ID"}
        try:
            return self._manager.retry(job_id)
        except Exception as err:
            logger.error(f"视频转码重试任务失败：{err}")
            return {"success": False, "message": str(err)}

    def api_remove_job(self, payload: dict = None) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        job_id = str((payload or {}).get("job_id") or "")
        if not job_id:
            return {"success": False, "message": "缺少任务 ID"}
        try:
            return self._manager.remove(job_id)
        except Exception as err:
            logger.error(f"视频转码移除任务失败：{err}")
            return {"success": False, "message": str(err)}

    @staticmethod
    def _all_requested(payload: Dict[str, Any]) -> bool:
        """解析批量接口的 ``all`` 开关；兼容布尔、数字与常见字符串写法。"""
        value = payload.get("all")
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.strip().lower() in {"1", "true", "yes", "on", "开启", "是"}
        return False

    def api_cancel_jobs(self, payload: dict = None) -> Dict[str, Any]:
        """批量取消任务；``all`` 为真时取消全部排队/运行中任务。"""
        if not self._manager:
            return self._not_ready()
        payload = payload if isinstance(payload, dict) else {}
        try:
            if self._all_requested(payload):
                return self._manager.cancel_all()
            job_ids = normalize_job_ids(payload.get("job_ids"))
            if not job_ids:
                return {"success": False, "message": "缺少任务 ID"}
            return self._manager.cancel_many(job_ids)
        except Exception as err:
            logger.error(f"视频转码批量取消任务失败：{err}")
            return {"success": False, "message": f"取消任务失败：{err}"}

    def api_remove_jobs(self, payload: dict = None) -> Dict[str, Any]:
        """批量移除任务记录；``all`` 为真时移除全部非运行中记录。"""
        if not self._manager:
            return self._not_ready()
        payload = payload if isinstance(payload, dict) else {}
        try:
            if self._all_requested(payload):
                return self._manager.remove_all()
            job_ids = normalize_job_ids(payload.get("job_ids"))
            if not job_ids:
                return {"success": False, "message": "缺少任务 ID"}
            return self._manager.remove_many(job_ids)
        except Exception as err:
            logger.error(f"视频转码批量移除任务失败：{err}")
            return {"success": False, "message": f"移除任务失败：{err}"}

    def api_clear_jobs(self) -> Dict[str, Any]:
        if not self._manager:
            return self._not_ready()
        try:
            return self._manager.clear_finished()
        except Exception as err:
            logger.error(f"视频转码清理任务失败：{err}")
            return {"success": False, "message": str(err)}

    # ------------------------------------------------------------------
    # 媒体库扫描 API
    # ------------------------------------------------------------------
    def api_scan_roots(self) -> Dict[str, Any]:
        """返回自动检测的媒体库目录 + 插件配置的扫描目录。"""
        if not self._scanner:
            return self._not_ready()
        try:
            roots, warnings = detect_library_roots(self._config)
            return {
                "success": True,
                "roots": roots,
                "configured": list(self._config.scan_roots or []),
                "allowed_roots": list(self._config.effective_allowed_roots),
                "warnings": warnings,
                "limits": {
                    "max_files": SCAN_MAX_FILES,
                    "max_results": SCAN_MAX_RESULTS,
                    "workers": SCAN_WORKERS,
                },
            }
        except Exception as err:
            logger.error(f"视频转码读取媒体库扫描目录失败：{err}")
            return {"success": False, "message": f"读取媒体库目录失败：{err}"}

    def api_scan_start(self, payload: dict = None) -> Dict[str, Any]:
        if not self._scanner:
            return self._not_ready()
        payload = payload or {}
        try:
            return self._scanner.start(payload.get("roots"), payload.get("filters"))
        except Exception as err:
            logger.error(f"视频转码开始媒体库扫描失败：{err}")
            return {"success": False, "message": f"开始扫描失败：{err}"}

    def api_scan_status(self, payload: dict = None) -> Dict[str, Any]:
        if not self._scanner:
            return self._not_ready()
        payload = payload or {}
        scan_id = str(payload.get("scan_id") or "")
        include_rows = payload.get("include_rows")
        if isinstance(include_rows, str):
            include_rows = include_rows.strip().lower() in {"1", "true", "yes", "on"}
        else:
            include_rows = bool(include_rows)
        try:
            return self._scanner.status(scan_id, include_rows)
        except Exception as err:
            logger.error(f"视频转码读取媒体库扫描进度失败：{err}")
            return {"success": False, "message": f"读取扫描进度失败：{err}"}

    def api_scan_cancel(self, payload: dict = None) -> Dict[str, Any]:
        if not self._scanner:
            return self._not_ready()
        scan_id = str((payload or {}).get("scan_id") or "")
        try:
            return self._scanner.cancel(scan_id)
        except Exception as err:
            logger.error(f"视频转码取消媒体库扫描失败：{err}")
            return {"success": False, "message": f"取消扫描失败：{err}"}

    # ------------------------------------------------------------------
    # 通知 / 命令
    # ------------------------------------------------------------------
    def _notify(self, title: str, text: str) -> None:
        if not self._config.notify:
            return
        try:
            self.post_message(mtype=NotificationType.Plugin, title=title, text=text)
        except Exception as err:  # pragma: no cover
            logger.error(f"视频转码发送通知失败：{err}")

    @staticmethod
    def get_command() -> List[Dict[str, Any]]:
        return []

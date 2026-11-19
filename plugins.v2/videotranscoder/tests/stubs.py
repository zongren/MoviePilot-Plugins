"""MoviePilot（``app.*``）最小桩模块，供插件在 MoviePilot 进程外导入。

仅用于单元测试，不参与运行时。
"""

from __future__ import annotations

import pathlib
import sys
import tempfile
import types
from typing import Any, Dict, Optional

LOG_RECORDS: list = []
POSTED_MESSAGES: list = []


def new_module(name: str, **attrs: Any) -> types.ModuleType:
    module = types.ModuleType(name)
    for attr, value in attrs.items():
        setattr(module, attr, value)
    sys.modules[name] = module
    return module


class StubLogger:
    def _append(self, level: str, message: Any) -> None:
        LOG_RECORDS.append((level, str(message)))

    def debug(self, message: Any = "", *args: Any, **kwargs: Any) -> None:
        self._append("debug", message)

    def info(self, message: Any = "", *args: Any, **kwargs: Any) -> None:
        self._append("info", message)

    def warning(self, message: Any = "", *args: Any, **kwargs: Any) -> None:
        self._append("warning", message)

    warn = warning

    def error(self, message: Any = "", *args: Any, **kwargs: Any) -> None:
        self._append("error", message)

    def exception(self, message: Any = "", *args: Any, **kwargs: Any) -> None:
        self._append("exception", message)


class StubNotificationType:
    Plugin = "Plugin"
    MediaServer = "MediaServer"
    Download = "Download"


class StubPluginBase:
    """最小 _PluginBase 桩。"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self._stub_data: Dict[str, Any] = {}
        self._stub_data_path: Optional[pathlib.Path] = None

    def get_data(self, key: Optional[str] = None, default: Any = None, **kwargs: Any) -> Any:
        if key in self._stub_data:
            return self._stub_data[key]
        return {} if default is None else default

    def save_data(self, key: str, value: Any, **kwargs: Any) -> None:
        self._stub_data[key] = value

    def del_data(self, key: str, **kwargs: Any) -> None:
        self._stub_data.pop(key, None)

    def update_config(self, config: dict, **kwargs: Any) -> None:
        self._stub_data["__config__"] = config

    def get_config(self, key: str, **kwargs: Any) -> Any:
        return None

    def get_data_path(self) -> pathlib.Path:
        if self._stub_data_path is None:
            self._stub_data_path = pathlib.Path(tempfile.mkdtemp(prefix="videotranscoder-stub-"))
        return self._stub_data_path

    def post_message(self, **kwargs: Any) -> None:
        POSTED_MESSAGES.append(kwargs)


def install_stubs() -> None:
    """把 app.* 桩模块安装到 sys.modules（幂等）。"""
    if "app.plugins" in sys.modules:
        return
    app = new_module("app", __path__=[])
    new_module("app.log", logger=StubLogger())
    plugins = new_module("app.plugins", _PluginBase=StubPluginBase)
    schemas = new_module("app.schemas", __path__=[])
    new_module("app.schemas.types", NotificationType=StubNotificationType)
    app.log = sys.modules["app.log"]
    app.plugins = plugins
    app.schemas = schemas

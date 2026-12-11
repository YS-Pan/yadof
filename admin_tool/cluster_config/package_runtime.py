"""Manage named packages in the Python prefix shipped with the Windows MSI."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess


PACKAGE_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?")
MSI_PACKAGES = {"pip", "yadof"}


def bundled_package_python() -> Path | None:
    prefix = Path(__file__).resolve().parents[2] / "yadof_env"
    # The current MSI puts Python in Scripts; a Conda prefix uses its root.
    for relative in ("Scripts/python.exe", "python.exe"):
        executable = prefix / relative
        if executable.is_file() and executable.resolve() == executable:
            return executable
    return None


def _normalized_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _version_pin(version: str):
    try:
        from packaging.specifiers import Specifier
        from packaging.version import InvalidVersion, Version
    except ModuleNotFoundError:
        # Package maintenance must still work if packaging itself was removed.
        from pip._vendor.packaging.specifiers import Specifier
        from pip._vendor.packaging.version import InvalidVersion, Version

    try:
        return Specifier(f"=={Version(version)}")
    except InvalidVersion as error:
        raise ValueError("请输入一个有效的准确版本，例如 1.2.3") from error


def _pip(executable: Path, prefix: Path, *arguments: str) -> str:
    # Disable pip config files and inherited Python/pip overrides such as
    # PIP_TARGET, PIP_USER, and PIP_PREFIX for this child process only.
    environment = {key: value for key, value in os.environ.items()
                   if not key.upper().startswith(("PIP_", "PYTHON"))}
    environment["PIP_CONFIG_FILE"] = os.devnull
    try:
        result = subprocess.run(
            [str(executable), "-I", "-B", "-X", "utf8", "-m", "pip",
             "--disable-pip-version-check", "--no-input", *arguments],
            cwd=prefix, env=environment, check=True, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or f"退出代码 {error.returncode}").strip()
        raise RuntimeError(f"内置 Python 的 pip 执行失败\n{detail}") from error
    except OSError as error:
        raise RuntimeError(f"无法启动内置 Python\n{error}") from error
    return result.stdout


def _installed_version(executable: Path, prefix: Path, name: str) -> str | None:
    site = prefix / "Lib" / "site-packages"
    packages = json.loads(_pip(executable, prefix, "list", "--path", str(site), "--format=json"))
    return next((package["version"] for package in packages
                 if _normalized_name(package["name"]) == name), None)


def manage_package(action: str, name: str, version: str | None = None) -> str:
    """Install or remove a named package and report the resulting local state."""
    from .runtime import configuration_lock

    if action not in {"install", "remove"}:
        raise ValueError(f"未知的软件包操作 {action!r}")
    name = name.strip()
    if not PACKAGE_NAME.fullmatch(name):
        raise ValueError("请输入有效的软件包名称，例如 pyaedt")
    name = _normalized_name(name)
    if name in MSI_PACKAGES:
        raise ValueError(f"{name} 由 MSI 安装程序维护，请使用 MSI 更新或修复")
    version = (version or "").strip()
    pin = _version_pin(version) if version else None
    executable = bundled_package_python()
    if executable is None:
        raise RuntimeError("软件包管理仅适用于 MSI 安装自带的 Python")
    prefix = executable.parent.parent if executable.parent.name.lower() == "scripts" else executable.parent

    with configuration_lock(prefix / ".yadof-package.lock"):
        if action == "install":
            requirement = f"{name}{pin}" if pin else name
            _pip(executable, prefix, "install", "--no-user", "--prefix", str(prefix),
                 "--progress-bar", "off", requirement)
            installed = _installed_version(executable, prefix, name)
            if installed is None or (pin and not pin.contains(installed, prereleases=True)):
                raise RuntimeError(f"无法在内置 Python 中确认已安装 {requirement}")
            return f"已安装 {name} {installed}"

        installed = _installed_version(executable, prefix, name)
        if installed is None:
            raise ValueError(f"内置 Python 未安装 {name}")
        if pin and not pin.contains(installed, prereleases=True):
            raise ValueError(f"内置 Python 中 {name} 的版本为 {installed}，请求移除的版本为 {version}")
        _pip(executable, prefix, "uninstall", "--yes", name)
        if _installed_version(executable, prefix, name) is not None:
            raise RuntimeError(f"{name} 仍安装在内置 Python 中")
        return f"已移除 {name} {installed}"

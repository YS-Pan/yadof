"""Interpreter inspection and native Windows Python-script registration."""
from __future__ import annotations

import json
from pathlib import Path
import re

VERB = "Yadof"
CLASSES = r"Software\Classes"
PROBE = """
import importlib.metadata as metadata
import json
import sys
def version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return ""
print(json.dumps({
    "executable": sys.executable,
    "version": sys.version.split()[0],
    "prefix": sys.prefix,
    "base_prefix": sys.base_prefix,
    "yadof": version("yadof"),
    "pyaedt": version("pyaedt"),
}))
"""


def inspect_python(executable: str, run) -> dict:
    value = json.loads(run([executable, "-B", "-c", PROBE], timeout=20))
    if tuple(int(part) for part in value["version"].split(".")[:2]) < (3, 10):
        raise ValueError("请选择 Python 3.10 或更新版本")
    if Path(value["executable"]).resolve() != Path(executable).resolve():
        raise ValueError("所选程序启动了另一个 Python，请直接选择对应的 python.exe")
    return value


def job_environment(previous: str, temporary: str) -> str:
    """Preserve native environment entries while replacing TEMP and TMP."""
    previous = previous.strip()
    if previous.startswith('"') and previous.endswith('"'):
        tokens = re.findall(r"(?:[^\s']|'(?:[^']|'')*')+", previous[1:-1])
    else:
        tokens = ["'" + item.replace("'", "''").replace('"', '""') + "'"
                  for item in previous.split(";") if item]
    tokens = [item for item in tokens if item.lstrip("'").split("=", 1)[0].upper() not in {"TEMP", "TMP"}]
    directory = temporary.replace("'", "''").replace('"', '""')
    tokens += [f"'TEMP={directory}'", f"'TMP={directory}'"]
    return '"' + " ".join(tokens) + '"'


def _registry_value(path: str, *, root=None, base=CLASSES) -> dict:
    import winreg
    if root is None:
        root = winreg.HKEY_LOCAL_MACHINE
    try:
        key = winreg.OpenKey(root, base + "\\" + path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY)
    except FileNotFoundError:
        return {"key_exists": False, "value_exists": False}
    with key:
        try:
            value, kind = winreg.QueryValueEx(key, "")
        except FileNotFoundError:
            return {"key_exists": True, "value_exists": False}
    return {"key_exists": True, "value_exists": True, "value": value, "kind": kind}


def registry_plan(executable: str, *, root=None, base=CLASSES) -> dict:
    """Use a Condor-specific verb beside the existing Windows open action."""
    extension = _registry_value(".py", root=root, base=base)
    file_type = extension.get("value") or "Yadof.PythonScript"
    if not isinstance(file_type, str) or not file_type.strip() or "\0" in file_type:
        raise ValueError("系统 .py 文件类型无法安全配置，请检查 Windows Python 文件关联")
    changes = []
    if not extension.get("value"):
        changes.append({"path": ".py", "value": file_type})
    command = f'"{executable}" -B -u "%1" %*'
    changes.append({"path": file_type + rf"\Shell\{VERB}\Command", "value": command})
    originals = []
    missing = set()
    for change in changes:
        path = change["path"]
        originals.append({"path": path, **_registry_value(path, root=root, base=base)})
        parts = path.split("\\")
        for index in range(1, len(parts) + 1):
            parent = "\\".join(parts[:index])
            if not _registry_value(parent, root=root, base=base)["key_exists"]:
                missing.add(parent)
    return {"changes": changes, "originals": originals, "missing": sorted(missing, key=len, reverse=True)}


def check_registry(plan: dict, *, root=None, base=CLASSES) -> None:
    for original in plan["originals"]:
        current = _registry_value(original["path"], root=root, base=base)
        if current != {key: value for key, value in original.items() if key != "path"}:
            raise RuntimeError("校验期间 Windows Python 文件关联已被其他程序修改，请重试")


def apply_registry(plan: dict, *, root=None, base=CLASSES) -> None:
    import winreg
    if root is None:
        root = winreg.HKEY_LOCAL_MACHINE
    for change in plan["changes"]:
        with winreg.CreateKeyEx(root, base + "\\" + change["path"], 0,
                                winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, change["value"])


def restore_registry(plan: dict, *, root=None, base=CLASSES) -> None:
    import winreg
    if root is None:
        root = winreg.HKEY_LOCAL_MACHINE
    for original in reversed(plan["originals"]):
        path = base + "\\" + original["path"]
        try:
            key = winreg.OpenKey(root, path, 0, winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY)
        except FileNotFoundError:
            continue
        with key:
            if original["value_exists"]:
                winreg.SetValueEx(key, "", 0, original["kind"], original["value"])
            else:
                try:
                    winreg.DeleteValue(key, "")
                except FileNotFoundError:
                    pass
    for path in plan["missing"]:
        try:
            winreg.DeleteKeyEx(root, base + "\\" + path, winreg.KEY_WOW64_64KEY)
        except FileNotFoundError:
            pass


def permission_targets(info: dict, execute: str, temporary: str) -> list[dict]:
    """Grant runtime RX, work-directory Modify, and non-inheritable parent traverse."""
    targets = {}
    for directory in dict.fromkeys((info["prefix"], info["base_prefix"])):
        path = Path(directory).resolve()
        if path == Path(path.anchor):
            raise ValueError("Python 环境目录不能是磁盘根目录")
        targets[path] = "ReadAndExecute"
    runtimes = tuple(targets)
    for directory in (execute, temporary):
        path = Path(directory)
        if not path.is_absolute() or path == Path(path.anchor):
            raise ValueError("执行和临时目录必须是非根绝对路径")
        path = path.resolve()
        if any(runtime.is_relative_to(path) or path.is_relative_to(runtime) for runtime in runtimes):
            raise ValueError("执行和临时目录必须与 Python 环境目录分开")
        targets[path] = "Modify"
    parents = {parent for path in targets for parent in path.parents if parent != Path(parent.anchor)}
    for parent in parents:
        targets.setdefault(parent, "Traverse")
    return [{"path": str(path), "rights": rights}
            for path, rights in sorted(targets.items(), key=lambda item: len(str(item[0])))]

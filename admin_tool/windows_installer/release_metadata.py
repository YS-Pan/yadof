"""Package release evidence after Python-only or Windows MSI acceptance."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import runpy
import subprocess
import zipfile
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acceptance", type=Path, required=True)
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--python-only", action="store_true")
    args = parser.parse_args()
    work, dist = args.acceptance.resolve(), args.dist.resolve()
    work.relative_to((ROOT / "temp").resolve())
    version = runpy.run_path(str(ROOT / "src/yadof/_version.py"))["__version__"]
    acceptance = runtime = upgraded = python_acceptance = None
    if args.python_only:
        expected = {f"yadof-{version}-py3-none-any.whl", f"yadof-{version}.tar.gz"}
        if {path.name for path in dist.iterdir() if path.is_file()} != expected:
            raise ValueError("Python-only release requires only the exact-version wheel and sdist")
        installed = importlib.metadata.distribution("yadof")
        if installed.version != version:
            raise ValueError("Python-only acceptance must use the current installed wheel")
        suites = list(ET.parse(work / "python-tests.xml").iter("testsuite"))
        python_acceptance = {
            key: sum(int(suite.get(key, "0")) for suite in suites)
            for key in ("tests", "failures", "errors", "skipped")
        }
        if (python_acceptance["tests"] <= python_acceptance["skipped"]
                or python_acceptance["failures"] or python_acceptance["errors"]):
            raise ValueError("Python-only release requires successful installed-wheel tests")
        runtime = {"yadof": installed.version}
    else:
        acceptance = json.loads((work / "acceptance.json").read_text(encoding="utf-8"))
        runtime = json.loads((work / "runtime-evidence.json").read_text(encoding="utf-8"))
        upgraded = json.loads((work / "after-upgrade/runtime-evidence.json").read_text(encoding="utf-8"))
        if acceptance["status"] != "passed" or runtime["yadof"] != version or upgraded["yadof"] != version:
            raise ValueError("Release requires successful same-version MSI acceptance")
    commit = os.environ.get("GITHUB_SHA") or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if not args.python_only:
        administrator = dist / f"yadof-admin-{version}.zip"
        with zipfile.ZipFile(administrator, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(ROOT / "admin_config.pyw", "admin_config.pyw")
            for path in sorted((ROOT / "admin_tool/cluster_config").glob("*")):
                if path.suffix in {".py", ".ps1", ".md"} and not path.name.startswith("test_"):
                    archive.write(path, path.relative_to(ROOT).as_posix())
    report = {
        "version": version, "source_commit": commit, "status": "passed",
        "msi_acceptance": acceptance, "runtime": runtime, "after_upgrade": upgraded,
        "msi_built": not args.python_only, "python_acceptance": python_acceptance,
        "desktop_entries": [
            "yadof_tools/viewcost.pyw", "yadof_tools/viewtime.pyw",
            "yadof_tools/viewerror.pyw", "yadof_tools/surrogateviewer.pyw",
            "user_tools/aedt_parameters_gui.pyw",
        ] if not args.python_only else [],
    }
    report_path = dist / f"yadof-{version}-validation.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    checksums = "".join(f"{digest(path)}  {path.name}\n" for path in sorted(dist.iterdir()) if path.is_file() and path.name != "SHA256SUMS.txt")
    (dist / "SHA256SUMS.txt").write_text(checksums, encoding="utf-8")
    notes = f'''## 工作区 alpha/beta 配置

正式注册 `OPTIMIZE_SURROGATE_ALPHA` 和 `OPTIMIZE_SURROGATE_BETA`，默认分别为 `1` 和 `0`。alpha 必须为正整数，beta 必须为非负整数；支持配置覆盖、来源追踪和代际重新加载。

消费这些参数的 `submit/optimization.py` 可将 `(1, 0)` 映射为纯 NSGA，并在构造模型、预训练和预测前跳过全部代理环节。`alpha > 1` 或 `beta > 0` 时，程序将参数传给 `gpsaf_settings` 并执行代理流程。注册参数不会隐式覆盖已有程序的显式组件设置。

## 保留 0.9.6 的不等长数据支持

Conditional INR 继续使用每个样本独立的采样点数和坐标训练，无需补点或先插值到统一网格。数据检查或模型操作发生异常时，标准流程保留真实评估、预算和历史记录，并回退到常规搜索。

'''
    if args.python_only:
        notes += f'''## 安装

本次仅发布 Python wheel、源码包、验收摘要及 SHA-256 校验值，不构建或发布 MSI。
已有 Python 环境可下载 wheel 后执行 `python -m pip install --upgrade "./yadof-{version}-py3-none-any.whl[surrogate,plot]"`。安装后重启现有 Yadof 控制台。

'''
    else:
        notes += '''## Windows 安装

Windows x64 MSI 随附已审计的 CPython 3.11.15 和锁定版本的 pip。隔离安装、包管理、通用任务、修复、升级和卸载的验证报告与 SHA-256 随资产发布。

'''
    notes += f"本次发布对应提交 `{commit}`。\n"
    (work / "release-notes.md").write_text(notes, encoding="utf-8")
    print(f"Release metadata ready: {version}")


if __name__ == "__main__":
    main()

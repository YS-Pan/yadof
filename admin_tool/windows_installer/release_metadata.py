"""Package administrator sources and evidence after successful MSI acceptance."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[2]


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acceptance", type=Path, required=True)
    parser.add_argument("--dist", type=Path, required=True)
    args = parser.parse_args()
    work, dist = args.acceptance.resolve(), args.dist.resolve()
    work.relative_to((ROOT / "temp").resolve())
    version = runpy.run_path(str(ROOT / "src/yadof/_version.py"))["__version__"]
    acceptance = json.loads((work / "acceptance.json").read_text(encoding="utf-8"))
    runtime = json.loads((work / "runtime-evidence.json").read_text(encoding="utf-8"))
    upgraded = json.loads((work / "after-upgrade/runtime-evidence.json").read_text(encoding="utf-8"))
    if acceptance["status"] != "passed" or runtime["yadof"] != version or upgraded["yadof"] != version:
        raise ValueError("Release requires successful same-version MSI acceptance")
    commit = os.environ.get("GITHUB_SHA") or subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    administrator = dist / f"yadof-admin-{version}.zip"
    with zipfile.ZipFile(administrator, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(ROOT / "admin_config.pyw", "admin_config.pyw")
        for path in sorted((ROOT / "admin_tool/cluster_config").glob("*")):
            if path.suffix in {".py", ".ps1", ".md"} and not path.name.startswith("test_"):
                archive.write(path, path.relative_to(ROOT).as_posix())
    report = {
        "version": version, "source_commit": commit, "status": "passed",
        "msi_acceptance": acceptance, "runtime": runtime, "after_upgrade": upgraded,
        "desktop_entries": [
            "yadof_tools/viewcost.pyw", "yadof_tools/viewtime.pyw",
            "yadof_tools/viewerror.pyw", "yadof_tools/surrogateviewer.pyw",
            "user_tools/aedt_parameters_gui.pyw",
        ],
    }
    report_path = dist / f"yadof-{version}-validation.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    checksums = "".join(f"{digest(path)}  {path.name}\n" for path in sorted(dist.iterdir()) if path.is_file() and path.name != "SHA256SUMS.txt")
    (dist / "SHA256SUMS.txt").write_text(checksums, encoding="utf-8")
    notes = f'''## 修复工作区清空失败

历史样本包含不同数量的 rawData 文件时，「清空 workspace」和 `yadof history clear` 现在都能正常清理。清理会等待后台训练和错误记录写入结束，跳过模型恢复。正常训练仍会校验数据格式。

升级后可以在原工作区重试。请先停止优化并确认清理范围。GUI 会删除整个 recorded_data 目录内的文件，命令行会保留其中的其他文件。两种方式都保留任务定义和配置。

## Windows 安装

Windows x64 MSI 随附已审计的 CPython 3.11.15 和锁定版本的 pip。隔离安装、包管理、通用任务、修复、升级和卸载的验证报告与 SHA-256 随资产发布。

源码提交：`{commit}`。
'''
    (work / "release-notes.md").write_text(notes, encoding="utf-8")
    print(f"Release metadata ready: {version}")


if __name__ == "__main__":
    main()

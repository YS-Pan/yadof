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
    notes = f'''## 配置 HTCondor 作业回传文件

在工作区 `config.py` 中用 `HTCONDOR_RETURN_FILES` 指定额外回传的文件。新建工作区默认写入 `HTCONDOR_RETURN_FILES = ("*.py",)`，已有工作区未设置时也采用此默认值。

要同时取回每个个体仿真后保存的 AEDT 工程，可这样设置

```python
HTCONDOR_RETURN_FILES = ("*.py", "*.aedt")
```

worker 在清理回调结束后按 Windows 风格的 `*` 和 `?` 匹配文件，忽略大小写。也可以指定子目录或整个文件夹。匹配的文件按相对路径写回对应的 `jobs/<job>/`，源模板保持不变。请确保仿真脚本在清理结束前保存工程。

设为 `()` 可关闭额外回传。`rawData.zip`、`individual_metadata.json` 和 `batch.log` 始终按原流程回传。

## Windows 安装

Windows x64 MSI 随附已审计的 CPython 3.11.15 和锁定版本的 pip。隔离安装、包管理、通用任务、修复、升级和卸载的验证报告与 SHA-256 随资产发布。

本次发布对应提交 `{commit}`。
'''
    (work / "release-notes.md").write_text(notes, encoding="utf-8")
    print(f"Release metadata ready: {version}")


if __name__ == "__main__":
    main()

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
    notes = '''## 独立的 rawData 处理器

新工作区会生成 `submit/rawdata_processor.py`，`config.py` 中的 `RAWDATA_PROCESSOR` 默认关闭。模板只包含两行，具体处理规则由用户按任务编写。

```python
def process_rawdata(rawdata):
    return rawdata
```

启用 `RAWDATA_PROCESSOR = True` 后，提交端会在每次真实评估成功后、归档前调用一次处理器。输入包含该样本的全部字段，按 `.npz` 文件名索引。返回完整的处理结果，数据长度变化时请同步更新坐标和元数据。

- **本地和 HTCondor 任务会用处理结果覆盖对应 job 的 `rawData/*.npz` 及 `rawData.zip`。** 如需保留原始测量，请提前另行保存。fast 模式在内存中处理。
- cost、NSGA-III 和代理训练直接使用同一份归档数据。读取历史、重算目标值和生成预测时不会重复执行处理器。
- 处理异常或输出无效时，框架记录该候选的 `rawdata_processing` 错误，并跳过该样本的计分和训练。

## 已有工作区

升级保留现有文件和历史记录。按需自行添加 `submit/rawdata_processor.py` 和配置开关，将原有清洗逻辑集中到处理器，移除重复调用，再运行 `yadof check --workspace PATH`。新规则只作用于新评估，运行中的修改从下一代生效。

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

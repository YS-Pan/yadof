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
    notes = '''## 加快不等长曲线的 Conditional INR 训练

解码器按实际批大小分块，并复用每个设计和字段的首层计算。以 16 个样本、约 5 万个观测点、默认分块参数为例，原先每批分约 13 次解码，现在一次即可完成。无需更改配置。

训练仍使用各条曲线的实测坐标，保留原有的分字段抽样、设计等权和字段等权规则。训练轮数、模型规模和检查点格式保持不变。浮点运算顺序的变化可能带来微小数值差异。

## 修复跨代训练与 GPSAF 筛选

此前，追加不等长曲线会改变训练集的结构签名。按签名变化预训练的工作区会在每代仿真前等待训练，并反复清空预测误差。此时 α 仍能选样，β 和 HV 增益筛选却一直等待预热完成。

- 兼容样本增加时，`training.schema_signature` 保持稳定。模型可以使用上一代检查点选样，并在本代评估期间训练。每条观测的坐标和数值仍参与训练内容校验。
- 清洗程序可以通过 `conditional_inr(sample_metadata_keys=("endpoint", "tail_filter"))` 声明随样本变化的元数据。真实数据保留这些标记，预测模板会去掉它们。字段、单位和轴定义仍需一致。
- 新增 `surrogate_training_schema_signature` 诊断，便于区分字段变化和训练数据增长。

## 已有工作区

升级保留工作区的优化程序。自定义程序应使用 `training.schema_signature` 判断字段兼容性，并在同一次运行中保留 `GPSAFErrorState`。启用 β 和 HV 筛选后，首次代理评估仍需积累真实预测误差。后续可通过 `beta_error_ready=true`、`beta_candidate_count` 大于零和 `beta_selection=history-hypervolume-greedy` 核实筛选是否执行。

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

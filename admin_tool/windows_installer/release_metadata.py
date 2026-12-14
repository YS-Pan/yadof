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
    notes = f'''## Conditional INR 支持每个样本独立的采样网格

曲线和规则网格可以使用不同的采样点数和坐标。Conditional INR 直接学习各样本的原始观测，无需补点、截断或先插值到统一网格。每个设计和字段等权。变动的字段支持最多三个坐标轴，未提供坐标时使用从零开始的采样序号。

选点和计算预测成本时使用训练集中首个样本的网格。查看器对比实测数据时在各自的实测坐标上查询模型。字段、维数、类型、单位、其他元数据和数值有效性仍会检查。

## 代理模型发生故障时继续优化

标准优化流程在数据检查、模型初始化、训练、恢复、预测或辅助选点发生异常后，本次运行的剩余代数使用常规搜索和真实评估。已完成的结果和真实评估预算保留。预热时样本不足仍可在后续代训练。重新运行或续跑会重新尝试使用模型。

各代诊断通过 `surrogate_disabled_generation`、`surrogate_failure_stage` 和 `surrogate_disabled_reason` 记录首次停用的代数、阶段和原因。自定义程序可用 `step.try_surrogate(...)` 包裹直接模型调用。真实评估、历史写入和用户主动中断仍按各自规则处理。

## Windows 安装

Windows x64 MSI 随附已审计的 CPython 3.11.15 和锁定版本的 pip。隔离安装、包管理、通用任务、修复、升级和卸载的验证报告与 SHA-256 随资产发布。

本次发布对应提交 `{commit}`。
'''
    (work / "release-notes.md").write_text(notes, encoding="utf-8")
    print(f"Release metadata ready: {version}")


if __name__ == "__main__":
    main()

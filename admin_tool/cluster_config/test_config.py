"""Offline tests: no service changes or live cluster writes."""
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import tomllib
from types import SimpleNamespace

import pytest

from admin_tool.cluster_config import app, model, package_runtime
from admin_tool.cluster_config.model import Proxy, Settings, Visitor, clean_config, condor_values, frpc_text, read_frpc, status_rows
from admin_tool.cluster_config.runtime import Backend, config_path


def sample(**values):
    return replace(Settings(root_config="D:/condor/condor_config", execute_dir="D:/condor_execution_test",
        mode="frp", port=25564, server="vps.example.org", token_mode="token", token="sample-only",
        private_network="pool-a", manager_visitor="to-manager",
        proxies=[Proxy("worker", "proxy-key", 25564)],
        visitors=[Visitor("to-manager", "manager", "visitor-key", 9618)]), **values)


@pytest.mark.parametrize("role,daemons", [("manager", "MASTER, COLLECTOR, NEGOTIATOR, SCHEDD, STARTD"),
    ("submit", "MASTER, SCHEDD, STARTD"), ("worker", "MASTER, STARTD")])
def test_native_roles_and_routing(role, daemons):
    cfg = sample(role=role)
    cfg.validate(check_files=False)
    values = condor_values(cfg)
    assert values["DAEMON_LIST"] == daemons
    assert values["COLLECTOR_HOST"] == ("127.0.0.1:25564" if role == "manager" else "127.0.0.1:9618")
    assert values["CCB_ADDRESS"] == ""
    assert not any("YADOF_" in key for key in values)
    assert values["DISK"] == str(cfg.disk_mb * 1024)


def test_lan_and_timeout_toggle():
    cfg = sample(mode="lan", interface="192.168.10.2", manager="manager", manager_port=19618, timeout_enabled=True)
    cfg.validate(check_files=False)
    values = condor_values(cfg)
    assert values["COLLECTOR_HOST"] == "manager:19618"
    assert "3600" in values["STARTD.PREEMPT"]
    assert condor_values(replace(cfg, timeout_enabled=False))["STARTD.PREEMPT"] == "False"
    assert condor_values(replace(cfg, visitors=[]), detached=True)["START"] == "False"


@pytest.mark.parametrize("change", [dict(port=0), dict(visitors=[Visitor("v", "m", "k", 25564)]),
    dict(proxies=[Proxy("w", "k", 9618)]), dict(token=""), dict(manager_visitor="missing"),
    dict(cpus=0), dict(private_network="bad name"), dict(execute=False)])
def test_reject_invalid_settings(change):
    with pytest.raises(ValueError):
        sample(**change).validate(check_files=False)


def test_frpc_roundtrip_and_secret_ownership(tmp_path):
    cfg = sample(token='test\\"\n密钥')
    text = frpc_text(cfg)
    parsed = tomllib.loads(text)
    assert parsed["auth"]["token"] == cfg.token
    assert parsed["visitors"][0]["type"] == "stcp"
    assert "YADOF_" not in text
    assert "sample-only" not in json.dumps(cfg.state())
    assert "secretKey" not in json.dumps(cfg.state())
    path = tmp_path / "frpc.toml"
    path.write_text(text, encoding="utf-8")
    restored = sample(frpc_config=str(path))
    read_frpc(restored)
    assert restored.token == cfg.token
    assert restored.proxies == cfg.proxies
    file_cfg = replace(cfg, token_mode="file", token_file="D:/token")
    auth = tomllib.loads(frpc_text(file_cfg))["auth"]
    assert "token" not in auth
    assert auth["tokenSource"]["file"]["path"] == "D:/token"


def test_remove_metadata_preserve_native_customization():
    text = 'YADOF_POOL_ROLE = Worker\nSTARTD_ATTRS = Foo, YADOF_EXECUTE_READY\nSTARTER_NUM_THREADS_ENV_VARS = OMP_NUM_THREADS\nuse POLICY : Preempt_if_Runtime_Exceeds(2400)\nPREEMPT = old\n'
    cleaned = clean_config(text, ["PREEMPT"])
    assert "YADOF_" not in cleaned
    assert "STARTD_ATTRS = Foo" in cleaned
    assert "OMP_NUM_THREADS" in cleaned
    assert "Preempt_if" not in cleaned


def test_status_keeps_job_and_address_without_machine():
    row, = status_rows(json.dumps([dict(Name="slot1", Machine="hidden", Activity="Busy", GlobalJobId="node#1.0#2",
                                      Cpus=4, Memory=1024, Disk=4096, CpusUsage=2.5, MyAddress="<127.0.0.1:9618?sock=x>")]))
    assert row == ("slot1", "Busy", "node#1.0#2", "4", "1,024", "4", "2.5", "<127.0.0.1:9618?sock=x>")
    assert "hidden" not in row


def test_metadata_cleanup_preserves_yadof_checkout_paths():
    text = 'LOCAL_DIR = D:/yadof_latest/temp\nLOCAL_CONFIG_FILE = D:\\yadof_latest\\condor_config.local\n'
    assert clean_config(text) == text
    with pytest.raises(ValueError):
        clean_config('START = $(YADOF_EXECUTE_READY)\n')


@pytest.mark.parametrize("key", ["USER_JOB_WRAPPER", "STARTER.USER_JOB_WRAPPER"])
def test_metadata_cleanup_preserves_job_wrapper_paths(key):
    text = f"{key} = \\\n    $(LOCAL_DIR)/Tools/local yadof_job.exe\n"
    assert clean_config(text) == text


@pytest.mark.parametrize("expression", [
    "$(starter.yadof_\\\n    execute_dir:D:/fallback)",
    "$Fp(YADOF_EXECUTE_DIR)",
])
def test_metadata_cleanup_rejects_legacy_macro_in_job_wrapper(expression):
    text = f"STARTER.USER_JOB_WRAPPER = {expression}/yadof_job.exe\n"
    with pytest.raises(ValueError, match=r"(?i)condor_config\.local:1.*yadof_execute_dir"):
        clean_config(text, source="condor_config.local")


def test_real_condor_parser_and_frpc(tmp_path):
    condor = shutil.which("condor_config_val")
    frpc = Path("D:/FRP/frp_0.71.0_windows_amd64/frpc.exe")
    if not condor or not frpc.is_file():
        pytest.skip("native validators unavailable")
    root = tmp_path / "condor_config"
    local = tmp_path / "condor_config.local"
    root.write_text(f'RELEASE_DIR = D:/condor\nLOCAL_DIR = {tmp_path.as_posix()}\nLOCAL_CONFIG_FILE = {config_path(local)}\n', encoding="utf-8")
    wrapper = "D:/Tools/local yadof_job.exe"
    local.write_text(
        "YADOF_POOL_ROLE = Worker\n"
        "STARTD_ATTRS = CustomAttribute, \\\n"
        "    YADOF_EXECUTE_READY\n"
        "STARTER_NUM_THREADS_ENV_VARS = OMP_NUM_THREADS\n"
        f"USER_JOB_WRAPPER = {wrapper}\n"
        f"STARTER.USER_JOB_WRAPPER = {wrapper}\n",
        encoding="utf-8",
    )
    cfg = sample(root_config=str(root), frpc_exe=str(frpc))
    stage = tmp_path / "stage"
    stage.mkdir()
    backend = Backend()
    changes, _ = backend.plan(cfg, stage)
    cleaned = changes[local.resolve()]
    assert "YADOF_" not in cleaned
    assert "STARTD_ATTRS = CustomAttribute\n" in cleaned
    assert "OMP_NUM_THREADS" in cleaned
    for key in ("USER_JOB_WRAPPER", "STARTER.USER_JOB_WRAPPER"):
        assert backend.run([condor, key], env=backend.env(stage / "condor_config")) == wrapper
    assert "sample-only" not in changes[root.resolve()]


def test_apply_accepts_resource_declarations_above_host_capacity(tmp_path, monkeypatch):
    import psutil

    monkeypatch.setattr(os, "cpu_count", lambda: 1)
    monkeypatch.setattr(psutil, "virtual_memory", lambda: SimpleNamespace(total=64 * 1024**2))
    monkeypatch.setattr(shutil, "disk_usage", lambda path: SimpleNamespace(free=128 * 1024**2))
    monkeypatch.setattr(model, "__file__", str(tmp_path / "install/admin_tool/cluster_config/model.py"))
    root, state = tmp_path / "condor_config", tmp_path / "data/state.json"
    root.write_text("original", encoding="utf-8")
    execute = tmp_path / "execute"
    cfg = sample(mode="lan", interface="192.168.1.2", manager="manager", root_config=str(root),
                 execute_dir=str(execute), python_temp_dir=str(execute / "temp"),
                 cpus=4, memory_mb=256, disk_mb=512)
    backend = Backend(state_path=state, control=lambda action, **kwargs: "{}")

    def plan(settings, work, **kwargs):
        declarations = condor_values(settings)
        text = "\n".join(f"{key} = {declarations[key]}" for key in ("NUM_CPUS", "MEMORY", "DISK"))
        return {root: text}, {root: root.read_text(encoding="utf-8")}

    monkeypatch.setattr(backend, "plan", plan)
    backend.apply(cfg)
    assert root.read_text(encoding="utf-8") == "NUM_CPUS = 4\nMEMORY = 256\nDISK = 524288"
    assert json.loads(state.read_text(encoding="utf-8"))["disk_mb"] == 512


def test_failed_start_restores_files_and_lifecycle(tmp_path):
    root, state = tmp_path / "condor_config", tmp_path / "state.json"
    root.write_text("original", encoding="utf-8")
    calls = []
    def control(action, **kwargs):
        calls.append(action)
        if action == "Snapshot":
            return '{"running":true,"startMode":"Auto"}'
        if action == "Start":
            raise RuntimeError("simulated startup failure")
    backend = Backend(state_path=state, control=control)
    backend.plan = lambda cfg, work, **kwargs: ({root: "changed"}, {root: "original"})
    cfg = sample(root_config=str(root))
    with pytest.raises(RuntimeError, match="原配置和服务状态已恢复"):
        backend.apply(cfg, detached=True)
    assert root.read_text() == "original"
    assert not state.exists()
    assert calls == ["Protect", "Snapshot", "Stop", "Start", "Stop", "Restore"]


def test_local_address_survives_collector_failure(tmp_path):
    address_file = tmp_path / "master_address"
    address_file.write_text("<127.0.0.1:25564?sock=master>\n", encoding="utf-8")
    def run(args, **kwargs):
        if args[0] == "condor_status":
            raise RuntimeError("collector offline")
        return str(address_file) if args[-1] == "MASTER_ADDRESS_FILE" else str(tmp_path / "missing")
    rows, addresses, error = Backend(run=run).snapshot(sample())
    assert rows == [] and "25564" in addresses[0] and error == "collector offline"


def test_package_controls_dispatch_independently_of_job_python(tmp_path, monkeypatch):
    import tkinter as tk
    from tkinter import messagebox

    package_python = tmp_path / "yadof_env/Scripts/python.exe"
    job_python = str(tmp_path / "separate/python.exe")
    calls, errors = [], []

    def manage(action, name, version):
        calls.append((action, name, version))
        if action == "remove":
            raise RuntimeError("simulated pip failure")
        return "installed"

    monkeypatch.setattr(app, "distribution_version", lambda name: "0.9.2")
    monkeypatch.setattr(package_runtime, "bundled_package_python", lambda: package_python)
    monkeypatch.setattr(package_runtime, "manage_package", manage)
    monkeypatch.setattr(messagebox, "showerror", lambda title, message, **kwargs: errors.append(message))

    root = tk.Tk()
    root.withdraw()
    try:
        admin = app.AdminApp(root, poll=False)
        assert root.title() == "Yadof 0.9.2 · 集群配置"
        assert admin.package_python == package_python
        admin.var("python_executable").set(job_python)
        admin.package_name.set("demo-package")
        admin.package_version.set("1.2.3")

        def invoke(button):
            button.invoke()
            assert admin.package_busy
            assert admin.package_install_button.instate(["disabled"])
            assert admin.package_remove_button.instate(["disabled"])
            deadline = time.monotonic() + 3
            while admin.package_busy and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            assert not admin.package_busy
            assert admin.package_remove_button.instate(["!disabled"])

        invoke(admin.package_install_button)
        assert admin.package_status.get() == "installed"
        invoke(admin.package_remove_button)
        assert errors == ["simulated pip failure"]
        assert calls == [("install", "demo-package", "1.2.3"), ("remove", "demo-package", "1.2.3")]
        assert admin.var("python_executable").get() == job_python
        assert "package_name" not in admin.get_settings().state()
    finally:
        root.destroy()

"""Python binding regressions using isolated registry keys and staged configs."""
import json
import os
from pathlib import Path
import sys
import subprocess
import time
import uuid

import pytest

from admin_tool.cluster_config import model, package_runtime, python_runtime, runtime
from admin_tool.cluster_config.app import AdminApp
from admin_tool.cluster_config.model import Settings, clean_config, default_python
from admin_tool.cluster_config.runtime import Backend, config_path
from admin_tool.cluster_config.test_config import sample


@pytest.fixture
def registry():
    import winreg
    root = winreg.HKEY_CURRENT_USER
    base = r"Software\YadofTests\\" + uuid.uuid4().hex
    yield root, base
    def remove(path):
        try:
            with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as key:
                while True:
                    try:
                        child = winreg.EnumKey(key, 0)
                    except OSError:
                        break
                    remove(path + "\\" + child)
            winreg.DeleteKey(root, path)
        except FileNotFoundError:
            pass
    remove(base)


def test_installed_default_and_old_state(tmp_path, monkeypatch):
    installed = tmp_path / "installed"
    python = installed / "yadof_env/Scripts/python.exe"
    python.parent.mkdir(parents=True)
    python.touch()
    monkeypatch.setattr(package_runtime, "__file__", str(installed / "admin_tool/cluster_config/package_runtime.py"))
    state = sample().state()
    del state["python_executable"], state["python_temp_dir"]
    restored = Settings.from_state(state)
    assert restored.python_executable == str(python)
    assert restored.port == 25564


@pytest.mark.skipif(os.name != "nt", reason="Windows drive defaults")
@pytest.mark.parametrize(("drive_type", "mounted", "expected"), [
    (1, False, None), (3, False, None), (3, True, "R:/Temp"), (4, True, None), (6, True, "R:/Temp"),
])
def test_default_job_temp_prefers_available_local_r_drive(monkeypatch, drive_type, mounted, expected):
    import ctypes

    is_dir = Path.is_dir
    monkeypatch.setattr(ctypes.windll.kernel32, "GetDriveTypeW", lambda anchor: drive_type)
    monkeypatch.setattr(Path, "is_dir", lambda path: mounted if path == Path("R:/") else is_dir(path))
    saved = sample(python_temp_dir="D:/custom-temp").state()
    assert Settings.from_state(saved).python_temp_dir == "D:/custom-temp"
    del saved["python_temp_dir"]
    fallback = str(model.DATA.parent / "YadofJobs" / "tmp")
    assert Settings.from_state(saved).python_temp_dir == (expected or fallback)


@pytest.mark.parametrize("temporary", ["relative", "D:/", 'D:/bad"$dir'])
def test_reject_unsafe_python_temp(temporary):
    with pytest.raises(ValueError):
        sample(python_temp_dir=temporary).validate_python(check_files=False)


def test_permissions_keep_job_directories_outside_runtime(tmp_path):
    prefix = tmp_path / "runtime"
    execute = tmp_path / "execute"
    info = {"prefix": str(prefix), "base_prefix": str(prefix)}
    targets = python_runtime.permission_targets(info, str(execute), str(execute / "_tmp"))
    assert {"path": str(prefix), "rights": "ReadAndExecute"} in targets
    assert {"path": str(execute / "_tmp"), "rights": "Modify"} in targets
    with pytest.raises(ValueError):
        python_runtime.permission_targets(info, str(execute), str(prefix / "tmp"))
    with pytest.raises(ValueError):
        python_runtime.permission_targets(info, "D:/", str(execute / "_tmp"))


def test_native_acl_grant_and_restore(tmp_path):
    script = tmp_path / "acl_check.ps1"
    script.write_text(r"""
param([string]$Lifecycle, [string]$Root)
. $Lifecycle
$private = New-Object Security.AccessControl.DirectorySecurity
$private.SetAccessRuleProtection($true, $false)
$owner = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
foreach ($sid in @($owner, 'S-1-5-18', 'S-1-5-32-544') | Select-Object -Unique) {
    $principal = New-Object Security.Principal.SecurityIdentifier($sid)
    $rule = New-Object Security.AccessControl.FileSystemAccessRule(
        $principal, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
    $private.AddAccessRule($rule)
}
$fixture = Join-Path $Root 'fixtures'
New-Item -Path $fixture -ItemType Directory | Out-Null
Set-Acl -LiteralPath $fixture -AclObject $private
$runtime = Join-Path $fixture 'runtime'
$work = Join-Path $fixture 'work'
New-Item -Path $runtime -ItemType Directory | Out-Null
$module = Join-Path $runtime 'module.py'
'pass' | Set-Content -LiteralPath $module
$before = (Get-Acl -LiteralPath $runtime).Sddl
Grant-PythonAccess @{path=$runtime; rights='ReadAndExecute'}
Grant-PythonAccess @{path=$work; rights='Modify'}
$runtimeRules = (Get-Acl -LiteralPath $module).GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])
$workRules = (Get-Acl -LiteralPath $work).GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])
if (-not @($runtimeRules | Where-Object {
    $_.IdentityReference.Value -eq 'S-1-5-32-545' -and
    ($_.FileSystemRights -band [Security.AccessControl.FileSystemRights]::ReadAndExecute) -eq
        [Security.AccessControl.FileSystemRights]::ReadAndExecute
}).Count) { throw 'Runtime permissions were not inherited' }
if (-not @($workRules | Where-Object {
    $_.IdentityReference.Value -eq 'S-1-5-32-545' -and
    ($_.FileSystemRights -band [Security.AccessControl.FileSystemRights]::Modify) -eq
        [Security.AccessControl.FileSystemRights]::Modify
}).Count) { throw 'Work directory Modify missing' }
'retain' | Set-Content -LiteralPath (Join-Path $work 'evidence.txt')
Restore-PythonAccess @{python_acl=@(
    @{path=$runtime; existed=$true; sddl=$before},
    @{path=$work; existed=$false; sddl=$null}
)}
if ((Get-Acl -LiteralPath $runtime).Sddl -ne $before) { throw 'Original ACL was not restored' }
if (-not (Test-Path -LiteralPath (Join-Path $work 'evidence.txt'))) { throw 'Work data was removed' }
Write-Output 'ACL grant and restore passed'
""", encoding="utf-8")
    environment = dict(os.environ)
    environment.pop("PSMODULEPATH", None)
    value = runtime.command(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                             "-File", script, "-Lifecycle", Path(runtime.__file__).with_name("lifecycle.ps1"),
                             "-Root", tmp_path], env=environment)
    assert "ACL grant and restore passed" in value


@pytest.mark.parametrize("previous", [
    '"OMP_NUM_THREADS=4 FOO=\'value with spaces\' TEMP=old TMP=older"',
    "OMP_NUM_THREADS=4;FOO=value with spaces;TEMP=old;TMP=older",
])
def test_temp_environment_preserves_existing_values(previous):
    value = python_runtime.job_environment(previous, "D:/tmp/it's shared")
    assert "OMP_NUM_THREADS=4" in value
    assert "FOO=" in value and "value with spaces" in value
    assert "TEMP=old" not in value and "TMP=older" not in value
    assert "'TEMP=D:/tmp/it''s shared'" in value


def test_registry_preserves_open_and_restores_binding(registry):
    import winreg
    root, base = registry
    with winreg.CreateKey(root, base + r"\.py") as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "Existing.Python")
    with winreg.CreateKey(root, base + r"\Existing.Python\Shell\Open\Command") as key:
        winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "existing-open")
    plan = python_runtime.registry_plan(default_python(), root=root, base=base)
    python_runtime.check_registry(plan, root=root, base=base)
    python_runtime.apply_registry(plan, root=root, base=base)
    with winreg.OpenKey(root, base + r"\Existing.Python\Shell\Yadof\Command") as key:
        assert winreg.QueryValueEx(key, "")[0] == f'"{default_python()}" -B -u "%1" %*'
    with winreg.OpenKey(root, base + r"\Existing.Python\Shell\Open\Command") as key:
        assert winreg.QueryValueEx(key, "")[0] == "existing-open"
    python_runtime.restore_registry(plan, root=root, base=base)
    with pytest.raises(FileNotFoundError):
        winreg.OpenKey(root, base + r"\Existing.Python\Shell\Yadof")
    with winreg.OpenKey(root, base + r"\.py") as key:
        assert winreg.QueryValueEx(key, "")[0] == "Existing.Python"


def test_registry_fresh_machine_and_concurrent_change(registry):
    import winreg
    root, base = registry
    plan = python_runtime.registry_plan(default_python(), root=root, base=base)
    python_runtime.apply_registry(plan, root=root, base=base)
    with pytest.raises(RuntimeError, match="其他程序修改"):
        python_runtime.check_registry(plan, root=root, base=base)
    python_runtime.restore_registry(plan, root=root, base=base)
    with pytest.raises(FileNotFoundError):
        winreg.OpenKey(root, base + r"\.py")


def test_cleanup_replaces_legacy_exe_and_keeps_native_wrapper():
    text = ("USER_JOB_WRAPPER = C:/old/yadof_job.exe\n"
            "STARTER.USER_JOB_WRAPPER = C:/old/yadof_job.exe\n"
            "SCHEDD.USER_JOB_WRAPPER = D:/native.cmd\n"
            "YADOF_READY = True\nCUSTOM = $(YADOF_READY)\n")
    cleaned = clean_config(text, python_binding=True, legacy_metadata=False)
    assert "yadof_job.exe" not in cleaned
    assert "D:/native.cmd" in cleaned
    assert "CUSTOM = $(YADOF_READY)" in cleaned


def test_configuration_lock_excludes_another_process(tmp_path):
    lock = tmp_path / "apply.lock"
    program = (
        "from pathlib import Path; import sys; "
        "from admin_tool.cluster_config.runtime import configuration_lock; "
        "context=configuration_lock(Path(sys.argv[1])); context.__enter__()"
    )
    with runtime.configuration_lock(lock):
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", "-c", program, str(lock)],
                                capture_output=True, text=True, encoding="utf-8", timeout=10)
    assert result.returncode != 0 and "另一配置窗口" in result.stderr
    with runtime.configuration_lock(lock):
        pass


def test_python_only_keeps_saved_network_and_role(tmp_path):
    root = tmp_path / "condor_config"
    root.write_text("original", encoding="utf-8")
    state = tmp_path / "state/admin_config.json"
    state.parent.mkdir()
    old_state = sample(role="submit", manager="keep-manager").state()
    state.write_text(json.dumps(old_state), encoding="utf-8")
    calls = []
    def control(action, **kwargs):
        calls.append(action)
        if action == "Snapshot":
            return '{"running":true,"startMode":"Auto","python_only":true}'
    backend = Backend(state_path=state, run=lambda *args, **kwargs: str(tmp_path / "execute"), control=control)
    backend.plan = lambda cfg, work, **kwargs: ({root: "updated"}, {root: "original"})
    cfg = sample(root_config=str(root), python_temp_dir=str(tmp_path / "execute/temporary"))
    backend.apply(cfg, python_only=True)
    updated = json.loads(state.read_text(encoding="utf-8"))
    assert updated["role"] == "submit"
    assert updated["manager"] == "keep-manager"
    assert updated["python_temp_dir"] == cfg.python_temp_dir
    assert "StartPython" in calls and "Start" not in calls


def test_python_only_native_plan_keeps_network_and_policy(tmp_path):
    import shutil
    if not shutil.which("condor_config_val"):
        pytest.skip("Native HTCondor parser unavailable")
    root = tmp_path / "condor_config"
    local = tmp_path / "condor_config.local"
    root.write_text(f"RELEASE_DIR = D:/condor\nLOCAL_DIR = D:/condor\n"
                    f"LOCAL_CONFIG_FILE = {config_path(local)}\nLOCAL_CONFIG_DIR =\n", encoding="utf-8")
    local.write_text("COLLECTOR_HOST = manager.example:19618\nSTART = False\nNUM_CPUS = 3\n"
                     'STARTER_JOB_ENVIRONMENT = "OMP_NUM_THREADS=$(NUM_CPUS)"\n'
                     "EXECUTE = D:/job-scratch\nYADOF_READY = True\nCUSTOM = $(YADOF_READY)\n"
                     "USER_JOB_WRAPPER = C:/old/yadof_job.exe\n"
                     "STARTER.USER_JOB_WRAPPER = C:/old/yadof_job.exe\n", encoding="utf-8")
    stage = tmp_path / "stage"
    stage.mkdir()
    cfg = sample(root_config=str(root), execute_dir="D:/job-scratch")
    backend = Backend()
    changes, _ = backend.plan(cfg, stage, python_only=True)
    assert "yadof_job.exe" not in changes[local.resolve()]
    env = backend.env(stage / "condor_config")
    for key, expected in (("COLLECTOR_HOST", "manager.example:19618"), ("START", "False"), ("CUSTOM", "True")):
        assert backend.run(["condor_config_val", key], env=env) == expected
    assert backend.run(["condor_config_val", "-subsystem", "STARTER", "OPEN_VERB_FOR_PY_FILES"], env=env) == "Yadof"
    raw_environment = backend.run(["condor_config_val", "-raw", "-subsystem", "STARTER",
                                   "STARTER_JOB_ENVIRONMENT"], env=env)
    assert "$(NUM_CPUS)" in raw_environment


@pytest.mark.parametrize("failure", ["PythonAcl", "StartPython"])
def test_python_only_failure_restores_files_registry_and_permissions(tmp_path, monkeypatch, registry, failure):
    root_key, base = registry
    plan = python_runtime.registry_plan(default_python(), root=root_key, base=base)
    root = tmp_path / "condor_config"
    root.write_text("original", encoding="utf-8")
    state = tmp_path / "state/admin_config.json"
    calls = []
    def control(action, **kwargs):
        calls.append(action)
        if action == "Snapshot":
            return '{"running":true,"startMode":"Auto","python_only":true,"python_acl":[]}'
        if action == failure:
            raise RuntimeError("simulated failure")
    backend = Backend(state_path=state, run=lambda *args, **kwargs: "D:/job-scratch", control=control)
    def prepare(cfg, work, **kwargs):
        (work / "python-plan.json").write_text(json.dumps({"registry": plan, "acl_targets": []}), encoding="utf-8")
        return {root: "changed"}, {root: "original"}
    monkeypatch.setattr(backend, "plan", prepare)
    for name in ("check_registry", "apply_registry", "restore_registry"):
        function = getattr(python_runtime, name)
        monkeypatch.setattr(runtime, name, lambda value, fn=function: fn(value, root=root_key, base=base))
    with pytest.raises(RuntimeError, match="原配置和服务状态已恢复"):
        backend.apply(sample(root_config=str(root)), python_only=True)
    assert root.read_text(encoding="utf-8") == "original"
    assert not state.exists()
    python_runtime.check_registry(plan, root=root_key, base=base)
    assert calls[-1] == "Restore"
    assert "Stop" not in calls and "Start" not in calls


def test_python_tab_applies_without_unfinished_network_fields(tmp_path):
    import tkinter as tk
    seen = []
    class FakeBackend:
        state_path = tmp_path / "admin_config.json"
        def apply(self, cfg, **kwargs):
            seen.append((cfg, kwargs))
            return "applied"
    root = tk.Tk()
    root.withdraw()
    try:
        app = AdminApp(root, backend=FakeBackend(), poll=False)
        app.cfg = sample()
        app.set_settings(app.cfg)
        assert len(app.tabs.tabs()) == 4
        assert app.tabs.tab(app.tabs.tabs()[1], "text") == "Python 与权限"
        app.var("port").set("unfinished")
        app.var("python_temp_dir").set(str(tmp_path / "job-temp"))
        app.python_apply_button.invoke()
        deadline = time.monotonic() + 3
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(0.01)
        assert not app.busy
        assert seen[0][1]["python_only"]
        app.closed = True
    finally:
        root.destroy()

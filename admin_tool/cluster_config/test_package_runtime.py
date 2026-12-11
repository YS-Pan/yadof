"""Package management regressions with an isolated MSI layout."""

import json
import os
import subprocess

import pytest

from admin_tool.cluster_config import package_runtime, runtime


@pytest.fixture
def bundled(tmp_path, monkeypatch):
    monkeypatch.setattr(package_runtime, "__file__",
                        str(tmp_path / "admin_tool/cluster_config/package_runtime.py"))
    executable = tmp_path / "yadof_env/Scripts/python.exe"
    executable.parent.mkdir(parents=True)
    executable.touch()
    return executable


def test_bundled_discovery_does_not_fall_back_to_host_python(bundled):
    assert package_runtime.bundled_package_python() == bundled
    conda = bundled.parent.parent / "python.exe"
    bundled.rename(conda)
    assert package_runtime.bundled_package_python() == conda
    conda.unlink()
    assert package_runtime.bundled_package_python() is None
    with pytest.raises(RuntimeError, match="MSI"):
        package_runtime.manage_package("install", "demo")


@pytest.mark.parametrize("name,version", [
    ("", None), ("--target", None), ("local/example.whl", None), ("demo[extra]", None),
    ("demo @ https://invalid/example.whl", None), ("demo", "1.*"), ("demo", ">=2"),
    ("demo", "1 --target=C:/elsewhere"), ("PIP", None), ("yadof", "0.9.2"),
])
def test_rejects_non_package_inputs_before_running_pip(monkeypatch, name, version):
    def unexpected(*args, **kwargs):
        pytest.fail("invalid input reached a subprocess")

    monkeypatch.setattr(package_runtime, "_pip", unexpected)
    with pytest.raises(ValueError):
        package_runtime.manage_package("install", name, version)


@pytest.mark.parametrize("version,requirement", [
    (None, "demo-tools"), (" v2!1.0RC1+GPU ", "demo-tools==2!1.0rc1+gpu"),
])
def test_install_runs_pip_only_in_its_bundled_prefix(bundled, monkeypatch, version, requirement):
    prefix = bundled.parent.parent
    calls = []
    for variable in ("PIP_TARGET", "PIP_PREFIX", "PIP_USER", "PIP_CONFIG_FILE", "PYTHONPATH", "PYTHONHOME"):
        monkeypatch.setenv(variable, r"C:\other-python")

    def run(argv, **kwargs):
        calls.append(argv[9:])
        assert argv[:9] == [str(bundled), "-I", "-B", "-X", "utf8", "-m", "pip",
                            "--disable-pip-version-check", "--no-input"]
        assert kwargs["cwd"] == prefix
        assert kwargs["check"] is True
        assert kwargs["env"]["PIP_CONFIG_FILE"] == os.devnull
        assert not ({"PIP_TARGET", "PIP_PREFIX", "PIP_USER", "PYTHONPATH", "PYTHONHOME"} & kwargs["env"].keys())
        with pytest.raises(RuntimeError):
            with runtime.configuration_lock(prefix / ".yadof-package.lock"):
                pytest.fail("package operation did not hold its lock")
        packages = [{"name": "Demo_Tools", "version": "2!1.0rc1+gpu"}]
        return subprocess.CompletedProcess(argv, 0, json.dumps(packages), "")

    monkeypatch.setattr(package_runtime.subprocess, "run", run)
    assert package_runtime.manage_package("install", " Demo_Tools ", version) == "已安装 demo-tools 2!1.0rc1+gpu"
    assert calls == [
        ["install", "--no-user", "--prefix", str(prefix), "--progress-bar", "off", requirement],
        ["list", "--path", str(prefix / "Lib/site-packages"), "--format=json"],
    ]
    assert os.environ["PIP_TARGET"] == r"C:\other-python"


def test_remove_checks_local_version_before_and_after_pip(bundled, monkeypatch):
    calls = []
    packages = [{"name": "Demo.Tools", "version": "2.0rc1"}]

    def pip(executable, prefix, *arguments):
        calls.append(arguments)
        if arguments[0] == "uninstall":
            packages.clear()
        return json.dumps(packages)

    monkeypatch.setattr(package_runtime, "_pip", pip)
    with pytest.raises(ValueError, match="2.0rc1"):
        package_runtime.manage_package("remove", "demo-tools", "1.9")
    assert [args[0] for args in calls] == ["list"]
    assert package_runtime.manage_package("remove", "demo-tools", "2.0RC1") == "已移除 demo-tools 2.0rc1"
    with pytest.raises(ValueError, match="未安装"):
        package_runtime.manage_package("remove", "demo-tools")
    assert [args[0] for args in calls] == ["list", "list", "uninstall", "list", "list"]
    assert calls[2] == ("uninstall", "--yes", "demo-tools")


def test_pip_error_reports_diagnostics_and_releases_lock(bundled, monkeypatch):
    def run(argv, **kwargs):
        raise subprocess.CalledProcessError(1, argv, stderr="ERROR: no matching distribution")

    monkeypatch.setattr(package_runtime.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="no matching distribution"):
        package_runtime.manage_package("install", "demo-tools")
    with runtime.configuration_lock(bundled.parent.parent / ".yadof-package.lock"):
        pass

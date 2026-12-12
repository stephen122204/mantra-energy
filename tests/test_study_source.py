"""Exercise source identity without launching any workload."""
import subprocess

import pytest

from studies.energy_diagnosis.runtime import source


def test_checkout_of_caller_cannot_supply_source_identity(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q")
    path = tmp_path / "studies/energy_diagnosis/runtime/source.py"
    path.parent.mkdir(parents=True)
    path.write_text("# fixture\n")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "commit", "--no-gpg-sign", "-qm", "Fixture")
    monkeypatch.setattr(source, "__file__", str(path))
    monkeypatch.chdir(tmp_path.parent)
    assert source.source_state(simulated=False) == (git("rev-parse", "HEAD"), False)
    path.write_text("# changed\n")
    with pytest.raises(ValueError, match="clean checkout"):
        source.source_state(simulated=False)
    assert source.source_state(simulated=True)[1] is True

    # An unpacked archive inside a different repository has no revision of its own.
    archive = tmp_path / "unpacked" / path.relative_to(tmp_path)
    archive.parent.mkdir(parents=True)
    archive.write_text("# fixture\n")
    monkeypatch.setattr(source, "__file__", str(archive))
    monkeypatch.chdir(tmp_path)
    assert source.source_state(simulated=True) == ("0" * 40, None)
    with pytest.raises(ValueError, match="Git checkout"):
        source.source_state(simulated=False)


def test_archive_fixture_does_not_require_git(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert source.source_state(simulated=True) == ("0" * 40, None)
    with pytest.raises(ValueError, match="Git checkout"):
        source.source_state(simulated=False)

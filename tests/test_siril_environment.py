from pathlib import Path

from setiastro.saspro.ops import siril_environment as env


def test_prepare_environment_is_separate_and_reused(tmp_path, monkeypatch):
    builds = []
    installs = []

    class Builder:
        def __init__(self, **kwargs):
            assert kwargs["system_site_packages"] is False

        def create(self, root):
            builds.append(Path(root))
            python = env.environment_python(Path(root))
            python.parent.mkdir(parents=True)
            python.touch()

    monkeypatch.setattr(env.venv, "EnvBuilder", Builder)
    monkeypatch.setattr(env.subprocess, "run", lambda command, **kwargs: installs.append(command))
    root = tmp_path / "siril_python"
    python = env.prepare_environment(root)
    assert python == env.environment_python(root)
    assert builds == [root]
    assert installs[0][:4] == [str(python), "-m", "pip", "install"]
    assert env.prepare_environment(root) == python
    assert len(installs) == 1

from types import SimpleNamespace
import time
import sys

import numpy as np
import pytest

from setiastro.saspro.ops.siril_compat import (
    IsolatedSirilRunner,
    SirilInterface,
    UnsupportedSirilOperation,
    run_siril_script,
    _ensure_installed,
)
from setiastro.saspro.ops import siril_compat


class Context:
    def __init__(self, image):
        self.doc = SimpleNamespace(image=image, metadata={"file_path": "/tmp/input.fits"})
        self.steps = []
        self.messages = []

    def active_document(self):
        return self.doc

    def set_image(self, image, step_name):
        self.doc.image = image
        self.steps.append(step_name)

    def log(self, message):
        self.messages.append(message)


def test_siril_pixel_layout_round_trip():
    source = np.arange(24, dtype=np.float32).reshape(2, 4, 3)
    ctx = Context(source.copy())
    siril = SirilInterface(ctx)
    assert siril.connect() is True
    pixels = siril.get_image_pixeldata()
    assert pixels.shape == (3, 2, 4)
    np.testing.assert_array_equal(pixels[1], source[:, :, 1])
    pixels += 1
    siril.set_image_pixeldata(pixels)
    np.testing.assert_array_equal(ctx.doc.image, source + 1)
    assert ctx.steps == ["Siril script"]


def test_mono_write_accepts_two_dimensional_data():
    ctx = Context(np.zeros((2, 3), dtype=np.float32))
    siril = SirilInterface(ctx)
    assert siril.set_image_pixeldata(np.ones((2, 3), dtype=np.float32)) is True
    assert ctx.doc.image.shape == (2, 3)


def test_image_file_helpers_preserve_active_document(tmp_path):
    ctx = Context(np.zeros((2, 3), dtype=np.float32))
    ctx.load_image = lambda path: (np.ones((2, 3), dtype=np.float32), None, 32, True)
    saved = []
    ctx.save_image = lambda *args, **kwargs: saved.append((args, kwargs))
    siril = SirilInterface(ctx)
    fit = siril.load_image_from_file(str(tmp_path / "source.fits"))
    assert fit.data.shape == (1, 2, 3)
    assert siril.save_image_file(fit, filename=str(tmp_path / "output.fits")) is True
    assert saved[0][0][0].shape == (2, 3)
    assert saved[0][1]["original_format"] == "fits"
    assert siril.set_image_filename("renamed.fits") is True
    assert siril.get_image_filename() == "renamed.fits"
    np.testing.assert_array_equal(ctx.doc.image, np.zeros((2, 3)))


def test_siril_script_runs_without_editing_file(tmp_path):
    script = tmp_path / "example.py"
    source = (
        "import sirilpy as s\n"
        "if __name__ == '__main__':\n"
        "    siril = s.SirilInterface()\n"
        "    siril.connect()\n"
        "    with siril.image_lock():\n"
        "        data = siril.get_image_pixeldata()\n"
        "        siril.set_image_pixeldata(data * 2)\n"
    )
    script.write_text(source)
    ctx = Context(np.ones((3, 4), dtype=np.float32))
    run_siril_script(script, ctx)
    assert script.read_text() == source
    np.testing.assert_array_equal(ctx.doc.image, np.full((3, 4), 2))


def test_siril_submodule_imports_and_connection_state(tmp_path):
    script = tmp_path / "imports.py"
    script.write_text(
        "import sirilpy as s\n"
        "from sirilpy.models import FPoint\n"
        "from sirilpy.utility import parse_fits_header\n"
        "si = s.SirilInterface()\n"
        "assert not si.connected\n"
        "si.connect()\n"
        "assert si.connected\n"
        "assert FPoint(2, 3).x == 2\n"
        "assert parse_fits_header(\"OBJECT  = 'M31'\").get('OBJECT') == 'M31'\n"
        "si.disconnect()\n"
        "assert not si.connected\n"
    )
    run_siril_script(script, Context(np.zeros((2, 2), dtype=np.float32)))


def test_regular_sequence_frame_round_trip(tmp_path):
    from astropy.io import fits

    for number in (1, 2):
        fits.writeto(tmp_path / f"light{number:05d}.fits",
                     np.full((3, 4), number, dtype=np.float32))
    (tmp_path / "light.seq").write_text(
        "S 'light' 1 2 1 5 0 5 0 0\nL 1\nI 1 1\nI 2 0\n"
    )
    ctx = Context(np.zeros((3, 4), dtype=np.float32))
    ctx.load_image = lambda path: (fits.getdata(path), fits.getheader(path))

    def save_image(image, filename, **kwargs):
        fits.writeto(filename, image, kwargs.get("original_header"))

    ctx.save_image = save_image
    siril = SirilInterface(ctx)
    assert siril.cmd("load_seq", str(tmp_path / "light.seq")) is True
    assert siril.is_sequence_loaded()
    assert siril.get_seq().number == 2
    assert siril.get_seq().selnum == 1
    assert not siril.get_seq().imgparam[1].incl
    np.testing.assert_array_equal(siril.get_seq_frame_pixeldata(0),
                                  np.ones((1, 3, 4)))
    siril.set_seq_frame_pixeldata(0, np.full((1, 3, 4), 9), prefix="out_")
    siril.set_seq_frame_pixeldata(1, np.full((1, 3, 4), 8), prefix="out_")
    assert siril.create_new_seq("out_light") is True
    assert (tmp_path / "out_light.seq").is_file()
    siril.cmd("load_seq", "out_light")
    np.testing.assert_array_equal(siril.get_seq_frame_pixeldata(0),
                                  np.full((1, 3, 4), 9))


def test_selected_sequence_is_visible_without_load_command(tmp_path, monkeypatch):
    (tmp_path / "lights.seq").write_text(
        "S 'lights' 1 1 1 5 0 5 0 0\nL 1\nI 1 1\n"
    )
    monkeypatch.setenv("SASPRO_SIRIL_SEQUENCE", str(tmp_path / "lights.seq"))
    siril = SirilInterface(Context(np.zeros((2, 2), dtype=np.float32)))
    assert siril.is_sequence_loaded()
    assert siril.get_seq().seqname == "lights"
    assert siril.get_siril_wd() == str(tmp_path)


def test_siril_command_accepts_quoted_argument_path(tmp_path):
    folder = tmp_path / "my data"
    folder.mkdir()
    siril = SirilInterface(Context(np.zeros((2, 2), dtype=np.float32)))
    assert siril.cmd("cd", f'"{folder}"') is True
    assert siril.get_siril_wd() == str(folder)


def test_unknown_command_fails_explicitly():
    siril = SirilInterface(Context(np.zeros((2, 2), dtype=np.float32)))
    with pytest.raises(UnsupportedSirilOperation, match="stack"):
        siril.cmd("stack", "sequence")


def test_dependency_check_handles_all_requested_packages():
    with pytest.raises(ImportError, match="definitely_missing_package_1246"):
        _ensure_installed("numpy", "definitely_missing_package_1246")


def test_managed_environment_installs_missing_package(monkeypatch):
    monkeypatch.setenv("SASPRO_SIRIL_MANAGED_ENV", "1")
    installed = []
    monkeypatch.setattr(siril_compat.importlib.util, "find_spec",
                        lambda name: True if installed else None)

    def fake_run(command, **kwargs):
        installed.append(command)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(siril_compat.subprocess, "run", fake_run)
    assert _ensure_installed("example-package") is True
    assert installed[0][:4] == [sys.executable, "-m", "pip", "install"]


def test_qapplication_scripts_are_rejected_before_execution(tmp_path):
    script = tmp_path / "gui.py"
    script.write_text("from PyQt6.QtWidgets import QApplication\nQApplication([])\n")
    with pytest.raises(UnsupportedSirilOperation, match="isolated runner"):
        run_siril_script(script, Context(np.zeros((2, 2), dtype=np.float32)))


def test_isolated_gui_script_updates_active_image(tmp_path, monkeypatch):
    from PyQt6.QtWidgets import QApplication

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.delenv("PYTHONPATH", raising=False)
    app = QApplication.instance() or QApplication([])
    script = tmp_path / "gui.py"
    script.write_text(
        "from PyQt6.QtWidgets import QApplication\n"
        "from PyQt6.QtCore import QTimer\n"
        "import sirilpy as s\n"
        "app = QApplication([])\n"
        "si = s.SirilInterface()\n"
        "si.connect()\n"
        "print('script started')\n"
        "si.set_image_pixeldata(si.get_image_pixeldata() + 3)\n"
        "QTimer.singleShot(0, app.quit)\n"
        "app.exec()\n"
    )
    ctx = Context(np.zeros((2, 2), dtype=np.float32))
    ctx.app = app
    finished = []
    runner = IsolatedSirilRunner(ctx, finished.append)
    runner.start(script, python_executable=sys.executable)
    deadline = time.monotonic() + 15
    while not finished and time.monotonic() < deadline:
        app.processEvents()
        time.sleep(0.01)
    assert finished == [runner]
    assert runner.process.returncode == 0
    np.testing.assert_array_equal(ctx.doc.image, np.full((2, 2), 3))
    assert "script started" in ctx.messages

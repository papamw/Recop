import os
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from recop import Recognition, Transcriber  # noqa: E402
from recop.gui import MainWindow, TranscriptionWidget  # noqa: E402

from fakes import FakeSource, ScriptedBackend  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def pump(app, cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def factory(script, tail=None):
    def make(language, device, transcript):
        return Transcriber(
            language,
            backend=ScriptedBackend(script, tail=tail),
            source=FakeSource(chunks=20, interval=0.01),
            transcript=transcript,
        )

    return make


def test_widget_shows_text_in_real_time(app, tmp_path):
    script = [
        Recognition("bonjour", final=False),
        Recognition("bonjour à tous", final=True, start=0.0, end=0.2),
        Recognition("ceci est", final=False),
    ]
    w = TranscriptionWidget(transcriber_factory=factory(script, Recognition("ceci est un test", final=True)))
    partials = []
    w.partialChanged.connect(partials.append)

    w.start()
    assert pump(app, lambda: "Bonjour à tous." in w.view.toPlainText())
    assert pump(app, lambda: "ceci est …" in w.view.toPlainText())  # phrase provisoire affichée
    w.stop()
    assert pump(app, lambda: not w.is_listening and "Ceci est un test." in w.view.toPlainText())
    app.processEvents()

    text = w.view.toPlainText()
    assert "[00:00:00]  Bonjour à tous." in text
    assert "…" not in text  # le provisoire a été remplacé par le texte final
    assert "bonjour" in partials
    assert w.has_unsaved_text

    out = w.save(tmp_path / "t.txt")
    assert "Ceci est un test." in out.read_text(encoding="utf-8")
    assert not w.has_unsaved_text

    w.set_show_timestamps(False)
    assert w.view.toPlainText() == "Bonjour à tous. Ceci est un test."
    w.shutdown()


def test_main_window_builds(app):
    win = MainWindow(transcriber_factory=factory([]))
    win.show()
    app.processEvents()
    titles = [a.text() for a in win.menuBar().actions()]
    assert titles == ["&Fichier", "&Affichage", "&Modèle", "&Aide"]
    win.widget._dirty = False
    win.close()

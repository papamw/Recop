"""Fenêtre principale de l'application de bureau Recop."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox

from .. import __version__
from .widget import TranscriptionWidget

FILTERS = {
    "Texte formaté (*.txt)": "txt",
    "Markdown (*.md)": "md",
    "Sous-titres SRT (*.srt)": "srt",
}


class MainWindow(QMainWindow):
    def __init__(self, transcriber_factory=None) -> None:
        super().__init__()
        self.setWindowTitle("Recop — Transcription vocale")
        self.resize(820, 600)
        self.settings = QSettings("Recop", "Recop")

        self.widget = TranscriptionWidget(
            self,
            language=self.settings.value("language", "fr"),
            model_path=self.settings.value("model_path", "") or None,
            transcriber_factory=transcriber_factory,
        )
        self.setCentralWidget(self.widget)
        self.widget.errorOccurred.connect(self._show_error)
        self._build_menus()

    def _action(self, menu, text, slot, shortcut=None, checkable=False, checked=False):
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        if checkable:
            a.setCheckable(True)
            a.setChecked(checked)
            a.toggled.connect(slot)
        else:
            a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _build_menus(self) -> None:
        mb = self.menuBar()
        f = mb.addMenu("&Fichier")
        self._action(f, "Démarrer / arrêter l'écoute", self.widget.toggle, "Ctrl+R")
        f.addSeparator()
        self._action(f, "&Enregistrer sous…", self.save_as, QKeySequence.Save)
        self._action(f, "Copier tout le texte", self.copy_all, "Ctrl+Shift+C")
        self._action(f, "&Effacer la transcription", self.clear, "Ctrl+Shift+Del")
        f.addSeparator()
        self._action(f, "&Quitter", self.close, QKeySequence.Quit)

        v = mb.addMenu("&Affichage")
        ts = self.settings.value("timestamps", True, type=bool)
        sp = self.settings.value("spoken_punctuation", True, type=bool)
        self._action(v, "Horodatage des phrases", self._set_timestamps, checkable=True, checked=ts)
        self._action(v, "Ponctuation dictée (« virgule », « point »…)", self._set_punct, checkable=True, checked=sp)
        v.addSeparator()
        self._action(v, "Agrandir le texte", lambda: self.widget.set_text_size(+2), QKeySequence.ZoomIn)
        self._action(v, "Réduire le texte", lambda: self.widget.set_text_size(-2), QKeySequence.ZoomOut)
        self.widget.set_show_timestamps(ts)
        self.widget.set_spoken_punctuation(sp)

        m = mb.addMenu("&Modèle")
        self._action(m, "Choisir un dossier de modèle Vosk…", self.choose_model)
        self._action(m, "Modèle automatique (selon la langue)", lambda: self._set_model(None))

        h = mb.addMenu("&Aide")
        self._action(h, "À propos de Recop", self.about)

    # ---------------------------------------------------------------- actions
    def _set_timestamps(self, on: bool) -> None:
        self.settings.setValue("timestamps", on)
        self.widget.set_show_timestamps(on)

    def _set_punct(self, on: bool) -> None:
        self.settings.setValue("spoken_punctuation", on)
        self.widget.set_spoken_punctuation(on)

    def _set_model(self, path) -> None:
        self.settings.setValue("model_path", path or "")
        self.widget.set_model_path(path)
        self.statusBar().showMessage(f"Modèle : {path or 'automatique'}", 5000)

    def choose_model(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Dossier d'un modèle Vosk décompressé")
        if path:
            self._set_model(path)

    def save_as(self) -> bool:
        if not len(self.widget.transcript):
            QMessageBox.information(self, "Recop", "Il n'y a encore rien à enregistrer.")
            return False
        folder = self.settings.value("last_dir", str(Path.home()))
        default = str(Path(folder) / f"recop-{datetime.now():%Y-%m-%d_%H-%M}.txt")
        path, chosen = QFileDialog.getSaveFileName(self, "Enregistrer la transcription", default, ";;".join(FILTERS))
        if not path:
            return False
        fmt = Path(path).suffix.lstrip(".").lower()
        if fmt not in FILTERS.values():
            fmt = FILTERS.get(chosen, "txt")
            path = str(Path(path).with_suffix("." + fmt))
        try:
            out = self.widget.save(path, fmt=fmt)
        except OSError as exc:
            self._show_error(f"Impossible d'enregistrer : {exc}")
            return False
        self.settings.setValue("last_dir", str(out.parent))
        self.statusBar().showMessage(f"Enregistré : {out}", 8000)
        return True

    def copy_all(self) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(self.widget.transcript.plain_text())
        self.statusBar().showMessage("Texte copié dans le presse-papiers.", 4000)

    def clear(self) -> None:
        if len(self.widget.transcript) and QMessageBox.question(
            self, "Recop", "Effacer toute la transcription ?"
        ) != QMessageBox.Yes:
            return
        self.widget.clear()

    def about(self) -> None:
        QMessageBox.about(
            self,
            "À propos de Recop",
            f"<b>Recop</b> {__version__}<br><br>"
            "Transforme en texte, en temps réel, les paroles captées par le micro.<br>"
            "Reconnaissance hors ligne avec Vosk.",
        )

    def _show_error(self, msg: str) -> None:
        QMessageBox.warning(self, "Recop", msg)

    def closeEvent(self, event) -> None:
        if self.widget.has_unsaved_text:
            choice = QMessageBox.question(
                self,
                "Recop",
                "La transcription n'a pas été enregistrée. L'enregistrer avant de quitter ?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if choice == QMessageBox.Cancel or (choice == QMessageBox.Save and not self.save_as()):
                event.ignore()
                return
        self.settings.setValue("language", self.widget.language)
        self.widget.shutdown()
        event.accept()

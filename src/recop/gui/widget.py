"""Widget Qt réutilisable : affiche en temps réel le texte entendu par le micro."""

from __future__ import annotations

from typing import Callable, Optional

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..engine import State, Transcriber
from ..transcript import Segment, Transcript

LANGUAGES = [
    ("fr", "Français"),
    ("en", "English"),
    ("es", "Español"),
    ("de", "Deutsch"),
    ("it", "Italiano"),
    ("pt", "Português"),
    ("nl", "Nederlands"),
    ("ru", "Русский"),
    ("ar", "العربية"),
]

STATE_LABELS = {
    State.IDLE: "Prêt.",
    State.LOADING: "Chargement du modèle de reconnaissance… (téléchargé au premier lancement)",
    State.LISTENING: "Écoute en cours… parlez.",
    State.STOPPING: "Arrêt…",
    State.ERROR: "Erreur.",
}

# Signature d'une fabrique de moteur : (langue, micro, transcription) -> Transcriber
TranscriberFactory = Callable[[str, Optional[int], Transcript], Transcriber]


class _Bridge(QObject):
    """Relaye les callbacks du thread de travail vers le thread de l'interface."""

    partial = Signal(str)
    segment = Signal(object)
    level = Signal(float)
    state = Signal(object)
    error = Signal(object)


def _clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


class TranscriptionWidget(QWidget):
    """Composant de transcription en temps réel.

    Signaux : ``segmentAdded(Segment)``, ``partialChanged(str)``,
    ``listeningChanged(bool)``, ``errorOccurred(str)``.
    """

    segmentAdded = Signal(object)
    partialChanged = Signal(str)
    listeningChanged = Signal(bool)
    errorOccurred = Signal(str)

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        language: str = "fr",
        model_path: Optional[str] = None,
        show_controls: bool = True,
        transcriber_factory: Optional[TranscriberFactory] = None,
    ) -> None:
        super().__init__(parent)
        self._model_path = model_path
        self._factory = transcriber_factory
        self._transcriber: Optional[Transcriber] = None
        self._transcriber_key = None
        self._transcript = Transcript(language=language)
        self._show_timestamps = True
        self._spoken_punctuation = True
        self._partial_pos = 0
        self._dirty = False

        self._bridge = _Bridge(self)
        self._bridge.partial.connect(self._on_partial)
        self._bridge.segment.connect(self._on_segment)
        self._bridge.level.connect(lambda v: self.level_bar.setValue(int(v * 100)))
        self._bridge.state.connect(self._on_state)
        self._bridge.error.connect(self._on_error)

        self._build_ui(language)
        self.controls.setVisible(show_controls)

    # ------------------------------------------------------------------ UI
    def _build_ui(self, language: str) -> None:
        self.lang_combo = QComboBox()
        for code, name in LANGUAGES:
            self.lang_combo.addItem(name, code)
        idx = self.lang_combo.findData(language)
        self.lang_combo.setCurrentIndex(max(0, idx))
        self.lang_combo.currentIndexChanged.connect(
            lambda: setattr(self._transcript, "language", self.language)
        )

        self.device_combo = QComboBox()
        self.device_combo.addItem("Micro par défaut", None)
        self.refresh_devices()

        self.toggle_btn = QPushButton("●  Démarrer l'écoute")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setMinimumHeight(36)
        self.toggle_btn.clicked.connect(self.toggle)

        self.level_bar = QProgressBar()
        self.level_bar.setRange(0, 100)
        self.level_bar.setTextVisible(False)
        self.level_bar.setFixedWidth(90)
        self.level_bar.setFixedHeight(10)
        self.level_bar.setToolTip("Niveau du micro")

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.addWidget(QLabel("Langue :"))
        top.addWidget(self.lang_combo)
        top.addWidget(QLabel("Micro :"))
        top.addWidget(self.device_combo, 1)
        top.addWidget(self.level_bar)
        top.addWidget(self.toggle_btn)
        self.controls = QWidget()
        self.controls.setLayout(top)

        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.view.setPlaceholderText("Le texte entendu s'affichera ici en temps réel…")
        font = self.view.font()
        font.setPointSize(max(font.pointSize(), 10) + 3)
        self.view.setFont(font)

        self.status = QLabel(STATE_LABELS[State.IDLE])
        self.status.setStyleSheet("color: palette(mid);")

        layout = QVBoxLayout(self)
        layout.addWidget(self.controls)
        layout.addWidget(self.view, 1)
        layout.addWidget(self.status)

        self._fmt_final = QTextCharFormat()
        self._fmt_time = QTextCharFormat()
        self._fmt_time.setForeground(QColor("#8b949e"))
        self._fmt_time.setFontPointSize(font.pointSize() - 3)
        self._fmt_partial = QTextCharFormat()
        self._fmt_partial.setForeground(QColor("#8b949e"))
        self._fmt_partial.setFontItalic(True)

    def refresh_devices(self) -> None:
        """Remplit la liste des micros (ignorée si PortAudio est indisponible)."""
        current = self.device_combo.currentData()
        while self.device_combo.count() > 1:
            self.device_combo.removeItem(1)
        try:
            from ..audio import list_input_devices

            for d in list_input_devices():
                self.device_combo.addItem(d["name"], d["index"])
        except Exception:
            pass
        idx = self.device_combo.findData(current)
        self.device_combo.setCurrentIndex(max(0, idx))

    # ----------------------------------------------------------- propriétés
    @property
    def language(self) -> str:
        return self.lang_combo.currentData()

    @property
    def transcript(self) -> Transcript:
        return self._transcript

    @property
    def is_listening(self) -> bool:
        return bool(self._transcriber and self._transcriber.is_running)

    @property
    def has_unsaved_text(self) -> bool:
        return self._dirty and len(self._transcript) > 0

    def mark_saved(self) -> None:
        self._dirty = False

    def set_model_path(self, path: Optional[str]) -> None:
        self._model_path = path or None
        self._transcriber_key = None  # force le rechargement

    def set_show_timestamps(self, on: bool) -> None:
        self._show_timestamps = on
        self._rerender()

    def set_spoken_punctuation(self, on: bool) -> None:
        self._spoken_punctuation = on
        if self._transcriber:
            self._transcriber.spoken_punctuation = on

    def set_text_size(self, delta: int) -> None:
        f = self.view.font()
        f.setPointSize(min(48, max(8, f.pointSize() + delta)))
        self.view.setFont(f)
        self._fmt_time.setFontPointSize(f.pointSize() - 3)
        self._rerender()

    # -------------------------------------------------------------- actions
    def toggle(self) -> None:
        self.stop() if self.is_listening else self.start()

    def start(self) -> None:
        if self.is_listening:
            return
        key = (self.language, self.device_combo.currentData(), self._model_path)
        if self._transcriber is None or key != self._transcriber_key:
            self._transcriber = self._make_transcriber(*key)
            self._transcriber_key = key
        else:
            self._transcriber._offset = self._transcript.duration
        self._transcriber.spoken_punctuation = self._spoken_punctuation
        self._transcriber.start()

    def stop(self) -> None:
        if self._transcriber:
            self._transcriber.stop(wait=False)

    def clear(self) -> None:
        self._transcript.clear()
        self._dirty = False
        self._rerender()

    def save(self, path, fmt: Optional[str] = None):
        """Enregistre la transcription (.txt formaté, .md ou .srt)."""
        out = self._transcript.save(path, fmt=fmt, timestamps=self._show_timestamps)
        self._dirty = False
        return out

    def shutdown(self) -> None:
        """À appeler avant de fermer l'application hôte."""
        if self._transcriber:
            self._transcriber.stop(wait=True)

    def _make_transcriber(self, language: str, device, model_path) -> Transcriber:
        b = self._bridge
        callbacks = dict(
            on_partial=b.partial.emit,
            on_segment=b.segment.emit,
            on_level=b.level.emit,
            on_state=b.state.emit,
            on_error=b.error.emit,
        )
        if self._factory:
            t = self._factory(language, device, self._transcript)
            for name, cb in callbacks.items():
                setattr(t, name, cb)
            return t
        return Transcriber(
            language,
            device=device,
            model_path=model_path,
            transcript=self._transcript,
            **callbacks,
        )

    # ------------------------------------------------------------ affichage
    def _cursor_at_partial(self) -> QTextCursor:
        c = QTextCursor(self.view.document())
        c.setPosition(min(self._partial_pos, self.view.document().characterCount() - 1))
        c.movePosition(QTextCursor.End, QTextCursor.KeepAnchor)
        c.removeSelectedText()
        return c

    def _append_segment(self, c: QTextCursor, seg: Segment) -> None:
        if self._show_timestamps:
            if not c.atStart():
                c.insertBlock()
            c.insertText(f"[{_clock(seg.start)}]  ", self._fmt_time)
            c.insertText(seg.text, self._fmt_final)
        else:
            if not c.atStart() and not self.view.document().toPlainText().endswith(("\n", " ")):
                c.insertText(" ", self._fmt_final)
            c.insertText(seg.text, self._fmt_final)

    def _scroll_to_end(self) -> None:
        sb = self.view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_partial(self, text: str) -> None:
        c = self._cursor_at_partial()
        if text:
            if not c.atStart():
                c.insertText("\n" if self._show_timestamps else " ", self._fmt_partial)
            c.insertText(text + " …", self._fmt_partial)
        self._scroll_to_end()
        self.partialChanged.emit(text)

    def _on_segment(self, seg: Segment) -> None:
        c = self._cursor_at_partial()
        self._append_segment(c, seg)
        self._partial_pos = c.position()
        self._dirty = True
        self._scroll_to_end()
        self.segmentAdded.emit(seg)

    def _rerender(self) -> None:
        self.view.clear()
        c = QTextCursor(self.view.document())
        for seg in self._transcript.segments:
            self._append_segment(c, seg)
        self._partial_pos = c.position()
        self._scroll_to_end()

    def _on_state(self, state: State) -> None:
        listening = state in (State.LOADING, State.LISTENING)
        self.status.setText(STATE_LABELS.get(state, ""))
        self.toggle_btn.setChecked(listening)
        self.toggle_btn.setText("■  Arrêter l'écoute" if listening else "●  Démarrer l'écoute")
        self.toggle_btn.setStyleSheet("background:#d1242f;color:white;font-weight:600;" if listening else "")
        for w in (self.lang_combo, self.device_combo):
            w.setEnabled(not listening and state != State.STOPPING)
        if state in (State.IDLE, State.ERROR):
            self.level_bar.setValue(0)
        if state in (State.LISTENING, State.IDLE):
            self.listeningChanged.emit(state == State.LISTENING)

    def _on_error(self, exc: Exception) -> None:
        msg = str(exc) or exc.__class__.__name__
        if "PortAudio" in msg or "device" in msg.lower():
            msg = f"Micro inaccessible : {msg}"
        self.status.setText(f"Erreur : {msg}")
        self._transcriber_key = None
        self.errorOccurred.emit(msg)

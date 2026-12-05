"""Moteur de transcription en temps réel, indépendant de toute interface graphique."""

from __future__ import annotations

import enum
import queue
import threading
from typing import Callable, Optional

from .audio import AudioSource, MicrophoneSource, rms_level
from .backends import Recognition, SpeechBackend, VoskBackend
from .text_format import format_sentence
from .transcript import Segment, Transcript


class State(enum.Enum):
    IDLE = "idle"
    LOADING = "loading"      # chargement / téléchargement du modèle
    LISTENING = "listening"
    STOPPING = "stopping"
    ERROR = "error"


class Transcriber:
    """Écoute une source audio et produit du texte en continu.

    Les callbacks sont appelés depuis un thread de travail : dans une application
    graphique, relayez-les vers le thread de l'interface (voir ``recop.gui``).

    :param transcript: transcription à compléter (par défaut : une nouvelle).
    :param on_partial: ``f(texte)`` — phrase en cours, mise à jour en continu.
    :param on_segment: ``f(Segment)`` — phrase terminée et mise en forme.
    :param on_level:   ``f(niveau 0..1)`` — niveau du micro.
    :param on_state:   ``f(State)`` — changement d'état.
    :param on_error:   ``f(Exception)``.
    """

    def __init__(
        self,
        language: str = "fr",
        *,
        backend: Optional[SpeechBackend] = None,
        source: Optional[AudioSource] = None,
        device=None,
        model_path: Optional[str] = None,
        spoken_punctuation: bool = True,
        transcript: Optional[Transcript] = None,
        on_partial: Optional[Callable[[str], None]] = None,
        on_segment: Optional[Callable[[Segment], None]] = None,
        on_level: Optional[Callable[[float], None]] = None,
        on_state: Optional[Callable[[State], None]] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
    ) -> None:
        self.language = language
        self.backend = backend or VoskBackend(language=language, model_path=model_path)
        self.source = source or MicrophoneSource(device=device, sample_rate=self.backend.sample_rate)
        self.spoken_punctuation = spoken_punctuation
        # Une transcription existante peut être reprise : les horodatages continuent.
        self.transcript = transcript if transcript is not None else Transcript(language=language)
        self.on_partial = on_partial
        self.on_segment = on_segment
        self.on_level = on_level
        self.on_state = on_state
        self.on_error = on_error

        self._queue: "queue.Queue[Optional[bytes]]" = queue.Queue()
        self._thread: Optional[threading.Thread] = None
        self._state = State.IDLE
        self._samples = 0          # échantillons traités depuis start()
        self._offset = self.transcript.duration  # durée déjà transcrite (horodatage continu)
        self._utterance_start: Optional[float] = None

    # --- API publique ---
    @property
    def state(self) -> State:
        return self._state

    @property
    def is_running(self) -> bool:
        return self._state in (State.LOADING, State.LISTENING)

    def start(self) -> None:
        """Démarre l'écoute (non bloquant)."""
        if self._thread and self._thread.is_alive():
            return
        self._queue = queue.Queue()
        self._samples = 0
        self._utterance_start = None
        self._thread = threading.Thread(target=self._run, name="recop-worker", daemon=True)
        self._thread.start()

    def stop(self, wait: bool = True) -> None:
        """Arrête l'écoute ; la phrase en cours est finalisée."""
        if not self._thread:
            return
        if self._state == State.LISTENING:
            self._set_state(State.STOPPING)
        self._queue.put(None)
        if wait and threading.current_thread() is not self._thread:
            self._thread.join(timeout=10)

    def feed(self, pcm: bytes) -> None:
        """Injecte de l'audio (PCM 16 bits mono) : utile si l'hôte capture lui-même le son."""
        self._queue.put(pcm)

    def clear(self) -> None:
        self.transcript.clear()
        self._offset = 0.0

    # --- interne ---
    def _set_state(self, state: State) -> None:
        self._state = state
        self._emit(self.on_state, state)

    @staticmethod
    def _emit(cb, *args) -> None:
        if cb is not None:
            try:
                cb(*args)
            except Exception:  # un callback hôte défaillant ne doit pas tuer l'écoute
                import traceback

                traceback.print_exc()

    def _run(self) -> None:
        source_started = False
        try:
            self._set_state(State.LOADING)
            self.backend.load()
            self.source.start(self._queue.put)
            source_started = True
            self._set_state(State.LISTENING)

            while True:
                pcm = self._queue.get()
                if pcm is None:
                    break
                self._process(pcm)

            if source_started:
                self.source.stop()
                source_started = False
            # vide ce qui restait dans la file, puis finalise la dernière phrase
            while not self._queue.empty():
                pcm = self._queue.get_nowait()
                if pcm:
                    self._process(pcm)
            self._handle(self.backend.flush())
        except Exception as exc:  # micro absent, modèle introuvable…
            self._set_state(State.ERROR)
            self._emit(self.on_error, exc)
        finally:
            if source_started:
                try:
                    self.source.stop()
                except Exception:
                    pass
            self._offset += self._samples / self.backend.sample_rate
            self._emit(self.on_partial, "")
            if self._state != State.ERROR:
                self._set_state(State.IDLE)

    def _now(self) -> float:
        return self._samples / self.backend.sample_rate

    def _process(self, pcm: bytes) -> None:
        self._samples += len(pcm) // 2
        self._emit(self.on_level, rms_level(pcm))
        self._handle(self.backend.accept(pcm))

    def _handle(self, rec: Optional[Recognition]) -> None:
        if rec is None:
            return
        if not rec.final:
            if self._utterance_start is None:
                self._utterance_start = max(0.0, self._now() - 0.5)
            self._emit(self.on_partial, rec.text)
            return

        start = rec.start if rec.start is not None else (self._utterance_start or self._now())
        end = rec.end if rec.end is not None else self._now()
        self._utterance_start = None
        text = format_sentence(rec.text, self.language, self.spoken_punctuation)
        self._emit(self.on_partial, "")
        if not text:
            return
        seg = Segment(text=text, start=self._offset + start, end=self._offset + end)
        self.transcript.add(seg)
        self._emit(self.on_segment, seg)

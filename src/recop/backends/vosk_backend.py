"""Moteur Vosk : reconnaissance hors ligne, en continu, sur CPU."""

from __future__ import annotations

import json
import os
from typing import Optional

from .base import Recognition, SpeechBackend

# Codes de langue Recop → codes des modèles Vosk téléchargeables automatiquement.
VOSK_LANGS = {
    "fr": "fr",
    "en": "en-us",
    "es": "es",
    "de": "de",
    "it": "it",
    "pt": "pt",
    "nl": "nl",
    "ru": "ru",
    "ar": "ar",
}


class VoskBackend(SpeechBackend):
    """Utilise `Vosk <https://alphacephei.com/vosk/>`_.

    - ``model_path`` : dossier d'un modèle Vosk décompressé (prioritaire) ;
    - sinon la variable d'environnement ``RECOP_MODEL_PATH`` ;
    - sinon le petit modèle de ``language`` est téléchargé automatiquement
      au premier lancement (dans ``~/.cache/vosk``).
    """

    def __init__(self, language: str = "fr", model_path: Optional[str] = None, sample_rate: int = 16000):
        self.language = language
        self.model_path = model_path or os.environ.get("RECOP_MODEL_PATH") or None
        self.sample_rate = sample_rate
        self._model = None
        self._rec = None

    def load(self) -> None:
        import vosk

        vosk.SetLogLevel(-1)
        if self._model is None:
            if self.model_path:
                self._model = vosk.Model(model_path=self.model_path)
            else:
                lang = VOSK_LANGS.get(self.language, self.language)
                self._model = vosk.Model(lang=lang)
        self.reset()

    def reset(self) -> None:
        if self._model is None:
            return
        import vosk

        self._rec = vosk.KaldiRecognizer(self._model, self.sample_rate)
        self._rec.SetWords(True)

    def accept(self, pcm: bytes) -> Optional[Recognition]:
        if self._rec.AcceptWaveform(pcm):
            return self._final(self._rec.Result())
        partial = json.loads(self._rec.PartialResult()).get("partial", "")
        return Recognition(partial, final=False) if partial else None

    def flush(self) -> Optional[Recognition]:
        if self._rec is None:
            return None
        return self._final(self._rec.FinalResult())

    @staticmethod
    def _final(raw: str) -> Optional[Recognition]:
        data = json.loads(raw)
        text = data.get("text", "").strip()
        if not text:
            return None
        words = data.get("result") or []
        start = words[0]["start"] if words else None
        end = words[-1]["end"] if words else None
        return Recognition(text, final=True, start=start, end=end)

"""Faux moteur et fausse source audio pour tester sans micro ni modèle."""

import threading
import time
from typing import List, Optional

from recop import AudioSource, Recognition, SpeechBackend

CHUNK = b"\x00\x10" * 1600  # 0,1 s de signal à 16 kHz


class ScriptedBackend(SpeechBackend):
    """Renvoie, à chaque bloc audio, l'événement suivant du scénario."""

    def __init__(self, script: List[Optional[Recognition]], tail: Optional[Recognition] = None):
        self.script = list(script)
        self.tail = tail
        self.loaded = False

    def load(self):
        self.loaded = True

    def accept(self, pcm):
        return self.script.pop(0) if self.script else None

    def flush(self):
        tail, self.tail = self.tail, None
        return tail


class FakeSource(AudioSource):
    def __init__(self, chunks: int, interval: float = 0.005):
        self.chunks = chunks
        self.interval = interval
        self._stop = threading.Event()

    def start(self, callback):
        self._stop.clear()

        def run():
            for _ in range(self.chunks):
                if self._stop.is_set():
                    return
                callback(CHUNK)
                time.sleep(self.interval)

        threading.Thread(target=run, daemon=True).start()

    def stop(self):
        self._stop.set()


class BrokenSource(AudioSource):
    def start(self, callback):
        raise OSError("PortAudio library not found")

    def stop(self):
        pass

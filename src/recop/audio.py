"""Sources audio : le micro par défaut, ou n'importe quelle source fournie par l'application hôte."""

from __future__ import annotations

import array
import math
from abc import ABC, abstractmethod
from typing import Callable, List, Optional, Union

# Callback appelé avec un bloc PCM 16 bits mono little-endian.
PcmCallback = Callable[[bytes], None]


class AudioSource(ABC):
    """Interface d'une source audio : PCM 16 bits, mono, à ``sample_rate`` Hz."""

    sample_rate: int = 16000

    @abstractmethod
    def start(self, callback: PcmCallback) -> None:
        """Commence à envoyer des blocs PCM à ``callback`` (depuis n'importe quel thread)."""

    @abstractmethod
    def stop(self) -> None:
        """Arrête la capture."""


def rms_level(pcm: bytes) -> float:
    """Niveau sonore d'un bloc PCM 16 bits, normalisé entre 0 et 1."""
    samples = array.array("h")
    samples.frombytes(pcm[: len(pcm) - len(pcm) % 2])
    if not samples:
        return 0.0
    mean_sq = sum(s * s for s in samples) / len(samples)
    return min(1.0, math.sqrt(mean_sq) / 32768.0 * 4)  # ×4 : rend la voix normale bien visible


def list_input_devices() -> List[dict]:
    """Liste les périphériques d'entrée audio : ``[{"index": int, "name": str}, ...]``."""
    import sounddevice as sd  # import paresseux : PortAudio n'est requis que pour le micro

    return [
        {"index": i, "name": d["name"]}
        for i, d in enumerate(sd.query_devices())
        if d.get("max_input_channels", 0) > 0
    ]


class MicrophoneSource(AudioSource):
    """Capture le micro via ``sounddevice`` (PortAudio)."""

    def __init__(
        self,
        device: Optional[Union[int, str]] = None,
        sample_rate: int = 16000,
        block_ms: int = 200,
    ) -> None:
        self.device = device
        self.sample_rate = sample_rate
        self.block_size = int(sample_rate * block_ms / 1000)
        self._stream = None

    def start(self, callback: PcmCallback) -> None:
        import sounddevice as sd

        def _on_audio(indata, frames, time_info, status):  # thread PortAudio
            callback(bytes(indata))

        self._stream = sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=self.block_size,
            device=self.device,
            dtype="int16",
            channels=1,
            callback=_on_audio,
        )
        self._stream.start()

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

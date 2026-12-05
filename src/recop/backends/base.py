from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class Recognition:
    """Résultat produit par un moteur à partir d'un bloc audio.

    ``final=False`` : hypothèse provisoire (texte en cours d'écoute, peut encore changer).
    ``final=True``  : phrase terminée. ``start``/``end`` sont en secondes depuis le début
    de l'écoute, si le moteur sait les fournir.
    """

    text: str
    final: bool
    start: Optional[float] = None
    end: Optional[float] = None


class SpeechBackend(ABC):
    """Interface à implémenter pour brancher un autre moteur (Whisper, service cloud…)."""

    sample_rate: int = 16000

    def load(self) -> None:
        """Charge le modèle (peut être long). Appelé dans le thread de travail."""

    @abstractmethod
    def accept(self, pcm: bytes) -> Optional[Recognition]:
        """Reçoit un bloc PCM 16 bits mono et renvoie un résultat partiel ou final."""

    @abstractmethod
    def flush(self) -> Optional[Recognition]:
        """Termine la phrase en cours (fin de l'écoute) et renvoie le résultat final."""

    def reset(self) -> None:
        """Repart de zéro pour une nouvelle écoute."""

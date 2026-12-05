"""Moteurs de reconnaissance vocale interchangeables."""

from .base import Recognition, SpeechBackend
from .vosk_backend import VoskBackend

__all__ = ["Recognition", "SpeechBackend", "VoskBackend"]

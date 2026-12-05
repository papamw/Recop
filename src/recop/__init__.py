"""Recop — transcription vocale en temps réel.

Le cœur (ce module) ne dépend d'aucune interface graphique et peut être
intégré dans n'importe quelle application Python::

    from recop import Transcriber

    t = Transcriber(language="fr",
                    on_partial=lambda txt: print("…", txt),
                    on_segment=lambda seg: print(seg.text))
    t.start()
    ...
    t.stop()
    t.transcript.save("notes.txt")

L'interface graphique Qt se trouve dans :mod:`recop.gui` (extra ``[gui]``).
"""

from .audio import AudioSource, MicrophoneSource, list_input_devices
from .backends import Recognition, SpeechBackend, VoskBackend
from .engine import State, Transcriber
from .text_format import format_sentence
from .transcript import Segment, Transcript

__version__ = "0.1.0"

__all__ = [
    "AudioSource",
    "MicrophoneSource",
    "list_input_devices",
    "Recognition",
    "SpeechBackend",
    "VoskBackend",
    "State",
    "Transcriber",
    "format_sentence",
    "Segment",
    "Transcript",
    "__version__",
]

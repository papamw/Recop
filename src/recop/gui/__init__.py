"""Interface graphique Qt (PySide6) de Recop.

- :class:`TranscriptionWidget` : composant à intégrer dans n'importe quelle application Qt ;
- :class:`MainWindow` : l'application de bureau complète.
"""

from .main_window import MainWindow
from .widget import TranscriptionWidget

__all__ = ["MainWindow", "TranscriptionWidget"]

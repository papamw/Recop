"""Exemple : intégrer le widget Recop dans une autre application Qt."""

import sys

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QSplitter, QTextEdit

from recop.gui import TranscriptionWidget


class MonApplication(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mon application + Recop")

        self.recop = TranscriptionWidget(language="fr")
        self.notes = QTextEdit(placeholderText="Les phrases dictées sont aussi ajoutées ici…")

        # Réagir à chaque phrase terminée
        self.recop.segmentAdded.connect(lambda seg: self.notes.append(seg.text))
        self.recop.errorOccurred.connect(lambda msg: self.statusBar().showMessage(msg))

        split = QSplitter()
        split.addWidget(self.recop)
        split.addWidget(self.notes)
        self.setCentralWidget(split)
        self.statusBar().addWidget(QLabel("Exemple d'intégration"))
        self.resize(1100, 600)

    def closeEvent(self, event):
        self.recop.shutdown()
        self.recop.save("transcription.txt")
        super().closeEvent(event)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    w = MonApplication()
    w.show()
    sys.exit(app.exec())

"""Exemple : utiliser le moteur Recop sans interface graphique."""

import time

from recop import Transcriber


def nouvelle_phrase(segment):
    print(f"[{segment.start:6.1f} s] {segment.text}")


t = Transcriber(
    language="fr",
    on_partial=lambda texte: texte and print("   …", texte, end="\r"),
    on_segment=nouvelle_phrase,
    on_error=lambda e: print("Erreur :", e),
)

t.start()
print("Parlez pendant 30 secondes…")
time.sleep(30)
t.stop()

t.transcript.save("transcription.txt")  # texte formaté horodaté
t.transcript.save("transcription.md")   # Markdown
t.transcript.save("transcription.srt")  # sous-titres
print(t.transcript.to_text())

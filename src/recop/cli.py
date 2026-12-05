"""Mode console : ``recop-cli --lang fr --output notes.txt``."""

from __future__ import annotations

import argparse
import sys
import time

from .audio import list_input_devices
from .engine import State, Transcriber


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="recop-cli", description="Transcription vocale en temps réel (console).")
    p.add_argument("--lang", default="fr", help="langue (fr, en, es, de, it, pt…)")
    p.add_argument("--model", help="dossier d'un modèle Vosk")
    p.add_argument("--device", type=int, help="index du micro (voir --list-devices)")
    p.add_argument("--output", "-o", help="fichier de sortie (.txt, .md ou .srt)")
    p.add_argument("--no-timestamps", action="store_true", help="pas d'horodatage dans le fichier")
    p.add_argument("--list-devices", action="store_true", help="liste les micros puis quitte")
    args = p.parse_args(argv)

    if args.list_devices:
        for d in list_input_devices():
            print(f"{d['index']:3d}  {d['name']}")
        return 0

    def on_partial(text: str) -> None:
        sys.stdout.write("\r\033[K" + (f"… {text}" if text else ""))
        sys.stdout.flush()

    def on_segment(seg) -> None:
        sys.stdout.write(f"\r\033[K{seg.text}\n")
        sys.stdout.flush()

    errors = []
    t = Transcriber(
        args.lang,
        model_path=args.model,
        device=args.device,
        on_partial=on_partial,
        on_segment=on_segment,
        on_state=lambda s: s == State.LOADING and print("Chargement du modèle…", file=sys.stderr),
        on_error=errors.append,
    )
    t.start()
    print("Écoute en cours — Ctrl+C pour arrêter.", file=sys.stderr)
    try:
        while t._thread is not None and t._thread.is_alive():  # s'arrête seul en cas d'erreur
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    t.stop()
    if errors:
        print(f"Erreur : {errors[0]}", file=sys.stderr)
        return 1
    if args.output:
        path = t.transcript.save(args.output, timestamps=not args.no_timestamps)
        print(f"Enregistré dans {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

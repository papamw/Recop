"""Mise en forme des phrases reconnues : ponctuation dictée, majuscules, point final."""

from __future__ import annotations

import re

# Commandes de ponctuation dictées (« virgule », « point d'interrogation », « à la ligne »…).
# L'ordre compte : les expressions longues avant les courtes.
_SPOKEN = [
    (r"point d'interrogation|question mark", "?"),
    (r"point d'exclamation|exclamation mark|exclamation point", "!"),
    (r"points de suspension", "…"),
    (r"point virgule|point-virgule|semicolon", ";"),
    (r"deux points|deux-points|colon", ":"),
    (r"virgule|comma", ","),
    (r"nouveau paragraphe|new paragraph", "\n\n"),
    (r"à la ligne|nouvelle ligne|new line", "\n"),
    (r"point final|full stop|period", "."),
    # « point » seul, sauf dans « point de vue », « à ce point », « au point », « le point »…
    (r"(?<!ce )(?<!au )(?<!le )(?<!un )(?<!du )(?<!mis )point(?!\s+(?:de|d'|du|des|sur|par)\b)", "."),
]
_SPOKEN_RE = [(re.compile(rf"\s*\b(?:{pat})\b\s*", re.IGNORECASE), rep) for pat, rep in _SPOKEN]
_TERMINAL = ("." , "?", "!", "…", ":", "\n")


def _apply_spoken_punctuation(text: str) -> str:
    for rx, rep in _SPOKEN_RE:
        if rep.startswith("\n"):
            text = rx.sub(rep, text)
        else:
            text = rx.sub(rep + " ", text)
    return text


def _capitalize_sentences(text: str) -> str:
    def up(m: re.Match) -> str:
        return m.group(1) + m.group(2).upper()

    text = re.sub(r"^(\s*)(\w)", up, text)
    return re.sub(r"([.?!…]\s+|\n\s*)(\w)", up, text)


def format_sentence(text: str, language: str = "fr", spoken_punctuation: bool = True) -> str:
    """Transforme le texte brut du moteur en phrase lisible.

    >>> format_sentence("bonjour virgule comment ça va point d'interrogation")
    'Bonjour, comment ça va ?'
    """
    text = " ".join(text.split()) if "\n" not in text else text.strip()
    if not text:
        return ""
    if spoken_punctuation:
        text = _apply_spoken_punctuation(text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text).strip(" ")
    text = re.sub(r" ([,.;:?!…])", r"\1", text)  # pas d'espace avant la ponctuation…
    if language.startswith("fr"):  # …sauf en français : espace avant ; : ? !
        text = re.sub(r"(?<=\S)([;:?!])", r" \1", text)
    text = _capitalize_sentences(text)
    if not text.rstrip(" ").endswith(_TERMINAL) and not text.endswith(","):
        text = text.rstrip() + "."
    elif text.endswith(","):
        text = text[:-1] + "."
    return text.strip(" ")

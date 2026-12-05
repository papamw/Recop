"""Transcription accumulée et export en fichiers texte formatés (.txt, .md, .srt)."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Union


@dataclass
class Segment:
    """Une phrase reconnue. ``start``/``end`` : secondes depuis le début de la session."""

    text: str
    start: float
    end: float
    timestamp: datetime = field(default_factory=datetime.now)


def _clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def _srt_clock(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    return f"{ms // 3_600_000:02d}:{ms % 3_600_000 // 60_000:02d}:{ms % 60_000 // 1000:02d},{ms % 1000:03d}"


class Transcript:
    """Liste des phrases d'une session, avec export. Sûr entre threads."""

    FORMATS = ("txt", "md", "srt")

    def __init__(self, language: str = "fr", title: str = "Transcription Recop"):
        self.language = language
        self.title = title
        self.started_at = datetime.now()
        self._segments: List[Segment] = []
        self._lock = threading.Lock()

    # --- contenu ---
    def add(self, segment: Segment) -> None:
        with self._lock:
            self._segments.append(segment)

    def clear(self) -> None:
        with self._lock:
            self._segments.clear()
            self.started_at = datetime.now()

    @property
    def segments(self) -> List[Segment]:
        with self._lock:
            return list(self._segments)

    def __len__(self) -> int:
        return len(self._segments)

    @property
    def duration(self) -> float:
        segs = self.segments
        return segs[-1].end if segs else 0.0

    def plain_text(self) -> str:
        """Texte continu, sans en-tête ni horodatage."""
        out = ""
        for seg in self.segments:
            if out and not out.endswith("\n"):
                out += " "
            out += seg.text
        return out

    # --- exports ---
    def _header_lines(self) -> List[str]:
        return [
            f"Date     : {self.started_at:%d/%m/%Y %H:%M}",
            f"Durée    : {_clock(self.duration)}",
            f"Langue   : {self.language}",
            f"Phrases  : {len(self.segments)}",
        ]

    def to_text(self, timestamps: bool = True, header: bool = True) -> str:
        """Fichier texte formaté : en-tête, puis une phrase par ligne, horodatée."""
        lines: List[str] = []
        if header:
            lines += [self.title, "=" * len(self.title), *self._header_lines(), "", "-" * 60, ""]
        if timestamps:
            for seg in self.segments:
                body = seg.text.replace("\n", "\n" + " " * 11)
                lines.append(f"[{_clock(seg.start)}] {body}")
        else:
            lines.append(self.plain_text())
        return "\n".join(lines).rstrip() + "\n"

    def to_markdown(self, timestamps: bool = True) -> str:
        lines = [f"# {self.title}", ""]
        lines += [f"- **{l.split(':', 1)[0].strip()}** :{l.split(':', 1)[1]}" for l in self._header_lines()]
        lines += ["", "---", ""]
        if timestamps:
            for seg in self.segments:
                lines += [f"`{_clock(seg.start)}` {seg.text}", ""]
        else:
            lines += [self.plain_text(), ""]
        return "\n".join(lines).rstrip() + "\n"

    def to_srt(self) -> str:
        blocks = []
        for i, seg in enumerate(self.segments, 1):
            end = seg.end if seg.end > seg.start else seg.start + 2
            blocks.append(f"{i}\n{_srt_clock(seg.start)} --> {_srt_clock(end)}\n{seg.text}\n")
        return "\n".join(blocks)

    def render(self, fmt: str = "txt", timestamps: bool = True) -> str:
        fmt = fmt.lower().lstrip(".")
        if fmt == "txt":
            return self.to_text(timestamps=timestamps)
        if fmt == "md":
            return self.to_markdown(timestamps=timestamps)
        if fmt == "srt":
            return self.to_srt()
        raise ValueError(f"Format inconnu : {fmt!r} (attendu : {', '.join(self.FORMATS)})")

    def save(self, path: Union[str, Path], fmt: Optional[str] = None, timestamps: bool = True) -> Path:
        """Enregistre en UTF-8. Le format est déduit de l'extension si ``fmt`` est omis."""
        path = Path(path)
        fmt = fmt or (path.suffix.lstrip(".") or "txt")
        if not path.suffix:
            path = path.with_suffix("." + fmt)
        path.write_text(self.render(fmt, timestamps=timestamps), encoding="utf-8")
        return path

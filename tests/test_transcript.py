import pytest

from recop import Segment, Transcript


@pytest.fixture
def transcript():
    t = Transcript(language="fr")
    t.add(Segment("Bonjour à tous.", 1.2, 2.5))
    t.add(Segment("Voici la deuxième phrase.", 65.0, 68.4))
    return t


def test_txt_is_formatted(transcript):
    txt = transcript.to_text()
    assert txt.startswith("Transcription Recop\n===================\n")
    assert "Langue   : fr" in txt
    assert "Durée    : 00:01:08" in txt
    assert "[00:00:01] Bonjour à tous." in txt
    assert "[00:01:05] Voici la deuxième phrase." in txt


def test_txt_without_timestamps(transcript):
    txt = transcript.to_text(timestamps=False)
    assert "Bonjour à tous. Voici la deuxième phrase." in txt
    assert "[00:" not in txt


def test_markdown(transcript):
    md = transcript.to_markdown()
    assert md.startswith("# Transcription Recop")
    assert "`00:01:05` Voici la deuxième phrase." in md


def test_srt(transcript):
    srt = transcript.to_srt()
    assert srt.startswith("1\n00:00:01,200 --> 00:00:02,500\nBonjour à tous.\n")
    assert "2\n00:01:05,000 --> 00:01:08,400" in srt


def test_save_infers_format(tmp_path, transcript):
    out = transcript.save(tmp_path / "notes.md")
    assert out.read_text(encoding="utf-8").startswith("# Transcription Recop")
    out = transcript.save(tmp_path / "notes")  # sans extension → .txt
    assert out.name == "notes.txt"


def test_unknown_format(transcript):
    with pytest.raises(ValueError):
        transcript.render("pdf")

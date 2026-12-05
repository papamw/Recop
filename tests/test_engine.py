import time

from recop import Recognition, State, Transcriber

from fakes import BrokenSource, FakeSource, ScriptedBackend


def wait_until(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.01)
    return False


def test_partial_then_final_segments():
    script = [
        Recognition("bonjour", final=False),
        Recognition("bonjour tout", final=False),
        Recognition("bonjour tout le monde", final=True, start=0.1, end=0.3),
        None,
        Recognition("deuxième", final=False),
    ]
    partials, segments, states = [], [], []
    t = Transcriber(
        "fr",
        backend=ScriptedBackend(script, tail=Recognition("deuxième phrase", final=True)),
        source=FakeSource(chunks=10),
        on_partial=partials.append,
        on_segment=segments.append,
        on_state=states.append,
    )
    t.start()
    assert wait_until(lambda: len(segments) == 1)
    t.stop()

    assert [s.text for s in segments] == ["Bonjour tout le monde.", "Deuxième phrase."]
    assert "bonjour tout" in partials
    assert partials[-1] == ""  # la phrase provisoire est effacée à la fin
    assert segments[0].start == 0.1
    assert segments[1].start >= 0.3  # horodatage déduit de l'audio traité
    assert states[0] == State.LOADING and State.LISTENING in states and states[-1] == State.IDLE
    assert len(t.transcript) == 2


def test_timestamps_continue_across_sessions():
    t = Transcriber("fr", backend=ScriptedBackend([]), source=FakeSource(chunks=5))
    t.start()
    time.sleep(0.2)
    t.stop()
    first_offset = t._offset
    assert first_offset > 0
    t.backend.tail = Recognition("encore", final=True, start=0.0, end=0.1)
    t.start()
    time.sleep(0.05)
    t.stop()
    assert t.transcript.segments[-1].start >= first_offset


def test_feed_external_audio():
    segments = []

    class Silent(FakeSource):
        def __init__(self):
            super().__init__(chunks=0)

    t = Transcriber(
        "fr",
        backend=ScriptedBackend([Recognition("injecté", final=True)]),
        source=Silent(),
        on_segment=segments.append,
    )
    t.start()
    assert wait_until(lambda: t.state == State.LISTENING)
    t.feed(b"\x00\x00" * 1600)
    assert wait_until(lambda: segments)
    t.stop()
    assert segments[0].text == "Injecté."


def test_error_reported():
    errors, states = [], []
    t = Transcriber(
        "fr",
        backend=ScriptedBackend([]),
        source=BrokenSource(),
        on_error=errors.append,
        on_state=states.append,
    )
    t.start()
    assert wait_until(lambda: errors)
    t.stop()
    assert "PortAudio" in str(errors[0])
    assert t.state == State.ERROR


def test_failing_callback_does_not_stop_listening():
    def boom(_):
        raise RuntimeError("bug de l'hôte")

    t = Transcriber(
        "fr",
        backend=ScriptedBackend([Recognition("a", final=True), Recognition("b", final=True)]),
        source=FakeSource(chunks=5),
        on_segment=boom,
    )
    t.start()
    assert wait_until(lambda: len(t.transcript) == 2)
    t.stop()

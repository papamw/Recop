from recop import format_sentence


def test_capitalize_and_period():
    assert format_sentence("bonjour tout le monde") == "Bonjour tout le monde."


def test_spoken_punctuation_french():
    assert format_sentence("bonjour virgule comment ça va point d'interrogation") == "Bonjour, comment ça va ?"


def test_spoken_punctuation_sentences_capitalized():
    assert format_sentence("il pleut point je reste ici") == "Il pleut. Je reste ici."


def test_new_line():
    assert format_sentence("première ligne à la ligne deuxième ligne") == "Première ligne\nDeuxième ligne."


def test_english_spacing():
    out = format_sentence("hello comma how are you question mark", language="en")
    assert out == "Hello, how are you?"


def test_disable_spoken_punctuation():
    assert format_sentence("une virgule", spoken_punctuation=False) == "Une virgule."


def test_empty():
    assert format_sentence("   ") == ""


def test_point_as_word_is_kept():
    assert format_sentence("c'est mon point de vue") == "C'est mon point de vue."
    assert format_sentence("je suis fatigué à ce point") == "Je suis fatigué à ce point."

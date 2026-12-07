import pytest

from app.stt import Heard, _needs_urdu_retry


@pytest.mark.parametrize("text,detected", [
    ("恨之地界。", "en"),        # Whisper hallucinated Chinese for "Haan ji, theek hai"
    ("हाँ जी ठीक है", "ur"),     # Urdu written in Devanagari
    ("کچھ", None),              # language Whisper couldn't name
    ("you", "en"),              # Whisper's stock guess for an Urdu question it couldn't make out
    ("Thanks for watching!", "en"),
])
def test_wrong_script_or_unknown_language_is_retried_as_urdu(text, detected):
    assert _needs_urdu_retry(text, detected)


@pytest.mark.parametrize("text,detected", [
    ("Hanji Thikar.", "en"),
    ("جی ہاں، کر دیں۔", "ur"),
    ("My number is 0301 6159800.", "en"),
    ("Café – “okay”", "en"),
    ("Thank you", "en"),        # a real answer (it means yes), not a hallucination
    ("Are you there?", "en"),
    ("", None),
])
def test_normal_transcripts_are_kept(text, detected):
    assert not _needs_urdu_retry(text, detected)


def test_heard_is_a_string_that_remembers_its_language():
    heard = Heard("جی ہاں", "ur")
    assert heard == "جی ہاں" and heard.language == "ur" and heard.split() == ["جی", "ہاں"]

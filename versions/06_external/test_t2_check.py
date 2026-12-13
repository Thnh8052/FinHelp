"""Tests for t2_check.probe_text: which question text is matched against the PDF pages."""
from t2_check import probe_text


def test_finqa_uses_pre_and_post_text():
    assert probe_text({"pre_text": "a", "post_text": "b", "context": "c"}) == "a b"


def test_tatdqa_without_pre_post_uses_context():
    assert probe_text({"context": "only context"}) == "only context"

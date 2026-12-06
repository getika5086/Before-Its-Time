import json
from pathlib import Path

import pytest

from bit.grounding import grounded, normalize
from bit.judge import check_model, judge_patents, judge_sentence, load_judge_config, pick_sentences

CFG = load_judge_config()


class FakeOllama:
    def __init__(self, digest=CFG.digest):
        self._digest, self.calls = digest, []

    def digest(self, model):
        return self._digest

    def chat_json(self, model, system, user, schema, temperature, seed):
        self.calls.append(user)
        yes = "too expensive" in user
        return {"reason": "r", "verdict": "yes" if yes else "no",
                "type": "cost" if yes else "none", "what_was_limited": "batteries" if yes else ""}


def test_check_model_rejects_changed_digest():
    with pytest.raises(SystemExit, match="digest changed"):
        check_model(FakeOllama(digest="0" * 64), CFG)
    check_model(FakeOllama(), CFG)


def test_pick_sentences_dedupes_and_prefers_scored_types():
    hits = [{"type": "general_limit", "sentence": "a"}, {"type": "size_weight", "sentence": "b"},
            {"type": "cost", "sentence": "c"}, {"type": "cost", "sentence": "c"}]
    assert [h["sentence"] for h in pick_sentences(hits, 2)] == ["c", "b"]


def test_judge_sentence_caches(tmp_path):
    client = FakeOllama()
    a = judge_sentence(client, CFG, tmp_path, "1", "T", "Cells are too expensive.")
    b = judge_sentence(client, CFG, tmp_path, "1", "T", "Cells are too expensive.")
    assert a["verdict"] == b["verdict"] == "yes"
    assert b["cached"] and len(client.calls) == 1


def test_errors_are_not_cached(tmp_path):
    class Broken(FakeOllama):
        def chat_json(self, *a, **k):
            raise ValueError("bad json")
    r = judge_sentence(Broken(), CFG, tmp_path, "1", "T", "x")
    assert r["verdict"] == "error"
    assert not list(tmp_path.rglob("*.json"))


def test_judge_patents_passes_on_any_yes(tmp_path):
    cands = [
        {"patent": "1", "grant_year": 1999, "class": "H01M",
         "hits": [{"type": "cost", "sentence": "Cells are too expensive."}, {"type": "storage", "sentence": "Memory is limited."}]},
        {"patent": "2", "grant_year": 2013, "class": "G06F", "hits": [{"type": "storage", "sentence": "Memory is limited."}]},
    ]
    res = judge_patents(FakeOllama(), CFG, tmp_path, cands, {"1": "Battery pack"})
    assert [r["passed"] for r in res] == [True, False]
    assert res[0]["title"] == "Battery pack"
    assert res[0]["judgments"][0]["what_was_limited"] == "batteries"


@pytest.mark.parametrize("quote, source", [
    ("the cells are “too expensive”", 'The cells are "too expensive" today.'),
    ("support member 120 is attached", "The support member120is attached to the frame."),
    ("the controller draws power", "the con- troller draws power"),
    ("costs  are   HIGH", "Costs are high."),
])
def test_grounding_normalization(quote, source):
    assert grounded(quote, normalize(source))


def test_grounding_rejects_paraphrase():
    assert not grounded("the cells cost too much", normalize("The cells are too expensive."))

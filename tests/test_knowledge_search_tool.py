"""knowledge_search hands back whole passages on request, and says when it has cut one.

Run: .venv/bin/python -m pytest tests/test_knowledge_search_tool.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import stella_server

LONG = "The Server. " + "x" * 2000 + " END OF PASSAGE"


def _row(**over):
    row = {"text": LONG, "author": "Richard Rudd", "title": "Genius", "tier": 2, "layer": "archetypal",
           "tradition": "gene_keys", "section": "The Sphere Of Your Life's Work", "chunk_id": "gene_keys_genius_0035",
           "match": "hybrid", "score": 0.03, "tags": None}
    row.update(over)
    return row


def _patch(monkeypatch, rows, seen=None):
    def fake(**kwargs):
        if seen is not None:
            seen.update(kwargs)
        return rows
    monkeypatch.setattr(stella_server, "_knowledge_query_neo4j", fake)


def test_full_returns_the_whole_passage(monkeypatch):
    _patch(monkeypatch, [_row()])
    out = stella_server.knowledge_search("line 4 life's work", full=True)
    assert "END OF PASSAGE" in out and LONG in out


def test_a_cut_passage_says_so_and_names_its_id(monkeypatch):
    _patch(monkeypatch, [_row()])
    out = stella_server.knowledge_search("line 4 life's work")
    assert "END OF PASSAGE" not in out
    assert "gene_keys_genius_0035" in out
    assert f"of {len(LONG)}" in out and "knowledge_passage" in out


def test_a_short_passage_is_not_marked_as_cut(monkeypatch):
    _patch(monkeypatch, [_row(text="short and whole")])
    out = stella_server.knowledge_search("anything")
    assert "short and whole" in out and "knowledge_passage" not in out


def test_hexagram_and_section_reach_the_search(monkeypatch):
    seen = {}
    _patch(monkeypatch, [_row()], seen)
    stella_server.knowledge_search("repressive nature", hexagram=33, section="Shadow")
    assert seen["hexagram"] == 33 and seen["section"] == "Shadow"
    seen.clear()
    stella_server.knowledge_search_json("repressive nature", hexagram=33, section="Shadow")
    assert seen["hexagram"] == 33 and seen["section"] == "Shadow"


def test_a_bad_hexagram_is_an_answer_not_a_crash(monkeypatch):
    out = stella_server.knowledge_search("anything", hexagram=65)
    assert "1 to 64" in out


def test_knowledge_passage_joins_the_chunks_in_order(monkeypatch):
    rows = [_row(chunk_id="a", text="first half,", chunk_index=4), _row(chunk_id="b", text="second half.", chunk_index=5)]
    monkeypatch.setattr(stella_server, "_knowledge_passage", lambda chunk_id, before, after: rows)
    out = stella_server.knowledge_passage("a", after=1)
    assert out.index("first half,") < out.index("second half.")
    assert "[a]" in out and "[b]" in out


def test_knowledge_passage_unknown_id(monkeypatch):
    monkeypatch.setattr(stella_server, "_knowledge_passage", lambda chunk_id, before, after: [])
    assert "No passage" in stella_server.knowledge_passage("nope")

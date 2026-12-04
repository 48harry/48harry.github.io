import json
from pathlib import Path

import pytest

import paper_sources as ps
from paper_sources import (parse_arxiv_meta, parse_figures, parse_hf_day,
                           venue_from_comment)

FIX = Path(__file__).parent / "fixtures"


def load(name):
    text = (FIX / name).read_text(encoding="utf-8")
    return json.loads(text) if name.endswith(".json") else text


def test_parse_hf_day():
    items = parse_hf_day(load("hf_day.json"))
    assert items[0]["id"] == "2612.04123" and isinstance(items[0]["upvotes"], int) and items[0]["day"] == "2026-12-04"


def test_parse_arxiv_meta():
    m = parse_arxiv_meta(load("arxiv_meta.xml"))
    assert m["id"] == "2407.04620" and m["title"].startswith("Learning to (Learn at Test Time)") and len(m["authors"]) > 3
    assert m["published"] == "2024-07-05"


def test_venue_from_comment():
    assert venue_from_comment("Accepted at NeurIPS 2025 (spotlight)") == "NeurIPS 2025"
    assert venue_from_comment("23 pages, 9 figures") is None
    assert venue_from_comment(None) is None
    assert venue_from_comment("to appear in ICLR") == "ICLR"


def test_parse_figures():
    figs = parse_figures(load("arxiv_html.html"), "https://arxiv.org/html/2612.04123")
    assert [f["n"] for f in figs] == [1, 2, 3, 4]
    assert figs[0]["src"] == "https://arxiv.org/html/2612.04123v1/ape-arch.png"
    assert not figs[0]["caption"].startswith("Figure")
    assert figs[0]["caption"].startswith("APE represents")
    assert figs[1]["src"].endswith("/a.png")
    assert figs[3] == {"n": 4, "src": "https://arxiv.org/html/2612.04123v1/pa.png",
                       "caption": "Outer caption for both panels."}
    assert figs[2]["src"].endswith("/c.svg") and figs[2]["caption"] == "Model f works."


def test_download_too_large(monkeypatch):
    class R:
        headers = {}
        content = b"x" * 11

        def raise_for_status(self):
            pass

    monkeypatch.setattr(ps.requests, "get", lambda *a, **k: R())
    with pytest.raises(ValueError, match="too large"):
        ps.download("http://x/y", 10)

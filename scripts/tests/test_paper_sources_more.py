"""paper_sources: HF 하루 목록, 메타 폴백 실패, 그림 파싱의 남은 갈래."""
from datetime import date
from types import SimpleNamespace

import pytest

import paper_sources as ps


def test_fetch_hf_day_passes_date(monkeypatch):
    seen = {}

    def fake_get(url, params=None):
        seen.update(url=url, params=params)
        return SimpleNamespace(json=lambda: [{"paper": {"id": "2612.00001v2", "upvotes": "3"}}])

    monkeypatch.setattr(ps, "_get", fake_get)
    got = ps.fetch_hf_day(date(2026, 12, 4))
    assert seen["params"] == {"date": "2026-12-04", "limit": 100}
    assert got[0]["id"] == "2612.00001" and got[0]["upvotes"] == 3


def test_parse_arxiv_meta_without_entry():
    with pytest.raises(ValueError, match="no entry"):
        ps.parse_arxiv_meta('<feed xmlns="http://www.w3.org/2005/Atom"></feed>')


def test_arxiv_meta_raises_when_hf_has_no_title(monkeypatch):
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    calls = []

    def fake_get(url, params=None):
        calls.append(url)
        if "export.arxiv.org" in url:
            raise RuntimeError("arXiv 막힘")
        return SimpleNamespace(json=lambda: {"id": "2612.00001", "title": ""})

    monkeypatch.setattr(ps, "_get", fake_get)
    with pytest.raises(RuntimeError, match="arXiv 막힘"):
        ps.fetch_arxiv_meta("2612.00001")
    assert len(calls) == 2


def test_parse_figures_skips_figures_without_image_or_figure_caption():
    page = """<html><body>
    <figure class="ltx_figure"><figcaption>Figure 1: 그림 없음</figcaption></figure>
    <figure class="ltx_figure"><img src="t.png"/>
      <figcaption>Table 2: 표</figcaption>
      <figure class="ltx_figure"><figcaption>(a) panel</figcaption></figure>
    </figure>
    <figure class="ltx_figure"><img src="ok.png"/><figcaption>Figure 3. 됨</figcaption></figure>
    </body></html>"""
    assert ps.parse_figures(page, "https://arxiv.org/html/1") == [
        {"n": 3, "src": "https://arxiv.org/html/ok.png", "caption": "됨"}]


def test_fetch_figures(monkeypatch):
    page = '<figure class="ltx_figure"><img src="1/a.png"/><figcaption>Figure 1: A</figcaption></figure>'
    monkeypatch.setattr(ps, "_get", lambda url: SimpleNamespace(text=page))
    assert ps.fetch_figures("2612.00001")[0]["src"] == "https://arxiv.org/html/1/a.png"

    def boom(url):
        raise RuntimeError("404")

    monkeypatch.setattr(ps, "_get", boom)
    assert ps.fetch_figures("2612.00001") == []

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


class FakeResp:
    def __init__(self, status=200, body=b"", headers=None, json_data=None):
        self.status_code, self.body, self.headers, self.json_data = status, body, headers or {}, json_data
        self.text = body.decode("utf-8", "replace")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise ps.requests.HTTPError(f"{self.status_code} Client Error")

    def iter_content(self, n):
        for i in range(0, len(self.body), n):
            yield self.body[i:i + n]

    def json(self):
        return self.json_data

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def fake_get(monkeypatch, responses):
    calls = []

    def get(url, **k):
        calls.append(url)
        return responses.pop(0)

    monkeypatch.setattr(ps.requests, "get", get)
    monkeypatch.setattr(ps.time, "sleep", lambda s: None)
    return calls


def test_download_too_large(monkeypatch):
    fake_get(monkeypatch, [FakeResp(body=b"x" * 11)])
    with pytest.raises(ps.TooLarge, match="too large"):
        ps.download("http://x/y", 10)
    fake_get(monkeypatch, [FakeResp(body=b"x", headers={"Content-Length": "99"})])
    with pytest.raises(ps.TooLarge):
        ps.download("http://x/y", 10)


def test_get_retries_429_then_succeeds(monkeypatch):
    calls = fake_get(monkeypatch, [FakeResp(429, headers={"Retry-After": "5"}), FakeResp(503), FakeResp(body=b"ok")])
    assert ps.download("http://x/y", 10) == b"ok"
    assert len(calls) == 3


def test_get_gives_up_after_three_429(monkeypatch):
    fake_get(monkeypatch, [FakeResp(429), FakeResp(429), FakeResp(429)])
    with pytest.raises(ps.requests.HTTPError, match="429"):
        ps.download("http://x/y", 10)


def test_arxiv_meta_falls_back_to_hugging_face(monkeypatch):
    hf = {"id": "2612.05086", "title": "A  Paper", "authors": [{"name": "Kim A"}, {"name": "Lee  B"}],
          "publishedAt": "2026-12-04T17:00:00.000Z"}
    calls = fake_get(monkeypatch, [FakeResp(429)] * 3 + [FakeResp(json_data=hf)])
    meta = ps.fetch_arxiv_meta("2612.05086")
    assert meta == {"id": "2612.05086", "title": "A Paper", "authors": ["Kim A", "Lee B"],
                    "published": "2026-12-04", "comment": None}
    assert calls[-1] == "https://huggingface.co/api/papers/2612.05086"


def test_arxiv_meta_raises_arxiv_error_when_both_fail(monkeypatch):
    fake_get(monkeypatch, [FakeResp(429)] * 3 + [FakeResp(404)])
    with pytest.raises(ps.requests.HTTPError, match="429"):
        ps.fetch_arxiv_meta("2612.05086")

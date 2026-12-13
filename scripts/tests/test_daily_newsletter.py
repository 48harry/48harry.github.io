"""daily_newsletter: HN 수집·글 정리·키워드·저장. 네트워크와 Gemini 는 가짜로 바꾼다."""
import json
import logging
from types import SimpleNamespace

import pytest

import daily_newsletter as dn

POST = """---
layout: post
title: "오늘의 테크"
date: 2020-01-01 00:00:00 +0900
categories: [Tech, News]
keywords: ["Rust", "없는말"]
---
도입부

### Rust 2.0 출시
- Rust 컴파일러가 빨라짐

### 오늘의 명언
- Rust 는 여기 있어도 키워드 범위 아님
"""


class FakeResp:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def test_fetch_hacker_news_keeps_stories_with_url(monkeypatch):
    items = {
        1: {"type": "story", "url": "https://a", "title": "A", "score": 5},
        2: {"type": "job", "url": "https://b", "title": "B"},
        3: None,
        4: {"type": "story", "title": "Ask HN"},
        5: {"type": "story", "url": "https://c", "title": "C"},
        6: {"type": "story", "url": "https://d", "title": "D"},
    }

    def fake_get(url, timeout):
        if url.endswith("topstories.json"):
            return FakeResp(list(items))
        return FakeResp(items[int(url.rsplit("/", 1)[1].split(".")[0])])

    monkeypatch.setattr(dn.requests, "get", fake_get)
    got = dn.fetch_hacker_news(top_n=2)
    assert got == [{"title": "A", "url": "https://a", "score": 5}, {"title": "C", "url": "https://c", "score": 0}]


def test_fetch_hacker_news_stops_when_list_runs_out(monkeypatch):
    monkeypatch.setattr(dn.requests, "get", lambda url, timeout: FakeResp([] if "top" in url else None))
    assert dn.fetch_hacker_news() == []


def test_fetch_quote(monkeypatch):
    monkeypatch.setattr(dn.requests, "get", lambda url, timeout: FakeResp([{"q": "Q", "a": "A"}]))
    assert dn.fetch_quote() == '"Q" - A'
    monkeypatch.setattr(dn.requests, "get", lambda url, timeout: FakeResp([]))
    assert "Dijkstra" in dn.fetch_quote()


def test_generate_blog_post_normalizes_gemini_output(monkeypatch):
    seen = {}

    def fake_call(client, prompt):
        seen["prompt"] = prompt
        return "```markdown\n" + POST + "```"

    monkeypatch.setattr(dn, "call_gemini", fake_call)
    out = dn.generate_blog_post("c", [{"title": "T", "url": "https://t", "score": 1}], "명언")
    assert out.startswith("---\nlayout: post") and f"date: {dn.datetime_jekyll}" in out and "```" not in out
    assert "제목: T / URL: https://t / 점수: 1" in seen["prompt"] and "명언" in seen["prompt"]


def test_normalize_post_adds_missing_date_and_rejects_bad_front():
    out = dn.normalize_post('---\ntitle: "x"\n---\n본문')
    assert out == f'---\ntitle: "x"\ndate: {dn.datetime_jekyll}\n---\n본문'
    with pytest.raises(ValueError, match="front matter"):
        dn.normalize_post("그냥 글")
    with pytest.raises(ValueError):
        dn.normalize_post("---\nlayout: post\n---\n제목 없음")


def test_normalize_post_fence_without_closing():
    assert dn.normalize_post('```\n---\ntitle: "x"\ndate: 1\n---\nb').endswith("---\nb")


def test_news_items_skips_quote_section():
    _, body = dn.split_post(POST)
    assert dn.news_items(body) == ["### Rust 2.0 출시\n- Rust 컴파일러가 빨라짐"]


@pytest.mark.parametrize("front,expected", [
    ('keywords: ["A", 1, "B"]', ["A", "B"]),
    ("keywords: [A, B]", []),
    ("tags: [x]", []),
])
def test_current_keywords(front, expected):
    assert dn.current_keywords(front) == expected


def test_pick_keywords_filters_and_caps():
    items = ["### a\nRust Go Zig Java Kotlin Swift Scala"]
    cands = [1, "  ", "x" * 41, "C#", "Rust", "rust", "Python", "Go", "Zig", "Java", "Kotlin", "Swift"]
    assert dn.pick_keywords(items, cands) == ["Rust", "Go", "Zig", "Java", "Kotlin"]


def test_set_keywords_replaces_or_appends():
    out = dn.set_keywords(POST, ["Rust"])
    assert 'keywords: ["Rust"]' in out and "없는말" not in out
    out = dn.set_keywords('---\ntitle: "x"\ntags:\n  - a\n---\nb', ["Go"])
    assert out == '---\ntitle: "x"\ntags:\n  - a\nkeywords: ["Go"]\n---\nb'


def test_extract_keywords_uses_gemini_pick(monkeypatch):
    monkeypatch.setattr(dn, "call_gemini", lambda *a, **k: json.dumps(["컴파일러", "Rust", "없음"]))
    assert 'keywords: ["컴파일러", "Rust"]' in dn.extract_keywords("c", POST)


@pytest.mark.parametrize("answer", ['{"a": 1}', "not json", "[]"])
def test_extract_keywords_falls_back_to_original(monkeypatch, answer, caplog):
    monkeypatch.setattr(dn, "call_gemini", lambda *a, **k: answer)
    with caplog.at_level(logging.INFO):
        out = dn.extract_keywords("c", POST)
    assert 'keywords: ["Rust"]' in out and "기존 키워드" in caplog.text


def test_extract_keywords_keeps_post_when_nothing_usable(monkeypatch):
    monkeypatch.setattr(dn, "call_gemini", lambda *a, **k: "[]")
    post = POST.replace('keywords: ["Rust", "없는말"]', 'keywords: ["없는말"]')
    assert dn.extract_keywords("c", post) == post


def test_save_blog_post_dry_run_and_write(tmp_path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRY_RUN", "true")
    with caplog.at_level(logging.INFO):
        dn.save_blog_post("내용")
    assert "내용" in caplog.text and not (tmp_path / "_posts").exists()
    monkeypatch.setenv("DRY_RUN", "false")
    dn.save_blog_post("내용")
    assert (tmp_path / "_posts" / f"{dn.date_str}-hacker-news-daily.md").read_text(encoding="utf-8") == "내용\n"


def test_main_skips_when_today_post_exists(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.delenv("FORCE", raising=False)
    (tmp_path / "_posts").mkdir()
    (tmp_path / "_posts" / f"{dn.date_str}-hacker-news-daily.md").write_text("old", encoding="utf-8")
    monkeypatch.setattr(dn, "fetch_hacker_news", lambda **k: pytest.fail("should not fetch"))
    dn.main()


def test_main_full_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FORCE", "true")
    monkeypatch.delenv("DRY_RUN", raising=False)
    (tmp_path / "_posts").mkdir()
    (tmp_path / "_posts" / f"{dn.date_str}-hacker-news-daily.md").write_text("old", encoding="utf-8")
    monkeypatch.setattr(dn, "fetch_hacker_news", lambda top_n: [{"title": "Rust", "url": "https://r", "score": 1}])
    monkeypatch.setattr(dn, "fetch_quote", lambda: "q")
    monkeypatch.setattr(dn, "make_client", lambda **k: SimpleNamespace())
    monkeypatch.setattr(dn, "generate_blog_post", lambda client, articles, quote: POST)
    monkeypatch.setattr(dn, "extract_keywords", lambda client, md: md + "끝")
    dn.main()
    assert (tmp_path / "_posts" / f"{dn.date_str}-hacker-news-daily.md").read_text(encoding="utf-8").endswith("끝\n")


def test_normalize_post_maps_english_tags():
    out = dn.normalize_post('---\ntitle: "x"\ntags: [Hacker News, Tech Trend, Cybersecurity, "C++: 신규", Security]\n---\nb')
    assert 'tags: [Hacker News, Tech Trend, 보안, "C++: 신규"]' in out


def test_normalize_tag_line_leaves_block_or_broken_lists():
    block = "title: x\ntags:\n  - Security"
    assert dn.normalize_tag_line(block) == block
    broken = "tags: [a, [b]"
    assert dn.normalize_tag_line(broken) == broken

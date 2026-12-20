"""daily_newsletter: HN 수집·글 정리·키워드·저장. 네트워크는 가짜로 바꾼다."""
import logging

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


def test_blog_prompt_and_normalize_fenced_answer():
    prompt = dn.blog_prompt([{"title": "T", "url": "https://t", "score": 1}], "명언")
    assert "제목: T / URL: https://t / 점수: 1" in prompt and "명언" in prompt and f"date: {dn.datetime_jekyll}" in prompt
    out = dn.normalize_post("```markdown\n" + POST + "```")
    assert out.startswith("---\nlayout: post") and f"date: {dn.datetime_jekyll}" in out and "```" not in out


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


def test_keyword_prompt_lists_items():
    prompt = dn.keyword_prompt(["### A\nx", "### B\ny"])
    assert "### A\nx\n\n### B\ny" in prompt and f"최대 {dn.MAX_KEYWORDS}개" in prompt


def test_apply_keywords_uses_candidates():
    assert 'keywords: ["컴파일러", "Rust"]' in dn.apply_keywords(POST, ["컴파일러", "Rust", "없음"])


@pytest.mark.parametrize("candidates", [{"a": 1}, "not a list", []])
def test_apply_keywords_falls_back_to_original(candidates, caplog):
    with caplog.at_level(logging.INFO):
        out = dn.apply_keywords(POST, candidates)
    assert 'keywords: ["Rust"]' in out and "기존 키워드" in caplog.text


def test_apply_keywords_keeps_post_when_nothing_usable():
    post = POST.replace('keywords: ["Rust", "없는말"]', 'keywords: ["없는말"]')
    assert dn.apply_keywords(post, []) == post


def test_save_blog_post_dry_run_and_write(tmp_path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DRY_RUN", "true")
    with caplog.at_level(logging.INFO):
        dn.save_blog_post("내용")
    assert "내용" in caplog.text and not (tmp_path / "_posts").exists()
    monkeypatch.setenv("DRY_RUN", "false")
    dn.save_blog_post("내용")
    assert (tmp_path / "_posts" / f"{dn.date_str}-hacker-news-daily.md").read_text(encoding="utf-8") == "내용\n"


def test_normalize_post_maps_english_tags():
    out = dn.normalize_post('---\ntitle: "x"\ntags: [Hacker News, Tech Trend, Cybersecurity, "C++: 신규", Security]\n---\nb')
    assert 'tags: [Hacker News, Tech Trend, 보안, "C++: 신규"]' in out


def test_normalize_tag_line_leaves_block_or_broken_lists():
    block = "title: x\ntags:\n  - Security"
    assert dn.normalize_tag_line(block) == block
    broken = "tags: [a, [b]"
    assert dn.normalize_tag_line(broken) == broken


# ---------- Duet: prepare → result.json → finalize ----------

import json

import article_draft
import duet_work

ARTS = [{"title": f"Story {i}", "url": f"https://s{i}.com/a", "score": 10 * i} for i in (1, 2, 3)]


def _body(urls=None, extra=""):
    urls = urls or [a["url"] for a in ARTS]
    parts = ["오늘은 세 가지 소식이다."]
    for i, u in enumerate(urls, 1):
        parts.append(f"### Story {i}\n- **원문 읽기:** [Hacker News 기사 링크 바로가기]({u})\n- **핵심 요약:**\n  * Rust{i} 이야기")
    parts.append("---\n\n> \"명언\" - 누군가\n\n좋은 하루.")
    return "\n\n".join(parts) + extra


@pytest.fixture
def news(site, monkeypatch):
    monkeypatch.setattr(dn, "date_str", "2026-12-07")
    monkeypatch.setattr(dn, "datetime_jekyll", "2026-12-07 09:00:00 +0900")
    monkeypatch.setattr(dn, "fetch_hacker_news", lambda n: [dict(a) for a in ARTS])
    monkeypatch.setattr(dn, "fetch_quote", lambda: '"Q" - A')
    monkeypatch.setattr(article_draft, "fetch_article",
                        lambda url: ("", "원문 " * 20_000) if "s1" in url else ("", ""))
    return site


def _post(site):
    return (site / "_posts" / "2026-12-07-hacker-news-daily.md").read_text(encoding="utf-8")


def test_prepare_writes_folder(news, caplog):
    old = duet_work.new_folder("newsletter", "old")
    with caplog.at_level(logging.INFO):
        [folder] = dn.prepare()
    assert folder == news / ".duet_work" / "newsletter" / "2026-12-07" and not old.exists()
    task = duet_work.read_task(folder)
    assert task["datetime_jekyll"] == "2026-12-07 09:00:00 +0900" and task["quote"] == '"Q" - A'
    assert [a["text_ok"] for a in task["articles"]] == [True, False, False]
    source = (folder / "source.txt").read_text(encoding="utf-8")
    assert source.startswith("=== 기사 1 === Story 1 (https://s1.com/a)\n원문") and "=== 기사 3 ===" in source
    assert len(source.split("=== 기사 2")[0]) < dn.SOURCE_CHARS + 100  # 기사마다 2만 자까지
    prompt = (folder / "prompt.md").read_text(encoding="utf-8")
    assert '기사 1: 제목: Story 1 / URL: https://s1.com/a / 점수: 10 / 본문: source.txt 의 "=== 기사 1 ===" 절' in prompt
    assert "기사 2: 제목: Story 2" in prompt and "웹에서 직접 읽어도 된다" in prompt and "front matter" in prompt
    assert "원문을 직접 못 받은 도메인: s2.com, s3.com" in caplog.text


def test_prepare_skips_when_post_exists_unless_forced(news, monkeypatch):
    (news / "_posts" / "2026-12-07-hacker-news-daily.md").write_text("x", encoding="utf-8")
    assert dn.prepare() == []
    monkeypatch.setenv("FORCE", "true")
    assert len(dn.prepare()) == 1


def test_prepare_needs_three_stories(news, monkeypatch):
    monkeypatch.setattr(dn, "fetch_hacker_news", lambda n: ARTS[:2])
    with pytest.raises(RuntimeError, match="2개"):
        dn.prepare()


def _run(news, result):
    [folder] = dn.prepare()
    if isinstance(result, str):
        (folder / "skip.txt").write_text(result, encoding="utf-8")
    elif result is not None:
        (folder / "result.json").write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return folder


def test_finalize_writes_post_with_code_front_matter(news):
    folder = _run(news, {"title": ' "테크: 소식" ', "body": _body(), "keywords": ["Rust1", "없는말", "Rust3", "Rust1"]})
    assert dn.finalize() == ["2026-12-07-hacker-news-daily.md"] and not folder.exists()
    post = _post(news)
    assert post.startswith('---\nlayout: post\ntitle: "테크: 소식"\ndate: 2026-12-07 09:00:00 +0900\n'
                           'categories: [Tech, News]\ntags: [Hacker News, Tech Trend]\nkeywords: ["Rust1", "Rust3"]\n---\n\n오늘은')
    assert post.endswith("좋은 하루.\n")


def test_finalize_without_keywords_omits_line(news):
    _run(news, {"title": "T", "body": _body(), "keywords": []})
    dn.finalize()
    assert "keywords:" not in _post(news)


@pytest.mark.parametrize("result, needle", [
    ({"title": "T", "body": _body(), "keywords": "x"}, "array"),
    ({"title": "  ", "body": _body(), "keywords": []}, "title이 비어"),
    ({"title": "T", "body": "---\nlayout: post\n---\n" + _body(), "keywords": []}, "front matter"),
    ({"title": "T", "body": _body() + "\n\n### 덤", "keywords": []}, "4개"),
    ({"title": "T", "body": _body(urls=["https://s1.com/a", "https://x.com", "https://s3.com/a"]), "keywords": []}, "기사 2 절"),
    ("페이지를 못 읽음", "작성 건너뜀"),
    (None, "result.json이 없음"),
])
def test_finalize_rejects_and_saves_nothing(news, caplog, result, needle):
    folder = _run(news, result)
    with caplog.at_level(logging.INFO):
        assert dn.finalize() == []
    assert needle in caplog.text and "뉴스레터 실패(2026-12-07)" in caplog.text
    assert not (news / "_posts" / "2026-12-07-hacker-news-daily.md").exists() and not folder.exists()


def test_finalize_keeps_existing_post_and_dry_run(news, monkeypatch, caplog):
    _run(news, {"title": "T", "body": _body(), "keywords": []})
    (news / "_posts" / "2026-12-07-hacker-news-daily.md").write_text("먼저 있던 글", encoding="utf-8")
    assert dn.finalize() == [] and _post(news) == "먼저 있던 글"
    (news / "_posts" / "2026-12-07-hacker-news-daily.md").unlink()
    folder = _run(news, {"title": "T", "body": _body(), "keywords": []})
    monkeypatch.setattr(article_draft, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        assert dn.finalize() == ["2026-12-07-hacker-news-daily.md"]
    assert "DRY_RUN: 2026-12-07-hacker-news-daily.md" in caplog.text and folder.exists()
    assert not (news / "_posts" / "2026-12-07-hacker-news-daily.md").exists()


def test_finalize_force_overwrites(news, monkeypatch):
    (news / "_posts" / "2026-12-07-hacker-news-daily.md").write_text("old", encoding="utf-8")
    monkeypatch.setenv("FORCE", "true")
    _run(news, {"title": "T", "body": _body(), "keywords": []})
    dn.finalize()
    assert _post(news).startswith("---\nlayout: post")


def test_prepare_all_sources_ok(news, monkeypatch, caplog):
    monkeypatch.setattr(article_draft, "fetch_article", lambda url: ("", "본문"))
    with caplog.at_level(logging.INFO):
        [folder] = dn.prepare()
    assert all(a["text_ok"] for a in duet_work.read_task(folder)["articles"]) and "못 받은 도메인" not in caplog.text

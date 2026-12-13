"""article_draft: 게시·수집함 초안·클립 초안. 네트워크·Gemini 없이 임시 폴더(site 픽스처)에서 돈다."""
import json
import logging

import pytest

import article_draft as ad
import gemini_util

LONG = "본문 문장입니다. " * 60  # MIN_TEXT(500자) 이상


def _draft(title="Some Title"):
    return {"title": title, "description": " 한 줄\n요약 ", "tags": ["LLM", "article", "LLM", "", "a", "b", "c"],
            "body": "```markdown\n### 1. 주장<br/>\n\n\n\n근거: x\n```"}


# ---------- 공통 ----------

def test_status_round_trip_and_dedupe(site):
    assert ad.read_status() == []
    ad.write_status(["- a", "- b"])
    ad.write_status(["- b"])  # 이미 있는 줄만이면 다시 쓰지 않음
    ad.write_status(["- c"])
    assert ad.read_status() == ["- c", "- a", "- b"]
    assert ad.STATUS.read_text(encoding="utf-8").startswith(ad.STATUS_HEADER)


def test_write_status_dry_run_only_logs(site, monkeypatch, caplog):
    monkeypatch.setattr(ad, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        ad.write_status(["- x"])
    assert "- x" in caplog.text and not ad.STATUS.exists()


def test_slugify_and_urls():
    assert ad.slugify("Hello, World!") == "hello-world" and ad.slugify("한글만") == "article"
    assert ad.find_urls("see https://a.com/x. and (https://b.com)") == ["https://a.com/x", "https://b.com"]
    assert ad.clean_url("https://a.com/p?utm_source=x&id=1&r=2#frag") == "https://a.com/p?id=1"
    assert ad.norm_url("https://www.A.com/p/?ref=x") == "a.com/p"


# ---------- 게시 ----------

def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_publish_drafts(site):
    d = site / "_drafts"
    _write(d / "_inbox.md", "---\npublished: true\n---\n")
    _write(d / "no-front.md", "그냥 글")
    _write(d / "broken.md", "---\npublished: true\ntitle: [\n---\n")
    _write(d / "broken-unpublished.md", "---\ntitle: [\n---\n")
    _write(d / "list.md", "---\n- a\n---\n")
    _write(d / "wip.md", "---\npublished: false\n---\n")
    _write(d / "math.md", "---\ntitle: m\ndate: 2020-01-01\nmathjax: true\npublished: true\n---\n식 $x$ 끝\n")
    _write(site / "_posts" / "2026-12-07-math.md", "이미 있음")
    status = ad.publish_drafts()
    assert status[0].startswith("- ⚠️ 게시 보류: [[broken]]")
    assert status[1] == "- 2026-12-07 09:00 📤 게시: _posts/2026-12-07-math-2.md"
    text = (site / "_posts" / "2026-12-07-math-2.md").read_text(encoding="utf-8")
    assert "date: 2026-12-07 09:00:00 +0900\n---" in text and "2020-01-01" not in text and "$$x$$" in text
    assert not (d / "math.md").exists() and (d / "wip.md").exists()


def test_publish_drafts_dry_run_keeps_files(site, monkeypatch):
    monkeypatch.setattr(ad, "DRY_RUN", True)
    _write(site / "_drafts" / "a.md", "---\npublished: true\n---\n본문\n")
    assert len(ad.publish_drafts()) == 1
    assert (site / "_drafts" / "a.md").exists() and not list((site / "_posts").glob("*.md"))


# ---------- 기존 글 정보 ----------

def test_seen_urls(site):
    _write(site / "_posts" / "p.md", "https://done.com/a")
    _write(site / "_drafts" / "_inbox.md", "https://inbox.com/a")
    fail = "- 2026-12-01 ❌ 실패 (1/3): https://flaky.com/a — x"
    gone = "- 2026-12-01 ❌ 실패 (1/3): https://gone.com/a — x"
    _write(ad.STATUS, "\n".join([fail, gone, gone, gone, "- ✅ 초안: [[t]] ← https://ok.com/a"]) + "\n")
    seen = ad.seen_urls()
    assert {"done.com/a", "gone.com/a", "ok.com/a"} <= seen
    assert "flaky.com/a" not in seen and "inbox.com/a" not in seen


def test_article_tags(site):
    p = site / "_posts"
    _write(p / "1.md", "---\ntags: [rust, article]\n---\n")
    _write(p / "2.md", "---\ntags: rust\ncategories: Tech\n---\n")
    _write(p / "3.md", "---\ntags: [python]\n---\n")
    _write(p / "4.md", "---\ntags: [news-only]\ncategories: [Tech, News]\n---\n")
    _write(p / "5.md", "---\ntags: [bdai]\n---\n")
    _write(p / "6.md", "---\ntags: [\n---\n")
    _write(p / "7.md", "front 없음")
    _write(p / "8.md", "---\n---\n")
    assert ad.article_tags() == ["rust", "python"]


# ---------- 본문 가져오기 ----------

def test_extract_html(monkeypatch):
    import trafilatura

    monkeypatch.setattr(trafilatura, "extract", lambda html, **k: None)
    assert ad.extract_html("<p/>") == ("", "")
    monkeypatch.setattr(trafilatura, "extract", lambda html, **k: json.dumps({"title": " T ", "text": None}))
    assert ad.extract_html("<p/>") == ("T", "")


def test_fetch_article(monkeypatch):
    import trafilatura

    monkeypatch.setattr(trafilatura, "fetch_url", lambda url: None)
    assert ad.fetch_article("https://a.com?utm_source=x") == ("", "")
    monkeypatch.setattr(trafilatura, "fetch_url", lambda url: "<html/>")
    monkeypatch.setattr(ad, "extract_html", lambda html: ("T", "B"))
    assert ad.fetch_article("https://a.com") == ("T", "B")

    def boom(url):
        raise OSError("네트워크\n끊김")

    monkeypatch.setattr(trafilatura, "fetch_url", boom)
    assert ad.fetch_article("https://a.com") == ("", "")


@pytest.mark.parametrize("answer,expected", [
    ("TITLE: 제목\n\n본문", ("제목", "본문")),
    ("본문만", ("", "본문만")),
])
def test_fetch_with_gemini(monkeypatch, answer, expected):
    monkeypatch.setattr(gemini_util, "call_gemini", lambda client, prompt, config=None: answer)
    assert ad.fetch_with_gemini("c", "https://a.com") == expected


def test_write_draft_json_prompt(monkeypatch):
    seen = {}

    def fake(client, prompt, config=None):
        seen["prompt"] = prompt
        return json.dumps(_draft())

    monkeypatch.setattr(gemini_util, "call_gemini", fake)
    assert ad.write_draft_json("c", "https://a.com", "", "본문", [])["title"] == "Some Title"
    assert "(알 수 없음" in seen["prompt"] and "기존 태그: (없음)" in seen["prompt"]
    ad.write_draft_json("c", "https://a.com", "T", "본문", ["rust"])
    assert "기존 태그: rust" in seen["prompt"]


def test_render_draft(site):
    out = ad.render_draft("https://a.com", _draft(), partial=True)
    assert 'tags: ["article", "LLM", "a", "b"]' in out and 'description: "한 줄 요약"' in out
    assert "원문 사이트가 막아서" in out and "<br" not in out and "```" not in out and "\n\n\n" not in out.split("---", 2)[2]


def test_render_draft_maps_english_tags(site):
    out = ad.render_draft("https://a.com", {**_draft(), "tags": ["Open Source", "오픈소스", "Security"]})
    assert 'tags: ["article", "오픈소스", "보안"]' in out


def test_draft_path(site):
    _write(site / "_drafts" / "some-title.md", "")
    _write(site / "_posts" / "2026-01-01-some-title-2.md", "")
    assert ad.draft_path("Some Title").name == "some-title-3.md"
    _write(site / "_drafts" / "some-title-v2.md", "")
    assert ad.draft_path("Some Title", versioned=True).name == "some-title-v3.md"
    assert ad.draft_path("New").name == "new.md"


# ---------- 수집함 초안 ----------

def test_make_drafts_without_inbox_or_new_links(site):
    assert ad.make_drafts() == []
    _write(ad.INBOX, "https://arxiv.org/abs/2612.00001\n")  # 논문은 paper_review 몫
    assert ad.make_drafts() == []


def test_make_drafts_full_flow(site, monkeypatch):
    links = [f"https://site{i}.com/post" for i in range(7)]
    _write(ad.INBOX, "\n".join(links + [links[0]]) + "\n")
    _write(ad.STATUS, "- 2026-12-06 ❌ 실패 (1/3): https://site2.com/post — x\n")
    pages = {
        "https://site0.com/post": ("Direct", LONG),
        "https://site1.com/post": ("", "짧음"),
        "https://site2.com/post": ("", ""),
        "https://site3.com/post": ("", "조금 긴 본문"),  # Gemini 쪽이 더 짧으면 직접 읽은 쪽을 씀
    }
    monkeypatch.setattr(ad, "fetch_article", lambda url: pages.get(url, ("", "")))

    def via_gemini(client, url):
        if "site1" in url:
            return "Gemini Title", LONG
        if "site3" in url:
            return "", "x"
        raise RuntimeError("막힘")

    monkeypatch.setattr(ad, "fetch_with_gemini", via_gemini)
    monkeypatch.setattr(ad, "write_draft_json", lambda client, url, title, text, tags: _draft("From Gemini"))
    status = ad.make_drafts()
    assert len(status) == 5  # 한 번에 5개까지
    assert status[0] == "- 2026-12-07 09:00 ✅ 초안: [[direct]] ← https://site0.com/post"
    assert status[1].startswith("- 2026-12-07 09:00 ✅ 초안: [[gemini-title]]") and "⚠️" in status[1]
    assert status[2] == "- 2026-12-07 09:00 ❌ 실패 (2/3): https://site2.com/post — 막힘"
    assert status[3].endswith("본문을 가져오지 못함")
    assert status[4].startswith("- 2026-12-07 09:00 ❌ 실패 (1/3): https://site4.com/post")
    assert "원문 : [https://site0.com/post]" in (site / "_drafts" / "direct.md").read_text(encoding="utf-8")


def test_make_drafts_regenerate_and_dry_run(site, monkeypatch, caplog):
    _write(ad.INBOX, "https://a.com/x\n")
    _write(site / "_drafts" / "a-title.md", "https://a.com/x")
    monkeypatch.setenv("REGENERATE_URL", "https://a.com/x")
    monkeypatch.setattr(ad, "DRY_RUN", True)
    monkeypatch.setattr(ad, "fetch_article", lambda url: ("", LONG))
    monkeypatch.setattr(ad, "write_draft_json", lambda *a: _draft("A Title"))
    with caplog.at_level(logging.INFO):
        status = ad.make_drafts()
    assert "[[a-title-v2]]" in status[0] and "DRY_RUN: _drafts/a-title-v2.md" in caplog.text
    assert not (site / "_drafts" / "a-title-v2.md").exists()


# ---------- 클립 초안 ----------

def test_make_drafts_from_clips(site, monkeypatch):
    clips = site / "_drafts" / "_clips"
    ad.make_drafts_from_clips()  # 폴더가 없어도 조용히 끝남
    _write(clips / "1-no-url.md", "링크 없는 클립")
    _write(clips / "2-short.md", "---\nsource: https://short.com\n---\n짧음")
    _write(clips / "3-bad-yaml.md", "---\ntitle: [\n---\n" + LONG + " https://body.com/a")
    _write(clips / "4-good.md", f"---\nsource: https://seen.com/a?utm_source=x\ntitle: Clip  Title\n---\n{LONG}")
    _write(site / "_posts" / "2026-01-01-old.md", "https://seen.com/a")
    titles = []

    def fake_write(client, url, title, text, tags):
        titles.append((url, title))
        return _draft("Ignored")

    monkeypatch.setattr(ad, "write_draft_json", fake_write)
    ad.make_drafts_from_clips()
    assert titles == [("https://body.com/a", ""), ("https://seen.com/a", "Clip Title")]
    assert (site / "_drafts" / "ignored.md").exists() and (site / "_drafts" / "clip-title-v2.md").exists()
    assert sorted(p.name for p in clips.glob("*.md")) == ["1-no-url.md", "2-short.md"]


def test_make_drafts_from_clips_dry_run_keeps_clip(site, monkeypatch):
    monkeypatch.setattr(ad, "DRY_RUN", True)
    _write(site / "_drafts" / "_clips" / "c.md", f"---\nurl: https://a.com\n---\n{LONG}")
    monkeypatch.setattr(ad, "write_draft_json", lambda *a: _draft())
    ad.make_drafts_from_clips()
    assert (site / "_drafts" / "_clips" / "c.md").exists() and not (site / "_drafts" / "some-title.md").exists()


# ---------- 진입점 ----------

def test_main_routes_by_argument(site, monkeypatch):
    calls = []
    monkeypatch.setattr(ad, "make_drafts_from_clips", lambda: calls.append("clips"))
    monkeypatch.setattr(ad, "publish_drafts", lambda: ["- p"])
    monkeypatch.setattr(ad, "make_drafts", lambda: [])
    monkeypatch.setattr(ad, "write_status", lambda lines: calls.append(lines))
    ad.main(["x", "--clips"])
    ad.main(["x"])
    monkeypatch.setattr(ad, "publish_drafts", lambda: [])
    ad.main(["x"])
    assert calls == ["clips", ["- p"]]

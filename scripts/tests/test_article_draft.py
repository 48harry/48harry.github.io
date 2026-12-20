"""article_draft: 게시·새 링크 고르기·초안 부품. 네트워크 없이 임시 폴더(site 픽스처)에서 돈다."""
import json
import logging

import pytest

import article_draft as ad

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


def test_draft_prompt():
    prompt = ad.draft_prompt("https://a.com", "", "본문", [])
    assert "(알 수 없음" in prompt and "기존 태그: (없음)" in prompt and "[원문 본문]\n본문" in prompt
    assert "기존 태그: rust" in ad.draft_prompt("https://a.com", "T", "본문", ["rust"])
    assert ad.DRAFT_SCHEMA["required"] == ["title", "description", "tags", "body"]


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


# ---------- 수집함 새 링크 ----------

def test_new_links_without_inbox_or_new_links(site):
    assert ad.new_links() == ([], False)
    _write(ad.INBOX, "https://arxiv.org/abs/2612.00001\n")  # 논문은 paper_review 몫
    assert ad.new_links() == ([], False)


def test_new_links_skips_seen_and_given_up(site):
    links = [f"https://site{i}.com/post" for i in range(4)]
    _write(ad.INBOX, "\n".join(links + [links[0] + "?utm_source=x"]) + "\n")
    _write(site / "_drafts" / "old.md", links[1])
    _write(ad.STATUS, "".join(f"- 2026-12-06 ❌ 실패 ({n}/3): {links[2]} — x\n" for n in (1, 2, 3))
           + f"- 2026-12-06 ❌ 실패 (1/3): {links[3]} — x\n")
    assert ad.new_links() == ([links[0], links[3]], False)  # 3번 실패한 링크는 포기, 1번 실패는 재시도


def test_new_links_regenerate(site, monkeypatch):
    _write(site / "_drafts" / "a-title.md", "https://a.com/x")
    monkeypatch.setenv("REGENERATE_URL", " https://a.com/x ")
    assert ad.new_links() == (["https://a.com/x"], True)


# ---------- 진입점 ----------

def test_main_publishes_and_records(site, monkeypatch):
    calls = []
    monkeypatch.setattr(ad, "publish_drafts", lambda: ["- p"])
    monkeypatch.setattr(ad, "ensure_blank_draft", lambda: calls.append("blank"))
    monkeypatch.setattr(ad, "write_status", lambda lines: calls.append(lines))
    ad.main()
    monkeypatch.setattr(ad, "publish_drafts", lambda: [])
    ad.main()
    assert calls == ["blank", ["- p"], "blank"]


# ---------- 게시: 빈 템플릿 이름·미리보기 ----------

def test_publish_blank_named_draft_gets_slug_from_title(site, monkeypatch, caplog):
    d = site / "_drafts"
    _write(d / "새 글.md", "---\ntitle: Hello World\npublished: true\n---\n본문\n")
    _write(d / "새 글 2.md", "---\ntitle: 한글 제목\npublished: true\n---\n본문\n")
    status = ad.publish_drafts()
    assert sorted(p.name for p in (site / "_posts").glob("*.md")) == ["2026-12-07-hello-world.md", "2026-12-07-post-0900.md"]
    assert len(status) == 2
    monkeypatch.setattr(ad, "DRY_RUN", True)
    _write(d / "a.md", "---\ntitle: A\npublished: true\n---\n미리보기 본문\n")
    with caplog.at_level(logging.INFO):
        ad.publish_drafts()
    assert "미리보기 본문" in caplog.text and (d / "a.md").exists()


# ---------- 빈 새 글 템플릿 ----------

def test_ensure_blank_draft(site, monkeypatch, caplog):
    template = site / "_templates" / "draft-post.md"
    monkeypatch.setattr(ad, "BLANK_TEMPLATE", template)
    with caplog.at_level(logging.INFO):
        ad.ensure_blank_draft()  # 템플릿이 없으면 경고만
    assert "템플릿 없음" in caplog.text
    _write(template, "---\ntitle:\n---\n")
    _write(site / "_drafts" / "새 글.md", "쓰는 중")
    ad.ensure_blank_draft()
    assert (site / "_drafts" / "새 글 2.md").read_text(encoding="utf-8") == "---\ntitle:\n---\n"
    (site / "_drafts" / "새 글 2.md").write_bytes("---\r\ntitle:  \r\n---\r\n".encode())  # 줄끝·공백만 다르면 같은 빈 템플릿
    ad.ensure_blank_draft()
    assert not (site / "_drafts" / "새 글 3.md").exists()
    (site / "_drafts" / "새 글 2.md").unlink()
    monkeypatch.setattr(ad, "DRY_RUN", True)
    ad.ensure_blank_draft()
    assert not (site / "_drafts" / "새 글 2.md").exists()

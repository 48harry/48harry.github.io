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
    import requests

    class Resp:
        def __init__(self, text, status=200):
            self.text, self.status = text, status

        def raise_for_status(self):
            if self.status >= 400:
                raise requests.HTTPError(f"{self.status}")

    calls = []

    def get(url, headers, timeout):
        calls.append(url)
        return pages[url]

    monkeypatch.setattr(requests, "get", get)
    pages = {"https://a.com": Resp("")}
    assert ad.fetch_article("https://a.com?utm_source=x") == ("", "")  # 추적 쿼리는 빼고 요청
    assert calls == ["https://a.com"]
    pages["https://a.com"] = Resp("<html/>")
    monkeypatch.setattr(ad, "extract_html", lambda html: ("T", "B"))
    assert ad.fetch_article("https://a.com") == ("T", "B")
    pages["https://a.com"] = Resp("막힘", 403)
    assert ad.fetch_article("https://a.com") == ("", "")

    def boom(url, headers, timeout):
        raise OSError("네트워크\n끊김")

    monkeypatch.setattr(requests, "get", boom)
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


# ---------- Duet: 수집함 초안 (prepare → result.json → finalize) ----------

import duet_work


def _result(folder, data):
    (folder / "result.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _ok(title="From Duet"):
    return {"title": title, "description": "한 줄 요약", "tags": ["LLM"], "body": "### 1. 주장\n\n근거: x"}


def test_prepare_without_new_links(site):
    assert ad.prepare() == []


def test_prepare_makes_folders(site, monkeypatch, caplog):
    links = [f"https://www.site{i}.com/post?utm_source=x" for i in range(7)]
    _write(ad.INBOX, "\n".join(links + [links[0]]) + "\n")
    _write(site / "_posts" / "2026-01-01-t.md", "---\ntitle: t\ntags: [rust]\n---\n")
    old = duet_work.new_folder("article", "old")
    pages = {"https://www.site0.com/post": ("Direct", LONG), "https://www.site1.com/post": ("", "짧음")}
    monkeypatch.setattr(ad, "fetch_article", lambda url: pages.get(ad.clean_url(url), ("", "")))
    with caplog.at_level(logging.INFO):
        folders = ad.prepare()
    assert len(folders) == 5 and not old.exists()  # 한 번에 5개까지, 지난 폴더는 지움
    assert "나머지 2개는 다음 실행에서 처리" in caplog.text
    assert "원문을 직접 못 받은 도메인: site1.com, site2.com, site3.com, site4.com" in caplog.text
    by_url = {duet_work.read_task(f)["url"]: f for f in folders}
    full, part = by_url["https://www.site0.com/post"], by_url["https://www.site1.com/post"]
    assert duet_work.read_task(full) == {"url": "https://www.site0.com/post", "inbox_url": links[0], "title": "Direct",
                                         "partial": False, "known_tags": ["rust"], "regen": False}
    assert (full / "source.txt").read_text(encoding="utf-8") == LONG
    p0 = (full / "prompt.md").read_text(encoding="utf-8")
    assert ad.SOURCE_FILE_LINE in p0 and "기존 태그: rust" in p0 and "웹에서 직접 읽고" not in p0
    assert duet_work.read_task(part)["partial"] is True
    assert "웹에서 직접 읽고" in (part / "prompt.md").read_text(encoding="utf-8")
    schema = json.loads((full / "schema.json").read_text(encoding="utf-8"))
    assert schema["properties"]["description"]["maxLength"] == 120
    assert schema["required"] == ["title", "description", "tags", "body"]


def test_prompt_matches_draft_prompt_except_source():
    assert ad.draft_prompt("u", "T", "@@SRC@@", ["a"]).replace("@@SRC@@", ad.SOURCE_FILE_LINE) == \
        ad.draft_prompt("u", "T", ad.SOURCE_FILE_LINE, ["a"])


def _prepared(site, monkeypatch, pages):
    _write(ad.INBOX, "\n".join(pages) + "\n")
    monkeypatch.setattr(ad, "fetch_article", lambda url: pages[url])
    return {duet_work.read_task(f)["inbox_url"]: f for f in ad.prepare()}


def test_finalize_variants(site, monkeypatch):
    monkeypatch.setattr(ad, "MAX_NEW_PER_RUN", 6)
    _write(ad.STATUS, "- 2026-12-06 ❌ 실패 (1/3): https://e.com/p — x\n")
    f = _prepared(site, monkeypatch, {
        "https://a.com/p": ("Direct Title", LONG),  # 정상
        "https://b.com/p": ("", "짧음"),  # 원문 못 읽음 → Duet 이 웹에서 읽음
        "https://c.com/p": ("C", LONG),  # skip.txt
        "https://d.com/p": ("D", LONG),  # 형식 오류
        "https://e.com/p": ("E", LONG),  # result.json 없음, 두 번째 실패
        "https://www.g.com/p": ("", ""),  # 원문 못 받고 웹에서도 못 읽음
    })
    _result(f["https://a.com/p"], _ok("Ignored"))
    _result(f["https://b.com/p"], _ok("Web Title"))
    (f["https://c.com/p"] / "skip.txt").write_text("페이월", encoding="utf-8")
    _result(f["https://d.com/p"], {"title": "D", "description": "x" * 121, "tags": [], "body": "본문"})
    (f["https://www.g.com/p"] / "skip.txt").write_text("웹에서도 막힘", encoding="utf-8")
    got = ad.finalize()
    by = {u: next(l for l in got if f"https://{u}/p" in l) for u in ("a.com", "b.com", "c.com", "d.com", "e.com", "www.g.com")}
    assert len(got) == 6
    assert by["a.com"] == "- 2026-12-07 09:00 ✅ 초안: [[direct-title]] ← https://a.com/p"
    assert by["b.com"].startswith("- 2026-12-07 09:00 ✅ 초안: [[web-title]] ← https://b.com/p ⚠️ b.com 원문을 직접 못 받아")
    assert by["c.com"] == "- 2026-12-07 09:00 ❌ 실패 (1/3): https://c.com/p — 초안 작성 건너뜀: 페이월"
    assert by["d.com"].startswith("- 2026-12-07 09:00 ❌ 실패 (1/3): https://d.com/p — result.json 형식 오류") and "120자" in by["d.com"]
    assert by["e.com"] == "- 2026-12-07 09:00 ❌ 실패 (2/3): https://e.com/p — result.json이 없음"
    assert by["www.g.com"].endswith("— g.com 원문을 직접 못 받음, 초안 작성 건너뜀: 웹에서도 막힘")
    a = (site / "_drafts" / "direct-title.md").read_text(encoding="utf-8")
    assert "원문 : [https://a.com/p](https://a.com/p)" in a and "### 1. 주장" in a and "⚠️" not in a
    assert "Duet이 웹에서 읽은 내용" in (site / "_drafts" / "web-title.md").read_text(encoding="utf-8")
    assert duet_work.folders("article") == [] and by["a.com"] in ad.read_status()


def test_finalize_unexpected_error_is_recorded_and_others_continue(site, monkeypatch):
    f = _prepared(site, monkeypatch, {"https://a.com/p": ("A", LONG), "https://b.com/p": ("B", LONG)})
    _result(f["https://a.com/p"], _ok("A"))
    _result(f["https://b.com/p"], _ok("B"))
    real = ad.render_draft

    def flaky(url, draft, partial=False):
        if "b.com" in url:
            raise OSError("디스크 오류")
        return real(url, draft, partial)

    monkeypatch.setattr(ad, "render_draft", flaky)
    got = sorted(ad.finalize(), key=lambda l: "b.com" in l)  # 폴더 순서는 해시 순이라 정렬
    assert got == ["- 2026-12-07 09:00 ✅ 초안: [[a]] ← https://a.com/p",
                   "- 2026-12-07 09:00 ❌ 실패 (1/3): https://b.com/p — OSError: 디스크 오류"]
    assert got[0] in ad.read_status() and duet_work.folders("article") == []


def test_finalize_body_needs_numbered_heading(site, monkeypatch):
    f = _prepared(site, monkeypatch, {"https://a.com/p": ("A", LONG)})
    _result(f["https://a.com/p"], {**_ok(), "body": "그냥 문단"})
    assert "### 1." in ad.finalize()[0]


def test_finalize_gives_up_after_max_failures(site, monkeypatch):
    _write(ad.STATUS, "".join(f"- 2026-12-0{i} ❌ 실패 ({i}/3): https://a.com/p — x\n" for i in (1, 2)))
    f = _prepared(site, monkeypatch, {"https://a.com/p": ("A", LONG)})
    assert f and ad.finalize()[0].startswith("- 2026-12-07 09:00 ❌ 실패 (3/3)")
    assert ad.new_links() == ([], False)  # 세 번 실패하면 더 고르지 않음


def test_finalize_regenerate_and_dry_run(site, monkeypatch, caplog):
    _write(site / "_drafts" / "a-title.md", "https://a.com/x")
    monkeypatch.setenv("REGENERATE_URL", "https://a.com/x")
    monkeypatch.setattr(ad, "fetch_article", lambda url: ("", LONG))
    [folder] = ad.prepare()
    _result(folder, _ok("A Title"))
    monkeypatch.setattr(ad, "DRY_RUN", True)
    with caplog.at_level(logging.INFO):
        status = ad.finalize()
    assert "[[a-title-v2]]" in status[0] and "DRY_RUN: _drafts/a-title-v2.md" in caplog.text
    assert not (site / "_drafts" / "a-title-v2.md").exists() and folder.exists()


def test_finalize_nothing(site):
    assert ad.finalize() == [] and not ad.STATUS.exists()


# ---------- Duet: 클립 초안 (이 PC의 Claude Code) ----------

def test_clips_prepare_and_finalize(site, monkeypatch):
    clips = site / "_drafts" / "_clips"
    monkeypatch.setattr(ad, "CLIPS", clips)
    assert ad.prepare_clips() == []  # 폴더가 없어도 조용히 끝남
    _write(clips / "1-no-url.md", "링크 없는 클립")
    _write(clips / "2-short.md", "---\nsource: https://short.com\n---\n짧음")
    _write(clips / "3-bad-yaml.md", "---\ntitle: [\n---\n" + LONG + " https://body.com/a")
    _write(clips / "4-good.md", f"---\nsource: https://seen.com/a?utm_source=x\ntitle: Clip  Title\n---\n{LONG}")
    _write(clips / "5-bad.md", f"---\nsource: https://bad.com/a\n---\n{LONG}")
    _write(site / "_posts" / "2026-01-01-old.md", "https://seen.com/a")
    folders = {f.name: f for f in ad.prepare_clips()}
    assert sorted(folders) == ["3-bad-yaml", "4-good", "5-bad"]
    t4 = duet_work.read_task(folders["4-good"])
    assert t4 == {"url": "https://seen.com/a", "title": "Clip Title", "clip": "4-good.md", "versioned": True}
    assert duet_work.read_task(folders["3-bad-yaml"])["url"] == "https://body.com/a"
    assert (folders["4-good"] / "source.txt").read_text(encoding="utf-8").startswith("본문 문장")
    _result(folders["3-bad-yaml"], _ok("Ignored"))
    _result(folders["4-good"], _ok("Ignored"))
    (folders["5-bad"] / "skip.txt").write_text("못 씀", encoding="utf-8")
    assert sorted(ad.finalize_clips()) == ["clip-title-v2.md", "ignored.md"]
    assert sorted(p.name for p in clips.glob("*.md")) == ["1-no-url.md", "2-short.md", "5-bad.md"]
    assert not ad.STATUS.exists()  # 클립은 _status.md를 쓰지 않음


def test_clips_dry_run_keeps_clip(site, monkeypatch):
    monkeypatch.setattr(ad, "CLIPS", site / "_drafts" / "_clips")
    monkeypatch.setattr(ad, "DRY_RUN", True)
    _write(site / "_drafts" / "_clips" / "c.md", f"---\nurl: https://a.com\n---\n{LONG}")
    [folder] = ad.prepare_clips()
    _result(folder, _ok("Some Title"))
    ad.finalize_clips()
    assert (site / "_drafts" / "_clips" / "c.md").exists() and not (site / "_drafts" / "some-title.md").exists()


def test_main_clips_steps(site, monkeypatch, caplog):
    calls = []
    monkeypatch.setattr(ad, "prepare_clips", lambda: calls.append("prepare") or [site / "c"])
    monkeypatch.setattr(ad, "finalize_clips", lambda: calls.append("finalize"))
    monkeypatch.setattr(ad, "publish_drafts", lambda: pytest.fail("클립 실행은 게시하지 않음"))
    with caplog.at_level(logging.INFO):
        assert ad.main(["--clips", "prepare"]) == 0
        assert ad.main(["--clips", "finalize"]) == 0
        assert ad.main(["--clips"]) == 2
    assert calls == ["prepare", "finalize"]
    assert "작성할 클립 1개" in caplog.text and "사용법" in caplog.text


def test_main_without_args_makes_no_drafts(site, monkeypatch):
    monkeypatch.setattr(ad, "prepare", lambda: pytest.fail("push 실행은 초안을 만들지 않음"))
    monkeypatch.setattr(ad, "publish_drafts", lambda: [])
    monkeypatch.setattr(ad, "ensure_blank_draft", lambda: None)
    assert ad.main() == 0


def test_sanitize_liquid():
    assert ad.sanitize_liquid("{% if %}{{ a }}") == "{ % if %}{ { a } }"
    assert ad.sanitize_liquid("{a} $x$") == "{a} $x$"

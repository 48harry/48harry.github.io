import io
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import yaml
from PIL import Image

import article_draft
import paper_review as pr
from article_draft import split_front
from paper_review import (checked_ids, pending_ids, place_figures, render_review,
                          reviewed_ids, sanitize_liquid, save_figure)


def test_checked_ids():
    assert checked_ids("- [x] ▲9 [A](https://arxiv.org/abs/2612.00001)\n- [ ] ▲8 [B](https://arxiv.org/abs/2612.00002)\n- [X] ▲7 [C](https://arxiv.org/abs/2612.00003v2)") == ["2612.00001", "2612.00003"]


def test_reviewed_ids_only_counts_reviews():
    news = "---\ntags: [Hacker News]\n---\n[x](https://arxiv.org/abs/2611.27425)"
    review = "---\ntags: [\"paper-review\"]\n---\n논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A"
    assert reviewed_ids([news, review], []) == {"2407.04620"}


def test_reviewed_ids_gives_up_after_failures():
    line = "- 2026-12-05 10:00 ❌ 논문 실패 (1/3): https://arxiv.org/abs/2612.00009 — x"
    assert "2612.00009" not in reviewed_ids([], [line] * 2) and "2612.00009" in reviewed_ids([], [line] * 3)


def test_reviewed_ids_counts_done_status():
    line = "- 2026-12-05 10:00 📄 논문 초안: [[t]] ← https://arxiv.org/abs/2612.00008"
    assert reviewed_ids([], [line]) == {"2612.00008"}


def test_pending_ids_dedupes():
    assert pending_ids(["- [x] [A](https://arxiv.org/abs/2612.00001)"], "https://arxiv.org/abs/2612.00001v2\nhttps://arxiv.org/abs/2407.04620", {"2407.04620"}) == ["2612.00001"]


def test_sanitize_liquid():
    assert "{{" not in sanitize_liquid(r"$$\frac{{a}}{b}$$ {%x%}") and "{%" not in sanitize_liquid("{%x%}")
    assert "}}" not in sanitize_liquid("a}}}b") and "{{" not in sanitize_liquid("a{{{b")


def test_place_figures():
    out = place_figures("A\n\n{{FIG:1}}\n\nB", {1: {"caption": "구조", "path": "/assets/img/papers/2612.00001/fig1.png"}})
    assert "![Figure 1](/assets/img/papers/2612.00001/fig1.png)\n*Figure 1. 구조 (출처: 논문)*" in out


def test_place_figures_tolerates_spacing():
    out = place_figures("A\n\n{{ FIG: 3 }}\n\nB", {3: {"caption": "c", "path": "/x/fig3.png"}})
    assert "![Figure 3](/x/fig3.png)" in out and "FIG" not in out


def test_place_figures_drops_unknown():
    out = place_figures("A\n\n{{FIG:7}}\n\nB", {})
    assert "{{FIG" not in out and out == "A\n\nB"


def test_place_figures_missing_image_leaves_comment():
    assert "<!-- 🖼 Figure 2: 결과 — 직접 붙여넣기 -->" in place_figures("{{FIG:2}}", {2: {"caption": "결과", "path": None}})


def test_render_review_front_matter():
    text = render_review({"id": "2407.04620", "authors": ["A", "B", "C", "D"], "comment": "Accepted at ICML 2025"}, {"title": "T: \"x\"", "description": "설명", "tags": ["LLM", "article"]}, "### 배경\n\n본문")
    front = yaml.safe_load(split_front(text)[0])
    assert front["tags"][0] == "paper-review" and "article" not in front["tags"] and front["mathjax"] is True and front["published"] is False
    assert "논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A, B, C et al. · ICML 2025" in text


def test_render_review_layout():
    text = render_review({"id": "2407.04620", "authors": ["A"], "comment": None},
                         {"title": "T", "description": "d", "tags": ["paper-review", "LLM", "a", "b", "c"]},
                         "### 배경\n\n$$\\frac{{a}}{b}$$\n\n### 마치면서\n\n<!-- ✏️ 내 생각 -->")
    front_raw, body = split_front(text)
    keys = [l.split(":")[0] for l in front_raw.splitlines()]
    assert keys == ["layout", "title", "subtitle", "description", "tags", "date", "mathjax", "author", "published"]
    assert yaml.safe_load(front_raw)["tags"] == ["paper-review", "LLM", "a", "b"]
    assert "논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A\n" in body
    assert "{{" not in body
    assert text.endswith("\n<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->\n")


def _png(width, height):
    buf = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buf, format="PNG")
    return buf.getvalue()


def test_save_figure_shrinks_wide_images(tmp_path):
    dest = tmp_path / "a" / "fig1.png"
    save_figure(_png(3200, 800), dest)
    with Image.open(dest) as img:
        assert img.size == (1600, 400)


def test_save_figure_keeps_small_images(tmp_path):
    data = _png(800, 600)
    save_figure(data, tmp_path / "fig1.png")
    assert (tmp_path / "fig1.png").read_bytes() == data


def test_save_figure_svg_as_is(tmp_path):
    svg = b'<?xml version="1.0"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><rect width="10" height="10"/></svg>'
    save_figure(svg, tmp_path / "fig3.svg")
    assert (tmp_path / "fig3.svg").read_bytes() == svg


def test_save_figure_rejects_scripted_svg(tmp_path):
    with pytest.raises(ValueError):
        save_figure(b'<svg onload="alert(1)"></svg>', tmp_path / "fig3.svg")
    assert not (tmp_path / "fig3.svg").exists()


@pytest.mark.parametrize("svg", [
    b'<svg><foreignObject><div/></foreignObject></svg>',
    b'<svg><a href="javascript&#58;alert(1)"/></svg>',
    b'<svg><image href="data:image/png;base64,AA"/></svg>',
    b"<svg><image href='data:text/html,x'/></svg>",
])
def test_save_figure_rejects_more_svg_tricks(tmp_path, svg):
    with pytest.raises(ValueError):
        save_figure(svg, tmp_path / "fig3.svg")


def test_review_one_rejects_non_pdf(monkeypatch):
    monkeypatch.setattr(pr, "fetch_arxiv_meta", lambda id: {"id": id, "title": "T", "authors": []})
    monkeypatch.setattr(pr, "fetch_figures", lambda id: [])
    monkeypatch.setattr(pr, "download", lambda url, n: b"<html>not a pdf")
    with pytest.raises(RuntimeError, match="PDF가 아님"):
        pr.review_one("client", "2612.00001", [])


def test_review_one_line_uses_requested_id(site, monkeypatch):
    monkeypatch.setattr(pr, "fetch_arxiv_meta", lambda id: {"id": id + "v2", "title": "T", "authors": []})
    monkeypatch.setattr(pr, "fetch_figures", lambda id: [])
    monkeypatch.setattr(pr, "download", lambda url, n: b"%PDF-1.4")
    monkeypatch.setattr(pr, "write_review", lambda *a: {"title": "T", "description": "d", "tags": [], "body": "### 배경\n\nx", "figures": []})
    path = pr.review_one("client", "2612.00001", [])
    assert "논문 : [arXiv 2612.00001](https://arxiv.org/abs/2612.00001)" in path.read_text(encoding="utf-8")


def test_figure_target_only_arxiv_hosts():
    assert pr.figure_target("2407.04620", {"n": 2, "src": "https://arxiv.org/html/2407.04620v1/x2.png"}) == (
        "https://arxiv.org/html/2407.04620v1/x2.png", "assets/img/papers/2407.04620/fig2.png")
    assert pr.figure_target("2407.04620", {"n": 3, "src": "https://arxiv.org/html/2407.04620v1/x3.svg"})[1].endswith("fig3.svg")
    assert pr.figure_target("2407.04620", {"n": 1, "src": "https://evilarxiv.org/x.png"}) is None
    assert pr.figure_target("2407.04620", {"n": 1, "src": "data:image/png;base64,xx"}) is None
    assert pr.figure_target("2407.04620", {"n": 1, "src": "https://arxiv.org/html/x/fig.bmp"}) is None
    assert pr.figure_target("2407.04620", None) is None


@pytest.fixture
def site(tmp_path, monkeypatch):
    drafts, posts = tmp_path / "_drafts", tmp_path / "_posts"
    (drafts / "papers").mkdir(parents=True)
    posts.mkdir()
    monkeypatch.setattr(article_draft, "ROOT", tmp_path)
    monkeypatch.setattr(article_draft, "DRAFTS", drafts)
    monkeypatch.setattr(article_draft, "POSTS", posts)
    monkeypatch.setattr(article_draft, "INBOX", drafts / "_inbox.md")
    monkeypatch.setattr(article_draft, "STATUS", drafts / "_status.md")
    monkeypatch.setattr(article_draft, "DRY_RUN", False)
    monkeypatch.setattr(article_draft, "now_kst", datetime(2026, 12, 7, 9, 0, tzinfo=article_draft.KST))
    import gemini_util
    monkeypatch.setattr(gemini_util, "make_client", lambda **kw: "client")
    return tmp_path


def test_main_writes_reviews_and_continues_after_failure(site, monkeypatch):
    (site / "_drafts" / "papers" / "2026-12-07.md").write_text(
        "- [x] ▲9 `LLM` [A](https://arxiv.org/abs/2612.00001) · [code](https://github.com/x/y)\n"
        "- [ ] ▲8 [B](https://arxiv.org/abs/2612.00002)\n", encoding="utf-8")
    (site / "_drafts" / "_inbox.md").write_text(
        "https://arxiv.org/pdf/2612.00003v1\nhttps://huggingface.co/papers/2612.00004\nhttps://arxiv.org/abs/2612.00005\n",
        encoding="utf-8")

    def meta(id):
        if id == "2612.00003":
            raise RuntimeError("arXiv 503")
        return {"id": id, "title": f"Paper {id}", "authors": ["A", "B"], "published": "2026-12-01", "comment": None}

    figs = [{"n": 1, "src": "https://arxiv.org/html/2612.00001v1/arch.png", "caption": "Arch"},
            {"n": 2, "src": "https://example.com/x.png", "caption": "Results"},
            {"n": 3, "src": "https://arxiv.org/html/2612.00001v1/unused.png", "caption": "Unused"}]
    downloads = []

    def fake_download(url, max_bytes):
        downloads.append(url)
        return b"%PDF-1.4" if "/pdf/" in url else _png(2000, 1000)

    def fake_write(client, pdf, m, figures, known_tags):
        assert client == "client" and pdf == b"%PDF-1.4" and figures == figs
        return {"title": "ignored", "description": "설명", "tags": ["LLM"],
                "body": "### 배경\n\n구조\n\n{{FIG:1}}\n\n결과\n\n{{FIG:2}}\n\n### 마치면서\n\n<!-- ✏️ 내 생각 -->",
                "figures": [{"n": 1, "caption": "전체 구조"}, {"n": 2, "caption": "주요 결과"}, {"n": 3, "caption": "안 씀"}]}

    monkeypatch.setattr(pr, "fetch_arxiv_meta", meta)
    monkeypatch.setattr(pr, "fetch_figures", lambda id: figs)
    monkeypatch.setattr(pr, "download", fake_download)
    monkeypatch.setattr(pr, "write_review", fake_write)

    status = pr.main()

    assert len(status) == 3  # 4편 중 3편만
    assert status[0] == "- 2026-12-07 09:00 📄 논문 초안: [[paper-2612-00001]] ← https://arxiv.org/abs/2612.00001"
    assert status[1] == "- 2026-12-07 09:00 ❌ 논문 실패 (1/3): https://arxiv.org/abs/2612.00003 — arXiv 503"
    assert status[2].endswith("← https://arxiv.org/abs/2612.00004")
    text = (site / "_drafts" / "paper-2612-00001.md").read_text(encoding="utf-8")
    assert 'title: "Paper 2612.00001"' in text
    assert "![Figure 1](/assets/img/papers/2612.00001/fig1.png)\n*Figure 1. 전체 구조 (출처: 논문)*" in text
    assert "<!-- 🖼 Figure 2: 주요 결과 — 직접 붙여넣기 -->" in text
    with Image.open(site / "assets/img/papers/2612.00001/fig1.png") as img:
        assert img.width == 1600
    assert not any("unused" in u or "example.com" in u for u in downloads)
    assert "📄 논문 초안" in (site / "_drafts" / "_status.md").read_text(encoding="utf-8")


def test_main_skips_reviewed_and_failed_out(site, monkeypatch):
    (site / "_posts" / "2026-11-01-ttt.md").write_text(
        "---\ntags: [\"paper-review\"]\n---\n논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A\n", encoding="utf-8")
    (site / "_drafts" / "_inbox.md").write_text("https://arxiv.org/abs/2407.04620\n", encoding="utf-8")
    monkeypatch.setattr(pr, "fetch_arxiv_meta", lambda id: pytest.fail("should not fetch"))
    assert pr.main() == []


def test_main_stops_starting_papers_after_deadline(site, monkeypatch):
    (site / "_drafts" / "_inbox.md").write_text("https://arxiv.org/abs/2612.00001\n", encoding="utf-8")
    monkeypatch.setattr(pr, "RUN_DEADLINE_SECONDS", 0)
    monkeypatch.setattr(pr, "review_one", lambda *a: pytest.fail("should not start"))
    assert pr.main() == []



def test_publish_converts_obsidian_math_only_for_mathjax_posts(site):
    drafts = site / "_drafts"
    body = "\n가중치 $W_t$를 쓴다.\n$$ x = 1 $$\n값은 $5 정도\n"
    (drafts / "paper.md").write_text("---\ntitle: P\ntags:\n  - paper-review\ndate: 2026-12-01 10:00:00 +0900\nmathjax: true\npublished: true\n---\n" + body, encoding="utf-8")
    (drafts / "plain.md").write_text("---\ntitle: A\nmathjax: false\npublished: true\n---\n" + body, encoding="utf-8")
    article_draft.publish_drafts()
    paper = (site / "_posts" / "2026-12-07-paper.md").read_text(encoding="utf-8")
    plain = (site / "_posts" / "2026-12-07-plain.md").read_text(encoding="utf-8")
    assert "가중치 $$W_t$$를 쓴다.\n\n$$ x = 1 $$\n\n값은 $5 정도" in paper
    assert paper.count("date:") == 1 and "date: 2026-12-07 09:00:00 +0900" in paper
    assert body in plain


def make_pdf(texts):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    w = PdfWriter()
    font = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                                           NameObject("/Subtype"): NameObject("/Type1"),
                                           NameObject("/BaseFont"): NameObject("/Helvetica")}))
    for t in texts:
        page = w.add_blank_page(612, 792)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 700 Td ({t}) Tj ET".encode())
        page[NameObject("/Contents")] = w._add_object(stream)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def test_trim_appendix_keeps_pages_up_to_references():
    from pypdf import PdfReader

    trimmed = pr.trim_appendix(make_pdf(["Intro", "Method", "Results", "References", "A Appendix", "B More"]))
    pages = PdfReader(io.BytesIO(trimmed)).pages
    assert [p.extract_text().strip() for p in pages] == ["Intro", "Method", "Results", "References"]
    assert pr.trim_appendix(make_pdf(["Intro", "Method", "Results"])) is None


def test_fit_pdf(monkeypatch):
    monkeypatch.setattr(pr, "PDF_FILE_MAX", 10)
    assert pr.fit_pdf(b"x" * 10) == b"x" * 10
    monkeypatch.setattr(pr, "trim_appendix", lambda pdf: b"y" * 5)
    assert pr.fit_pdf(b"x" * 11) == b"y" * 5
    monkeypatch.setattr(pr, "trim_appendix", lambda pdf: b"y" * 11)
    with pytest.raises(pr.PermanentFailure, match="직접 작성 필요"):
        pr.fit_pdf(b"x" * 11)
    monkeypatch.setattr(pr, "trim_appendix", lambda pdf: None)
    with pytest.raises(pr.PermanentFailure):
        pr.fit_pdf(b"x" * 11)


def _inbox(site, n):
    (site / "_drafts" / "_inbox.md").write_text(
        "".join(f"https://arxiv.org/abs/2612.0000{i}\n" for i in range(1, n + 1)), encoding="utf-8")


def _fake_review(made):
    def review_one(client, id, known_tags):
        made.append(id)
        return Path(f"draft-{id}.md")
    return review_one


def test_main_caps_drafts_per_day(site, monkeypatch):
    _inbox(site, 5)
    made = []
    monkeypatch.setattr(pr, "review_one", _fake_review(made))
    monkeypatch.setattr(article_draft, "article_tags", lambda: [])
    pr.main()
    assert made == ["2612.00001", "2612.00002"]
    pr.main()  # 같은 날 다시 돌아도 더 만들지 않음
    assert made == ["2612.00001", "2612.00002"]
    monkeypatch.setattr(article_draft, "now_kst", article_draft.now_kst + timedelta(days=1))
    pr.main()
    assert made == ["2612.00001", "2612.00002", "2612.00003", "2612.00004"]


def test_main_failures_do_not_use_up_the_daily_cap(site, monkeypatch):
    _inbox(site, 4)
    made = []

    def review_one(client, id, known_tags):
        if id == "2612.00001":
            raise pr.PermanentFailure("PDF가 너무 큼(80MB) — 직접 작성 필요")
        return _fake_review(made)(client, id, known_tags)

    monkeypatch.setattr(pr, "review_one", review_one)
    monkeypatch.setattr(article_draft, "article_tags", lambda: [])
    status = pr.main()
    assert made == ["2612.00002", "2612.00003"]
    assert "❌ 논문 실패 (3/3): https://arxiv.org/abs/2612.00001 — PDF가 너무 큼(80MB) — 직접 작성 필요" in status[0]
    monkeypatch.setattr(article_draft, "now_kst", article_draft.now_kst + timedelta(days=1))
    pr.main()  # 3/3이라 다시 시도하지 않음
    assert made == ["2612.00002", "2612.00003", "2612.00004"]


def test_review_one_marks_huge_download_permanent(site, monkeypatch):
    monkeypatch.setattr(pr, "fetch_arxiv_meta", lambda id: {"id": id, "title": "T", "authors": [], "comment": None})
    monkeypatch.setattr(pr, "fetch_figures", lambda id: [])

    def download(url, max_bytes):
        raise pr.TooLarge(300 * 1024 * 1024)

    monkeypatch.setattr(pr, "download", download)
    with pytest.raises(pr.PermanentFailure, match="300MB"):
        pr.review_one("client", "2612.00001", [])

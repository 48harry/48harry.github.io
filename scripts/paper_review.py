"""논문 리뷰 초안

후보 노트(_drafts/papers/*.md)에서 체크한 논문과 수집함(_drafts/_inbox.md)의 arXiv 링크로
그림이 들어간 논문리뷰 초안을 _drafts/에 만든다. 그림은 assets/img/papers/<id>/에 받는다.

노트와 수집함은 사용자 파일이라 읽기만 한다. 결과는 article_draft와 같은 _drafts/_status.md에 남긴다.
이미 처리한 논문은 paper-review 글/초안의 '논문 :' 줄과 상태 기록으로만 판단한다.
실패하면 MAX_FAILURES번까지 다음 실행에서 다시 시도한다.
"""
import io
import json
import html
import logging
import re
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import yaml

import article_draft
from article_draft import clean_body, find_urls, split_front
from compress_images import compress_bytes
from math_md import to_obsidian
from paper_ids import abs_url, arxiv_id
from tags import normalize_tags
from paper_sources import TooLarge, download, fetch_arxiv_meta, fetch_figures, venue_from_comment

log = logging.getLogger(__name__)

MAX_REVIEWS_PER_RUN = 3  # 한 번 실행에서 시도하는 최대 편수(실패 포함)
MAX_REVIEWS_PER_DAY = 2  # 하루(KST)에 만드는 초안 수. 나머지는 다음 날 아침 실행에서
MAX_FIGURES = 4
MAX_WIDTH = 1600
FIGURE_MAX_BYTES = 10 * 1024 * 1024
PDF_INLINE_MAX = 14 * 1024 * 1024  # 이하면 요청에 바로 싣는다(base64로 부풀어도 인라인 한도 ~20MB 안)
PDF_FILE_MAX = 50 * 1024 * 1024  # 이하면 Gemini Files API로 올린다. 넘으면 부록을 잘라 맞춰 본다
PDF_DOWNLOAD_MAX = 200 * 1024 * 1024
RUN_DEADLINE_SECONDS = 15 * 60  # 이 시간이 지나면 새 논문을 시작하지 않고 다음 실행으로 넘김
FIGURE_EXTS = {"png", "jpg", "jpeg", "gif", "svg"}

CHECKED_RE = re.compile(r"^\s*- \[[xX]\] ")
FIG_RE = re.compile(r"\{\{\s*FIG\s*:\s*(\d+)\s*\}\}")
SVG_SCRIPT_RE = re.compile(rb"<script|<foreignObject|\bon\w+\s*=|javascript:|href\s*=\s*[\"']\s*data:", re.IGNORECASE)


# ---------- 대상 고르기 ----------

def _first_id(text):
    for u in find_urls(text):
        if arxiv_id(u):
            return arxiv_id(u)
    return None


def checked_ids(note_text):
    ids = []
    for line in note_text.splitlines():
        if CHECKED_RE.match(line) and _first_id(line):
            ids.append(_first_id(line))
    return ids


def _is_review(text):
    parts = split_front(text)
    if not parts:
        return False
    try:
        tags = (yaml.safe_load(parts[0]) or {}).get("tags") or []
    except (yaml.YAMLError, AttributeError):
        return False
    tags = [tags] if isinstance(tags, str) else tags
    return "paper-review" in [str(t) for t in tags]


def reviewed_ids(review_texts, status_lines):
    done = set()
    for text in review_texts:
        if not _is_review(text):
            continue
        for line in split_front(text)[1].splitlines():
            if re.match(r"^논문\s*:", line) and _first_id(line):
                done.add(_first_id(line))
                break
    failures = Counter()
    for line in status_lines:
        ids = {arxiv_id(u) for u in find_urls(line)} - {None}
        if "📄" in line:
            done |= ids
        elif "❌ 논문" in line:
            failures.update(ids)
    done.update(i for i, n in failures.items() if n >= article_draft.MAX_FAILURES)
    return done


def pending_ids(note_texts, inbox_text, done):
    ids = [i for t in note_texts for i in checked_ids(t)]
    ids += [arxiv_id(u) for u in find_urls(inbox_text) if arxiv_id(u)]
    out = []
    for i in ids:
        if i not in done and i not in out:
            out.append(i)
    return out


# ---------- 본문 만들기 ----------

def sanitize_liquid(text):
    """Jekyll Liquid가 {{ }}, {% %}를 태그로 읽지 않게 띄운다(수식의 \\frac{{a}} 등)"""
    text = re.sub(r"\{(?=[{%])", "{ ", text)
    return re.sub(r"(?<=\})\}", " }", text)


def place_figures(body, figs):
    """{{FIG:n}}을 그림(또는 직접 붙여넣기 주석)으로 바꾼다. 모르는 번호나 두 번째 등장은 지운다"""
    used = set()

    def repl(m):
        n = int(m.group(1))
        fig = figs.get(n)
        if fig is None or n in used:
            return ""
        used.add(n)
        caption = " ".join(str(fig.get("caption") or "").split())
        if fig.get("path"):
            block = f"![Figure {n}]({fig['path']})\n*Figure {n}. {caption} (출처: 논문)*"
        else:
            block = f"<!-- 🖼 Figure {n}: {caption.replace('--', '—')} — 직접 붙여넣기 -->"
        return f"\n\n{block}\n\n"

    out = FIG_RE.sub(repl, body)
    out = re.sub(r"[ \t]+\n", "\n", out)
    return re.sub(r"\n{3,}", "\n\n", out).strip("\n")


def render_review(meta, draft, body):
    q = lambda s: json.dumps(s, ensure_ascii=False)  # JSON 문자열은 그대로 올바른 YAML 문자열
    title = " ".join(str(draft["title"]).split())
    description = " ".join(str(draft["description"]).split())
    tags = ["paper-review"]
    for t in normalize_tags(draft.get("tags") or []):  # 영어 별칭은 기존 한국어 태그로
        if t.lower() not in ("article", "paper-review") and t not in tags:
            tags.append(t)
    tags = tags[:4]
    authors = list(meta.get("authors") or [])
    who = ", ".join(authors[:3]) + (" et al." if len(authors) > 3 else "")
    line = f"논문 : [arXiv {meta['id']}]({abs_url(meta['id'])})"
    venue = venue_from_comment(meta.get("comment"))
    line += "".join(f" · {x}" for x in (who, venue) if x)
    body = clean_body(sanitize_liquid(to_obsidian(body)))
    if not re.search(r"^### 마치면서\s*$", body, re.MULTILINE):
        body += "\n\n### 마치면서\n\n<!-- ✏️ 내 생각 -->"
    return f"""---
layout: post
title: {q(title)}
subtitle:
description: {q(description)}
tags: [{", ".join(q(t) for t in tags)}]
date: {article_draft.now_kst:%Y-%m-%d %H:%M:%S +0900}
mathjax: true
author: Geunyeong Cho
published: false
---

{line}

{body}

<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->
"""


# ---------- Gemini ----------

REVIEW_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "description": {"type": "STRING"},
        "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "body": {"type": "STRING"},
        "figures": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {"n": {"type": "INTEGER"}, "caption": {"type": "STRING"}},
                "required": ["n", "caption"],
            },
        },
    },
    "required": ["title", "description", "tags", "body", "figures"],
}


def review_prompt(meta, figures, known_tags):
    fig_list = "\n".join(f"- Figure {f['n']}: {f['caption']}" for f in figures) or \
        "(HTML 판이 없어 목록이 없음. PDF에 적힌 Figure 번호를 그대로 쓸 것)"
    return f"""첨부한 PDF 논문을 내 기술 블로그의 '논문리뷰' 글 초안으로 정리해 줘. 나중에 내가 직접 다듬어서 올릴 거야.
초록을 다시 쓰는 수준이면 안 된다. 본문, 표, 수식, 그림을 직접 읽고 이 분야 엔지니어가 읽을 깊이로 쓸 것.

[논문 정보]
- arXiv: {meta['id']}
- 제목: {meta.get('title') or ''}
- 저자: {", ".join(meta.get('authors') or [])}
- 날짜: {meta.get('published') or ''}
- comment: {meta.get('comment') or '(없음)'}

[그림 목록] (번호: 원문 캡션)
{fig_list}

[출력 항목]
- title: 논문 원제를 영어 그대로. 번역하지 말 것.
- description: 글 목록에 보일 한국어 한 줄 요약. 40~60자, "~를 제안한 논문 리뷰"처럼 명사형으로 끝낼 것.
- tags: 아래 기존 태그 중 이 논문 주제에 맞는 것 1~3개를 표기 그대로. 새 태그를 만들지 말 것. "article", "paper-review"는 넣지 말 것.
  기존 태그: {", ".join(known_tags) if known_tags else "(없음)"}
- figures: 본문에 넣을 그림 2~4개. 구조도(전체 구조, 방법 개요)와 핵심 결과 그림 위주로 고를 것.
  각 항목은 n(그림 번호)과 caption(그 그림이 보여 주는 것을 한국어 한 줄로).
- body: 본문 마크다운. 아래 짜임, 수식, 그림, 문체 규칙을 정확히 따를 것.

[body 짜임] 아래 헤딩 7개를 이 순서 그대로 쓴다. 다른 헤딩이나 번호 소제목은 만들지 말 것.
### 배경
  이 연구가 나온 맥락. 어떤 흐름 위에 있고 왜 지금 이 문제가 중요한지.
### 문제 정의
  기존 방법의 한계를 구체적으로. 어떤 방법이 어떤 조건에서 왜 부족한지, 논문이 든 근거(수치, 복잡도 등)와 함께.
### 핵심 아이디어
  한 문단으로 직관 설명. 쉬운 비유 하나를 써도 된다(예: 책을 찾는 방식을 도서관 검색에 빗대기). 비유는 이 섹션에서 한 번만.
### 방법
  핵심 수식과 알고리즘, 구조, 학습 방식, 복잡도 같은 설계 선택을 빠짐없이.
### 실험 결과
  데이터셋, 비교 대상(baseline), 지표, 핵심 수치를 마크다운 표나 리스트로 정리.
  숫자는 논문의 표와 본문에 있는 값만 그대로 옮긴다. 계산하거나 반올림하거나 추정한 숫자는 쓰지 말 것.
### 한계와 열린 질문
  논문이 스스로 밝힌 한계와, 리뷰어 관점의 의문(재현성, 규모 확장, 비교의 공정성 등)을 구분해서.
### 마치면서
  이 헤딩 아래에는 <!-- ✏️ 내 생각 --> 한 줄만 둔다. 다른 내용은 쓰지 말 것.

[수식]
- 수식은 Obsidian 문법으로 쓴다. 문장 안의 인라인 수식은 $...$로 감싸고, 여는 $ 바로 뒤와 닫는 $ 바로 앞에 공백을 두지 않는다.
- 블록 수식은 앞뒤에 빈 줄을 두고 한 줄에 $$ 수식 $$으로 쓴다. 블록이 아닌 곳에 $$를 쓰지 말 것.
- 수식 바로 아래에 기호마다 뜻을 리스트로 붙인다(예: "- $W_t$: t 시점의 hidden state 가중치").
- 표 안의 수식에는 | 대신 \\lvert, \\rvert, \\Vert를 쓴다.

[그림 자리]
- figures에 고른 그림마다, 그 그림을 설명하는 문단 바로 다음 줄에 {{{{FIG:n}}}}을 한 줄로 둔다(n은 그림 번호).
- 그림 하나는 한 번만 넣고, figures에 없는 번호는 쓰지 말 것. 그림 이미지나 링크를 직접 넣지 말 것.

[문체]
- "~함", "~임", "~한다", "~이다" 같은 간결한 한국어.
- 기술 용어, 모델명, 데이터셋명은 영어 그대로 쓴다.
- 굵게(**), 이모지, 도입 인사, 맺음말, 논문 링크는 쓰지 말 것(논문 링크는 내가 따로 붙인다).
- 논문에 없는 내용을 지어내지 말 것. 리뷰어 의문은 의문으로만 쓰고 사실처럼 단정하지 말 것.
"""


def write_review(client, pdf, meta, figures, known_tags):
    from google.genai import types
    from gemini_util import call_gemini

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=REVIEW_SCHEMA,
    )
    prompt = review_prompt(meta, figures, known_tags)
    if len(pdf) <= PDF_INLINE_MAX:
        part = types.Part.from_bytes(data=pdf, mime_type="application/pdf")
        return json.loads(call_gemini(client, [part, prompt], config=config))
    uploaded = upload_pdf(client, pdf)
    try:
        return json.loads(call_gemini(client, [uploaded, prompt], config=config))
    finally:
        try:
            client.files.delete(name=uploaded.name)
        except Exception as e:
            log.warning(f"      업로드 파일 삭제 실패(48시간 뒤 자동 삭제): {e}")


def upload_pdf(client, pdf, wait_seconds=120):
    """큰 PDF를 Gemini Files API로 올리고 처리가 끝날 때까지 기다린다"""
    from google.genai import types

    log.info(f"      PDF {len(pdf) // 1024 // 1024}MB → Files API로 업로드")
    f = client.files.upload(file=io.BytesIO(pdf), config=types.UploadFileConfig(mime_type="application/pdf"))
    deadline = time.monotonic() + wait_seconds
    while f.state == types.FileState.PROCESSING and time.monotonic() < deadline:
        time.sleep(3)
        f = client.files.get(name=f.name)
    if f.state != types.FileState.ACTIVE:
        raise RuntimeError(f"Files API 처리 실패: {f.state}")
    return f


class PermanentFailure(RuntimeError):
    """다시 시도해도 같은 결과인 실패. 바로 3/3으로 기록해 더 시도하지 않는다"""


REFS_RE = re.compile(r"^\s*(?:\d+\.?\s*)?(?:References|REFERENCES|Bibliography)\s*$", re.MULTILINE)


def trim_appendix(pdf):
    """참고문헌이 시작하는 쪽까지만 남긴 PDF(부록 제거). 참고문헌을 못 찾으면 None"""
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(io.BytesIO(pdf))
    for i, page in enumerate(reader.pages):
        if i >= 2 and REFS_RE.search(page.extract_text() or ""):
            writer = PdfWriter()
            for kept in reader.pages[:i + 1]:
                writer.add_page(kept)
            writer.compress_identical_objects()
            buf = io.BytesIO()
            writer.write(buf)
            log.info(f"      부록 제거: {len(reader.pages)}쪽 → {i + 1}쪽")
            return buf.getvalue()
    return None


def fit_pdf(pdf):
    """Gemini가 받을 수 있는 크기로 맞춘 PDF. 안 되면 PermanentFailure"""
    if len(pdf) <= PDF_FILE_MAX:
        return pdf
    mb = len(pdf) // 1024 // 1024
    try:
        trimmed = trim_appendix(pdf)
    except Exception as e:
        log.warning(f"      부록 자르기 실패: {type(e).__name__}: {e}")
        trimmed = None
    if trimmed and len(trimmed) <= PDF_FILE_MAX:
        return trimmed
    raise PermanentFailure(f"PDF가 너무 큼({mb}MB) — 직접 작성 필요")


# ---------- 그림 ----------

def figure_target(id, fig):
    """(받을 URL, 저장할 상대 경로) 또는 받을 수 없으면 None. arXiv의 http(s) 그림만 받는다"""
    if not fig:
        return None
    u = urlparse(fig.get("src") or "")
    host = (u.hostname or "").lower()
    if u.scheme not in ("http", "https") or not (host == "arxiv.org" or host.endswith(".arxiv.org")):
        return None
    ext = u.path.rsplit(".", 1)[-1].lower() if "." in u.path.rsplit("/", 1)[-1] else ""
    if ext not in FIGURE_EXTS:
        return None
    return fig["src"], f"assets/img/papers/{id}/fig{fig['n']}.{ext}"


def save_figure(data, dest):
    """SVG는 그대로, 비트맵은 가로 MAX_WIDTH를 넘으면 비율 유지 축소한 뒤 압축(compress_images)"""
    from PIL import Image

    dest = Path(dest)
    if dest.suffix.lower() == ".svg":
        unescaped = html.unescape(data.decode("utf-8", "replace")).encode("utf-8")
        if b"<svg" not in data or SVG_SCRIPT_RE.search(data) or SVG_SCRIPT_RE.search(unescaped):
            raise ValueError("SVG가 아니거나 스크립트가 있음")
        out = data
    else:
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            if img.width > MAX_WIDTH:
                fmt = img.format
                img = img.resize((MAX_WIDTH, max(1, round(img.height * MAX_WIDTH / img.width))), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format=fmt)
                out = buf.getvalue()
            else:
                out = data
        out = compress_bytes(out, dest.suffix, MAX_WIDTH)  # 화질 차이가 안 보이는 범위에서만 줄임
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(out)


def fetch_figure(id, fig):
    """그림을 받아 저장하고 사이트 경로를 돌려준다. 실패하면 None(초안에는 직접 붙여넣기 주석)"""
    target = figure_target(id, fig)
    if not target:
        return None
    url, rel = target
    try:
        data = download(url, FIGURE_MAX_BYTES)
        if article_draft.DRY_RUN:
            log.info(f"      DRY_RUN: 그림 저장 생략 {rel}")
        else:
            save_figure(data, article_draft.ROOT / rel)
    except Exception as e:
        log.warning(f"      그림 {fig['n']} 실패: {type(e).__name__}: {e}")
        return None
    return "/" + rel


# ---------- 실행 ----------

def drafts_today(status_lines):
    """오늘(KST) 만든 논문 초안 수"""
    today = f"- {article_draft.now_kst:%Y-%m-%d} "
    return sum(1 for l in status_lines if l.startswith(today) and "📄 논문" in l)


def review_one(client, id, known_tags):
    """논문 한 편의 초안을 쓰고 초안 파일 경로를 돌려준다"""
    meta = fetch_arxiv_meta(id)
    meta["id"] = id  # 중복 판정은 요청한 정규화 id 기준(API가 돌려준 id는 버전 등이 붙을 수 있음)
    log.info(f"      제목: {meta['title']!r}")
    figures = fetch_figures(id)
    log.info(f"      그림 {len(figures)}개, PDF 받는 중...")
    try:
        pdf = download(f"https://arxiv.org/pdf/{id}", PDF_DOWNLOAD_MAX)
    except TooLarge as e:
        raise PermanentFailure(f"PDF가 너무 큼({e.size // 1024 // 1024}MB) — 직접 작성 필요") from e
    if not pdf.startswith(b"%PDF-"):
        raise RuntimeError("PDF가 아님")
    pdf = fit_pdf(pdf)
    log.info(f"      PDF {len(pdf) // 1024}KB → 리뷰 작성 중...")
    draft = write_review(client, pdf, meta, figures, known_tags)
    draft["title"] = meta["title"] or draft["title"]
    if known_tags:
        draft["tags"] = [t for t in draft.get("tags") or [] if t in known_tags]
    body = draft["body"]
    by_n = {f["n"]: f for f in figures}
    figs = {}
    for item in draft.get("figures") or []:
        n = int(item["n"])
        if n in figs or f"{{{{FIG:{n}}}}}" not in body or len(figs) >= MAX_FIGURES:
            continue
        figs[n] = {"caption": item.get("caption") or "", "path": fetch_figure(id, by_n.get(n))}
    content = render_review(meta, draft, place_figures(body, figs))
    path = article_draft.draft_path(draft["title"])
    if article_draft.DRY_RUN:
        log.info(f"DRY_RUN: {path.relative_to(article_draft.ROOT).as_posix()}\n{content}")
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
    log.info(f"      저장: {path.name}")
    return path


def main():
    drafts, posts = article_draft.DRAFTS, article_draft.POSTS
    notes = [p.read_text(encoding="utf-8") for p in sorted((drafts / "papers").glob("*.md"))]
    inbox = article_draft.INBOX.read_text(encoding="utf-8") if article_draft.INBOX.exists() else ""
    reviews = [p.read_text(encoding="utf-8") for p in list(posts.glob("*.md")) + list(drafts.glob("*.md"))
               if not p.name.startswith("_")]
    status_lines = article_draft.read_status()
    todo = pending_ids(notes, inbox, reviewed_ids(reviews, status_lines))
    if not todo:
        log.info("리뷰할 새 논문 없음")
        return []
    room = MAX_REVIEWS_PER_DAY - drafts_today(status_lines)
    if room <= 0:
        log.info(f"오늘 몫({MAX_REVIEWS_PER_DAY}편)을 이미 만듦: {len(todo)}편은 내일 아침 실행에서 {todo}")
        return []
    log.info(f"리뷰할 논문 {len(todo)}편(오늘 {room}편까지): {todo}")

    from gemini_util import make_client
    client = make_client(timeout_ms=300_000)
    known_tags = article_draft.article_tags()
    status = []
    started = time.monotonic()
    started_count = made = 0
    for id in todo[:MAX_REVIEWS_PER_RUN]:
        if made >= room:
            break
        if time.monotonic() - started >= RUN_DEADLINE_SECONDS:
            log.info(f"실행 시간 한도 도달: 나머지 {len(todo) - started_count}편은 다음 실행에서 처리")
            break
        started_count += 1
        url = abs_url(id)
        log.info(f"[{id}]")
        try:
            path = review_one(client, id, known_tags)
            status.append(f"- {article_draft.stamp()} 📄 논문 초안: [[{path.stem}]] ← {url}")
            made += 1
        except Exception as e:
            reason = " ".join(str(e).split())[:200]
            log.warning(f"      실패: {type(e).__name__}: {reason}")
            n = sum(1 for l in status_lines if "❌ 논문" in l and id in {arxiv_id(u) for u in find_urls(l)}) + 1
            if isinstance(e, PermanentFailure):
                n = article_draft.MAX_FAILURES
            status.append(f"- {article_draft.stamp()} ❌ 논문 실패 ({n}/{article_draft.MAX_FAILURES}): {url} — {reason}")
    if len(todo) > started_count:
        log.info(f"나머지 {len(todo) - started_count}편은 다음 실행에서 처리")
    if status:
        article_draft.write_status(status)
    return status


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    main()

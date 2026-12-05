"""아티클 초안 자동화

1. _drafts/_inbox.md에 붙여넣은 링크 중 처음 보는 것 → 글을 읽고 Gemini로 아티클 초안을 _drafts/에 생성
2. _drafts/의 초안 중 front matter가 published: true인 것 → 오늘 날짜로 _posts/에 옮겨 게시

수집함(_inbox.md)은 사용자 파일이라 이 스크립트는 읽기만 한다(obsidian-git과 충돌 방지).
결과는 이 스크립트만 쓰는 _drafts/_status.md에 남긴다. 실패한 링크는 다음 실행 때 자동으로 다시 시도하고,
MAX_FAILURES번 실패하면 포기한다. 그 뒤 다시 시도하려면 그 링크의 ❌ 줄들을 지우면 된다.
"""
import json
import os
import re
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

import yaml

from math_md import to_kramdown
from paper_ids import is_paper_url

ROOT = Path(os.environ.get("ARTICLE_ROOT") or Path(__file__).resolve().parent.parent)
DRAFTS = ROOT / "_drafts"
POSTS = ROOT / "_posts"
INBOX = DRAFTS / "_inbox.md"
STATUS = DRAFTS / "_status.md"
DRY_RUN = os.environ.get("DRY_RUN") == "true"
MAX_NEW_PER_RUN = 5
MAX_FAILURES = 3
MAX_SOURCE_CHARS = 30_000
STATUS_KEEP = 200

KST = timezone(timedelta(hours=9))
now_kst = datetime.now(KST)

URL_RE = re.compile(r"https?://[^\s<>()\[\]\"'`]+")
FRONT_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)

STATUS_HEADER = """# 아티클 자동화 기록

GitHub Actions가 쓰는 파일입니다. 실패한 링크는 다음 동기화 때 자동으로 다시 시도하고, 3번 실패하면 멈춰요.
그 뒤에 다시 시도하려면 그 링크의 ❌ 줄들을 지우세요. 수집함은 그대로 두면 됩니다.

"""


# ---------- 공통 ----------

def find_urls(text):
    return [u.rstrip(".,;:!?") for u in URL_RE.findall(text)]


def norm_url(url):
    url = url.split("#", 1)[0].rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", url).lower()


def split_front(text):
    """(front matter 원문, 본문) 또는 front matter가 없으면 None"""
    m = FRONT_RE.match(text)
    return (m.group(1), text[m.end():]) if m else None


def read_status():
    if not STATUS.exists():
        return []
    return [l for l in STATUS.read_text(encoding="utf-8").splitlines() if l.startswith("- ")]


def write_status(lines):
    if DRY_RUN:
        print("DRY_RUN: _status.md에 추가될 줄:\n" + "\n".join(lines))
        return
    old = read_status()
    new = [l for l in lines if l not in old]  # 같은 오류를 매번 쌓지 않음
    if not new:
        return
    STATUS.write_text(STATUS_HEADER + "\n".join((new + old)[:STATUS_KEEP]) + "\n", encoding="utf-8", newline="\n")


def stamp():
    return now_kst.strftime("%Y-%m-%d %H:%M")


def slugify(title):
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:60].rstrip("-") or "article"


# ---------- 2. 게시 ----------

def publish_drafts():
    status = []
    date_line = now_kst.strftime("%Y-%m-%d %H:%M:%S +0900")
    for path in sorted(DRAFTS.glob("*.md")):
        if path.name.startswith("_"):
            continue
        text = path.read_text(encoding="utf-8")
        parts = split_front(text)
        if not parts:
            continue
        front, body = parts
        try:
            data = yaml.safe_load(front) or {}
        except yaml.YAMLError as e:
            if re.search(r"^published\s*:\s*true\s*$", front, re.MULTILINE | re.IGNORECASE):
                reason = str(e).splitlines()[0]
                status.append(f"- ⚠️ 게시 보류: [[{path.stem}]] — front matter 오류 ({reason})")
            continue
        if not isinstance(data, dict) or data.get("published") is not True:
            continue
        # date는 front matter 맨 끝에 둔다(블록 리스트 tags 사이에 끼우면 YAML이 깨짐)
        front = re.sub(r"^date\s*:.*(\r?\n|$)", "", front, flags=re.MULTILINE).rstrip()
        front += f"\ndate: {date_line}"
        target = POSTS / f"{now_kst:%Y-%m-%d}-{path.stem}.md"
        n = 2
        while target.exists():
            target = POSTS / f"{now_kst:%Y-%m-%d}-{path.stem}-{n}.md"
            n += 1
        if data.get("mathjax") is True:  # 초안의 Obsidian 수식($x$)을 kramdown 수식($$x$$)으로
            body = to_kramdown(body)
        content = f"---\n{front}\n---\n{body}"
        print(f"게시: {path.name} → {target.relative_to(ROOT).as_posix()}", flush=True)
        if DRY_RUN:
            print(content[:600])
        else:
            target.write_text(content, encoding="utf-8", newline="\n")
            path.unlink()
        status.append(f"- {stamp()} 📤 게시: {target.relative_to(ROOT).as_posix()}")
    return status


# ---------- 1. 초안 ----------

def seen_urls():
    """이미 글/초안/기록에 등장한 링크. 실패 기록은 MAX_FAILURES번 쌓여야 포기한 것으로 본다(503 같은 일시적 오류는 다음 실행에서 재시도)"""
    seen = set()
    files = list(POSTS.glob("*.md")) + [p for p in DRAFTS.glob("*.md") if p not in (INBOX, STATUS)]
    for p in files:
        seen.update(norm_url(u) for u in find_urls(p.read_text(encoding="utf-8")))
    failures = Counter()
    for line in read_status():
        urls = {norm_url(u) for u in find_urls(line)}
        if "❌" in line:
            failures.update(urls)
        else:
            seen.update(urls)
    seen.update(u for u, n in failures.items() if n >= MAX_FAILURES)
    return seen


def article_tags():
    """기존 아티클 글의 태그를 많이 쓴 순서로 (뉴스레터·BDAI 제외)"""
    counts = Counter()
    for p in POSTS.glob("*.md"):
        parts = split_front(p.read_text(encoding="utf-8"))
        if not parts:
            continue
        try:
            data = yaml.safe_load(parts[0]) or {}
        except yaml.YAMLError:
            continue
        cats, tags = data.get("categories") or [], data.get("tags") or []
        cats = [cats] if isinstance(cats, str) else cats
        tags = [tags] if isinstance(tags, str) else tags
        if "News" in cats or "bdai" in tags:
            continue
        counts.update(str(t) for t in tags if str(t) != "article")
    return [t for t, _ in counts.most_common(40)]


def fetch_article(url):
    """(제목, 본문). 본문을 못 얻으면 ("", "")"""
    import trafilatura

    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return "", ""
    raw = trafilatura.extract(downloaded, output_format="json", with_metadata=True, include_comments=False)
    if not raw:
        return "", ""
    doc = json.loads(raw)
    return (doc.get("title") or "").strip(), (doc.get("text") or "").strip()


def fetch_with_gemini(client, url):
    """직접 못 읽는 페이지는 Gemini의 url_context 도구로 원문을 받아온다"""
    from google.genai import types
    from gemini_util import call_gemini

    prompt = f"""다음 페이지를 읽고, 첫 줄에 원문 제목을 "TITLE: 제목" 형식으로 쓰고
빈 줄 다음에 본문 내용을 원문 언어 그대로 최대한 빠짐없이 옮겨 줘. 요약하거나 설명을 덧붙이지 마.
{url}"""
    config = types.GenerateContentConfig(tools=[types.Tool(url_context=types.UrlContext())])
    text = call_gemini(client, prompt, config=config)
    title = ""
    m = re.match(r"\s*TITLE:\s*(.+)", text)
    if m:
        title = m.group(1).strip()
        text = text[m.end():]
    return title, text.strip()


DRAFT_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "title": {"type": "STRING"},
        "description": {"type": "STRING"},
        "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
        "body": {"type": "STRING"},
    },
    "required": ["title", "description", "tags", "body"],
}


def write_draft_json(client, url, title, text, known_tags):
    from google.genai import types
    from gemini_util import call_gemini

    prompt = f"""아래 영어 글을 내 기술 블로그의 '아티클' 글 초안으로 정리해 줘. 나중에 내가 직접 다듬어서 올릴 거야.

[원문 URL]
{url}

[원문 제목]
{title or "(알 수 없음 - 본문을 보고 원문 제목을 찾아 줘)"}

[원문 본문]
{text[:MAX_SOURCE_CHARS]}

[출력 항목]
- title: 원문 제목을 영어 그대로. 번역하지 말 것.
- description: 글 목록에 보일 한 줄 한국어 요약. 40~60자, "~라는 글 요약" 또는 "~를 정리" 같은 명사형으로 끝낼 것.
- tags: 이 글의 주제 태그 2~3개. 아래 기존 태그 중에 맞는 게 있으면 그 표기 그대로 쓰고, 없을 때만 짧은 새 태그를 만들 것. "article"은 넣지 말 것.
  기존 태그: {", ".join(known_tags) if known_tags else "(없음)"}
- body: 본문 마크다운. 아래 스타일을 정확히 따를 것.

[body 스타일]
- 원문의 핵심 주장을 4~6개로 나눠 "### 1. 소제목" 형식의 번호 소제목을 붙인다. 소제목은 그 주장을 한 문장으로 요약한 한국어.
- 각 소제목 아래에 2~3줄. 한 줄에 한 문장, 줄마다 줄바꿈. 문장은 "~함", "~임", "~한다", "~이다" 같은 간결한 한국어로.
- 원문의 고유명사, 제품명, 기술 용어는 영어 그대로 써도 된다. 필요하면 괄호로 짧은 예시를 덧붙인다.
- 소제목 사이에는 빈 줄 하나. <br/> 태그, 굵게, 이모지, 도입 인사, 맺음말, 원문 링크는 쓰지 말 것(원문 링크와 내 감상은 내가 따로 붙인다).
- 원문에 없는 내용을 지어내지 말 것.

[body 예시 형식]
### 1. AGI에 대한 낭만화된 믿음이 기술적 현실을 흐리게 함

AGI가 세상을 바꿀 것이라는 극단적 가치 평가가 실질적인 엔지니어링과 비용 문제를 가리게 함
확증할 수 없는 가정에 기대기 때문에 환경 파괴 같은 외부 비용을 경시하게 됨

### 2. ...
"""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=DRAFT_SCHEMA,
    )
    return json.loads(call_gemini(client, prompt, config=config))


def clean_body(body):
    body = body.strip()
    if body.startswith("```"):
        body = re.sub(r"\A```\w*\n|\n```\s*\Z", "", body).strip()
    body = re.sub(r"<br\s*/?>", "", body)
    return re.sub(r"\n{3,}", "\n\n", body)


def render_draft(url, draft):
    title = " ".join(str(draft["title"]).split())
    description = " ".join(str(draft["description"]).split())
    tags = ["article"]
    for t in draft.get("tags") or []:
        t = " ".join(str(t).split())
        if t and t.lower() != "article" and t not in tags:
            tags.append(t)
    tags = tags[:4]
    q = lambda s: json.dumps(s, ensure_ascii=False)  # JSON 문자열은 그대로 올바른 YAML 문자열
    return f"""---
layout: post
title: {q(title)}
subtitle:
description: {q(description)}
tags: [{", ".join(q(t) for t in tags)}]
date: {now_kst:%Y-%m-%d %H:%M:%S +0900}
mathjax: false
author: Geunyeong Cho
published: false
---

원문 : [{url}]({url})

{clean_body(draft["body"])}

<!-- ✏️ 마지막에 내 생각 한두 줄 쓰고, 다 고쳤으면 위의 published를 true로 -->
"""


def draft_path(title):
    slug = slugify(title)
    taken = {p.stem for p in DRAFTS.glob("*.md")} | {re.sub(r"^\d{4}-\d{1,2}-\d{1,2}-", "", p.stem) for p in POSTS.glob("*.md")}
    name, n = slug, 2
    while name in taken:
        name, n = f"{slug}-{n}", n + 1
    return DRAFTS / f"{name}.md"


def make_drafts():
    if not INBOX.exists():
        return []
    seen = seen_urls()
    new = []
    for u in find_urls(INBOX.read_text(encoding="utf-8")):
        if is_paper_url(u):  # 논문 링크는 paper_review가 처리
            continue
        if norm_url(u) not in seen and norm_url(u) not in {norm_url(x) for x in new}:
            new.append(u)
    if not new:
        print("수집함에 새 링크 없음", flush=True)
        return []
    print(f"새 링크 {len(new)}개: {new}", flush=True)

    from gemini_util import make_client
    client = make_client()
    known_tags = article_tags()
    status = []
    for url in new[:MAX_NEW_PER_RUN]:
        try:
            print(f"[{url}] 본문 가져오는 중...", flush=True)
            title, text = fetch_article(url)
            if len(text) < 500:
                print("      직접 추출 실패 → Gemini url_context로 시도", flush=True)
                title2, text = fetch_with_gemini(client, url)
                title = title or title2
            if len(text) < 300:
                raise RuntimeError("본문을 가져오지 못함")
            print(f"      제목: {title!r}, {len(text)}자 → 초안 작성 중...", flush=True)
            draft = write_draft_json(client, url, title, text, known_tags)
            if title:
                draft["title"] = title
            path = draft_path(draft["title"])
            content = render_draft(url, draft)
            if DRY_RUN:
                print(f"DRY_RUN: {path.relative_to(ROOT).as_posix()}\n{content}")
            else:
                path.write_text(content, encoding="utf-8", newline="\n")
            print(f"      저장: {path.name}", flush=True)
            status.append(f"- {stamp()} ✅ 초안: [[{path.stem}]] ← {url}")
        except Exception as e:
            reason = " ".join(str(e).split())[:200]
            print(f"      실패: {type(e).__name__}: {reason}", flush=True)
            n = sum(1 for l in read_status() if "❌" in l and norm_url(url) in {norm_url(x) for x in find_urls(l)}) + 1
            status.append(f"- {stamp()} ❌ 실패 ({n}/{MAX_FAILURES}): {url} — {reason}")
    if len(new) > MAX_NEW_PER_RUN:
        print(f"나머지 {len(new) - MAX_NEW_PER_RUN}개는 다음 실행에서 처리", flush=True)
    return status


if __name__ == "__main__":
    status = publish_drafts() + make_drafts()
    if status:
        write_status(status)

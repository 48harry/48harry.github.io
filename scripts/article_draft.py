"""아티클 초안 자동화

1. _drafts/의 초안 중 front matter가 published: true인 것 → 오늘 날짜로 _posts/에 옮겨 게시 (Actions, push 때)
2. 직접 쓸 글: _drafts/에 _templates/draft-post.md 그대로인 빈 노트(새 글.md)를 늘 하나 둔다.
   이름을 안 바꾸고 게시하면 주소는 제목(영문) 또는 시각으로 만든다.

3. 수집함(_inbox.md)의 새 링크 → 아티클 초안. Claude Duet 예약 실행이 맡는다(scripts/duet.py, docs/duet-runs.md).
   prepare()가 원문을 받아 .duet_work/article/<키>/ 작업 폴더를 만들고, Duet이 result.json을 쓰면
   finalize()가 초안과 상태 줄을 만든다. 원문을 직접 못 받은 링크(partial)는 Duet이 웹에서 읽는다.
4. (이 PC에서만) Obsidian Web Clipper로 _drafts/_clips/에 저장한 원문 전체로 초안:
   python scripts/article_draft.py --clips prepare → (이 PC의 Claude Code가 result.json 작성) → --clips finalize.
   저장소가 공개라서 남의 글 전문이 올라가지 않게 _clips/는 .gitignore에 있고, 초안을 만든 클립은 지운다.

수집함은 사용자 파일이라 이 스크립트는 읽기만 한다(obsidian-git과 충돌 방지).
결과는 _drafts/_status.md에 남긴다. 실패한 링크는 MAX_FAILURES번까지 다시 시도한다.
"""
import hashlib
import json
import logging
import os
import re
import shutil
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

import yaml

from math_md import to_kramdown
from tags import normalize_tags
from paper_ids import is_paper_url

log = logging.getLogger(__name__)

ROOT = Path(os.environ.get("ARTICLE_ROOT") or Path(__file__).resolve().parent.parent)
DRAFTS = ROOT / "_drafts"
POSTS = ROOT / "_posts"
INBOX = DRAFTS / "_inbox.md"
CLIPS = DRAFTS / "_clips"
STATUS = DRAFTS / "_status.md"
DRY_RUN = os.environ.get("DRY_RUN") == "true"
MAX_NEW_PER_RUN = 5
MAX_FAILURES = 3
MAX_SOURCE_CHARS = 150_000  # 긴 글의 뒷부분이 잘리지 않게
STATUS_KEEP = 200
BLANK_TEMPLATE = ROOT / "_templates" / "draft-post.md"
BLANK_NAME = "새 글"
BLANK_NAME_RE = re.compile(rf"^{BLANK_NAME}( \d+)?$")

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
    url = clean_url(url).rstrip("/")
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
        log.info("DRY_RUN: _status.md에 추가될 줄:\n" + "\n".join(lines))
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
        if not str(data.get("title") or "").strip():
            status.append(f"- ⚠️ 게시 보류: [[{path.stem}]] — 제목(title)이 비어 있음")
            continue
        slug = path.stem
        if BLANK_NAME_RE.match(slug):  # 빈 템플릿 이름 그대로면 제목으로 주소를 만든다(한글 제목이면 시각으로)
            slug = slugify(str(data["title"]))
            if slug == "article":
                slug = f"post-{now_kst:%H%M}"
        # date는 front matter 맨 끝에 둔다(블록 리스트 tags 사이에 끼우면 YAML이 깨짐)
        front = re.sub(r"^date\s*:.*(\r?\n|$)", "", front, flags=re.MULTILINE).rstrip()
        front += f"\ndate: {date_line}"
        target = POSTS / f"{now_kst:%Y-%m-%d}-{slug}.md"
        n = 2
        while target.exists():
            target = POSTS / f"{now_kst:%Y-%m-%d}-{slug}-{n}.md"
            n += 1
        if data.get("mathjax") is True:  # 초안의 Obsidian 수식($x$)을 kramdown 수식($$x$$)으로
            body = to_kramdown(body)
        content = f"---\n{front}\n---\n{body}"
        log.info(f"게시: {path.name} → {target.relative_to(ROOT).as_posix()}")
        if DRY_RUN:
            log.info(content[:600])
        else:
            target.write_text(content, encoding="utf-8", newline="\n")
            path.unlink()
        status.append(f"- {stamp()} 📤 게시: {target.relative_to(ROOT).as_posix()}")
    return status


# ---------- 3. 빈 새 글 템플릿 ----------

def _norm(text):
    return "\n".join(l.rstrip() for l in text.replace("\r\n", "\n").strip().split("\n"))


def ensure_blank_draft():
    """_drafts/에 손대지 않은 빈 템플릿(새 글.md)이 하나도 없으면 하나 만든다. 쓰기 시작하면 다음 실행에서 또 생긴다."""
    if not BLANK_TEMPLATE.exists():
        log.warning(f"템플릿 없음: {BLANK_TEMPLATE.relative_to(ROOT).as_posix()}")
        return
    template = BLANK_TEMPLATE.read_text(encoding="utf-8")
    want = _norm(template)
    for path in DRAFTS.glob("*.md"):
        if _norm(path.read_text(encoding="utf-8")) == want:
            return
    target, n = DRAFTS / f"{BLANK_NAME}.md", 2
    while target.exists():
        target = DRAFTS / f"{BLANK_NAME} {n}.md"
        n += 1
    log.info(f"빈 새 글 템플릿: {target.relative_to(ROOT).as_posix()}")
    if not DRY_RUN:
        target.write_text(template, encoding="utf-8", newline="\n")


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


TRACKING_PARAMS = re.compile(r"^(r|s|ref|ref_src|source|fbclid|gclid|utm_\w+)$", re.IGNORECASE)
MIN_TEXT = 500
PARTIAL_NOTE = "\n<!-- ⚠️ 원문 사이트가 막아서 전체 본문 대신 Duet이 웹에서 읽은 내용으로 쓴 초안. 원문과 꼭 대조할 것 -->\n"


def clean_url(url):
    """추천인·추적용 쿼리(?r=, utm_ 등)를 뺀 주소. 중복 판단과 원문 링크에 쓴다"""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

    p = urlsplit(url)
    query = urlencode([(k, v) for k, v in parse_qsl(p.query) if not TRACKING_PARAMS.match(k)])
    return urlunsplit((p.scheme, p.netloc, p.path, query, ""))


def extract_html(html):
    import trafilatura

    raw = trafilatura.extract(html, output_format="json", with_metadata=True, include_comments=False)
    if not raw:
        return "", ""
    doc = json.loads(raw)
    return (doc.get("title") or "").strip(), (doc.get("text") or "").strip()


FETCH_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; 48harry-blog-bot; +https://48harry.github.io)"}
FETCH_TIMEOUT = 30


def _via_trafilatura(url):
    """원문 HTML 을 requests 로 받아 trafilatura 로 본문만 뽑는다.
    trafilatura.fetch_url 은 프록시·CA 환경 변수를 따르지 않아 Duet 실행 환경에서는 허용된 도메인도 못 받으므로
    requests(HTTPS_PROXY, REQUESTS_CA_BUNDLE 을 따름)로 받는다"""
    import requests

    r = requests.get(url, headers=FETCH_HEADERS, timeout=FETCH_TIMEOUT)
    r.raise_for_status()
    return extract_html(r.text) if r.text else ("", "")


def fetch_article(url):
    """(제목, 본문). 본문을 못 얻으면 ("", "")"""
    try:
        return _via_trafilatura(clean_url(url))
    except Exception as e:
        log.info(f"      trafilatura: {type(e).__name__}: {' '.join(str(e).split())[:120]}")
        return "", ""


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


def draft_prompt(url, title, text, known_tags):
    """초안 작성 지시문. 답은 DRAFT_SCHEMA 모양의 JSON({title, description, tags, body}). 스키마는 duet_work.to_json_schema 로 바꿔 쓴다"""
    return f"""아래 영어 글을 내 기술 블로그의 '아티클' 글 초안으로 정리해 줘. 나중에 내가 직접 다듬어서 올릴 거야.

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

[가장 중요한 원칙: 원문에 충실할 것]
이 초안만 읽은 사람이 원문을 읽은 사람과 같은 판단을 내릴 수 있어야 한다. 짧게 만드는 것보다 이게 우선이다.
- 주장마다 저자가 그 주장을 뒷받침하려고 든 근거를 반드시 함께 쓸 것: 연구·실험(누가, 언제, 무엇을 관찰했는지), 수치, 사례, 인용, 논리 전개.
  주장만 남기고 근거를 빼면 "근거 없는 저자 생각"처럼 읽히므로 절대 생략하지 말 것.
- 저자가 밝힌 글의 성격과 확신의 정도를 그대로 옮길 것. 저자가 가설·추측·개인 경험이라고 했으면 그렇게, 실증됐다고 했으면 그렇게.
  원문보다 단정적으로 쓰지도, 약하게 쓰지도 말 것. "~라고 주장한다", "~라는 가설이다", "~연구에서 관찰됐다"처럼 출처의 성격이 드러나게.
- 저자가 스스로 인정한 한계, 반론에 대한 답, 검증 방법(어떻게 하면 틀렸다고 확인할 수 있는지)을 제시했다면 그것도 포함할 것.
- 원문에 없는 내용을 지어내거나, 여러 주장을 합쳐서 원문에 없는 결론을 만들지 말 것.
- 원문의 구조를 따를 것. 원문이 번호 붙은 가설·단계·항목으로 짜여 있으면 그 번호와 순서를 그대로 쓴다.

[body 스타일]
- 맨 앞에 한 줄: "글의 성격: ..." 으로 저자가 누구인지(원문에 있으면)와 이 글이 어떤 종류인지(연구 결과 정리, 경험담, 가설 제시 에세이, 의견 글 등), 근거의 성격을 한두 문장으로.
  저자가 자기 주장의 근거 수준이나 한계를 직접 밝혔다면(예: "증명도 실증 근거도 없다", "개인 경험이다", "예비 결과다") 반드시 이 줄에 그대로 넣을 것.
- 그다음 원문의 핵심 주장마다 "### 1. 소제목" 형식의 번호 소제목. 개수는 원문 구조에 맞게(보통 4~8개). 소제목은 그 주장을 한 문장으로 요약한 한국어.
- 각 소제목 아래에 주장 1~2줄, 이어서 근거 1~4줄. 근거 줄은 "근거: "로 시작하는 줄 하나 이상으로 쓰면 된다. 한 줄에 한 문장, 줄마다 줄바꿈.
- 문장은 "~한다", "~이다" 같은 평서형 어미로 끝내는 간결한 한국어로. "~함", "~임", "~됨" 같은 명사형 종결은 쓰지 말 것.
- 원문의 고유명사, 연구자 이름, 제품명, 기술 용어는 영어 그대로 써도 된다.
- 소제목 사이에는 빈 줄 하나. <br/> 태그, 굵게, 이모지, 도입 인사, 맺음말, 원문 링크는 쓰지 말 것(원문 링크와 내 감상은 내가 따로 붙인다).

[body 예시 형식]
글의 성격: 연구자 출신 저자가 업계 사례와 통계를 근거로 AGI 담론을 비판하는 의견 글

### 1. AGI에 대한 낭만화된 믿음이 기술적 현실을 흐리게 한다

AGI가 세상을 바꿀 것이라는 극단적 가치 평가가 실질적인 엔지니어링과 비용 문제를 가리게 한다고 주장한다
근거: 확률과 가치를 검증할 수 없는 가정에 두는 기대값 논리가 내부 의사결정에 쓰인다는 점을 든다
근거: 데이터센터 전력 사용량 증가 통계를 들어 외부 비용이 이미 발생하고 있다고 지적한다

### 2. ...
"""


def sanitize_liquid(text):
    """Jekyll Liquid가 {{ }}, {% %}를 태그로 읽지 않게 띄운다(수식의 \\frac{{a}}, 글 속 템플릿 코드 등).
    {% 가 남으면 사이트 빌드 전체가 'Unknown tag'로 멈춘다"""
    text = re.sub(r"\{(?=[{%])", "{ ", text)
    return re.sub(r"(?<=\})\}", " }", text)


def clean_body(body):
    body = body.strip()
    if body.startswith("```"):
        body = re.sub(r"\A```\w*\n|\n```\s*\Z", "", body).strip()
    body = re.sub(r"<br\s*/?>", "", body)
    return re.sub(r"\n{3,}", "\n\n", body)


def render_draft(url, draft, partial=False):
    title = " ".join(str(draft["title"]).split())
    description = " ".join(str(draft["description"]).split())
    tags = ["article"]
    for t in normalize_tags(draft.get("tags") or []):  # 영어 별칭은 기존 한국어 태그로
        if t.lower() != "article" and t not in tags:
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
{PARTIAL_NOTE if partial else ""}
{clean_body(draft["body"])}

<!-- ✏️ 마지막에 내 생각 한두 줄 쓰고, 다 고쳤으면 위의 published를 true로 -->
"""


def draft_path(title, versioned=False):
    """새 초안 파일 경로. versioned면 같은 글의 새 버전이므로 <slug>-v2, -v3 ..."""
    slug = slugify(title)
    taken = {p.stem for p in DRAFTS.glob("*.md")} | {re.sub(r"^\d{4}-\d{1,2}-\d{1,2}-", "", p.stem) for p in POSTS.glob("*.md")}
    n = 2
    name = f"{slug}-v{n}" if versioned else slug
    while name in taken:
        name = f"{slug}-v{n}" if versioned else f"{slug}-{n}"
        n += 1
    return DRAFTS / f"{name}.md"


def new_links():
    """(초안을 만들 새 링크 목록, 재생성 여부). 수동 재생성(REGENERATE_URL)이면 이미 처리한 링크라도 고른다"""
    regen = [u.strip() for u in os.environ.get("REGENERATE_URL", "").split() if u.strip()]
    if regen:
        return regen, True
    if not INBOX.exists():
        return [], False
    seen = seen_urls()
    new = []
    for u in find_urls(INBOX.read_text(encoding="utf-8")):
        if is_paper_url(u):  # 논문 링크는 paper_review가 처리
            continue
        if norm_url(u) not in seen and norm_url(u) not in {norm_url(x) for x in new}:
            new.append(u)
    return new, False


# ---------- 4. Duet 작업 폴더 (수집함·클립 → 초안) ----------

ARTICLE_JOB = "article"
CLIPS_JOB = "clips"
SOURCE_FILE_LINE = "(같은 폴더의 source.txt 파일 전체. 먼저 끝까지 읽을 것)"
PARTIAL_PROMPT = """
[원문을 못 읽었을 때]
source.txt 가 비었거나 짧다. 원문 URL 을 웹에서 직접 읽고 써라. 읽은 본문은 source.txt 에 덮어써라.
웹에서도 읽을 수 없으면 result.json 대신 skip.txt 에 이유를 한 줄로 쓴다.
"""


def host(url):
    """링크의 도메인(www. 뺌). 원문을 못 받은 사이트를 상태 줄과 로그에 남겨 네트워크 허용 목록에 넣을 수 있게"""
    from urllib.parse import urlsplit

    return re.sub(r"^www\.", "", (urlsplit(url).hostname or "").lower())


def draft_schema():
    """Duet 이 쓰는 result.json 의 JSON Schema. DRAFT_SCHEMA 와 같고 description 길이만 더 묶는다"""
    import duet_work

    schema = duet_work.to_json_schema(DRAFT_SCHEMA)
    schema["properties"]["description"]["maxLength"] = 120
    return schema


def validate_draft(data):
    """finalize 전 검증. 문제 목록(없으면 빈 목록)"""
    import duet_work

    errors = duet_work.validate(data, draft_schema())
    if not errors and "### 1." not in data["body"]:
        errors.append("body에 '### 1.' 소제목이 없음")
    return errors


def read_draft(folder):
    """작업 폴더의 result.json 을 검증해 돌려준다. 건너뜀·없음·형식 오류는 RuntimeError"""
    import duet_work

    data = duet_work.read_result(folder)
    if isinstance(data, duet_work.Skipped):
        raise RuntimeError(f"초안 작성 건너뜀: {data.reason}")
    errors = validate_draft(data)
    if errors:
        raise RuntimeError("result.json 형식 오류: " + "; ".join(errors[:5]))
    return data


def prepare():
    """Duet 실행용: 수집함의 새 링크마다 원문을 받아 .duet_work/article/<키>/ 작업 폴더를 만든다"""
    import duet_work

    duet_work.clear(ARTICLE_JOB)
    new, regen = new_links()
    if not new:
        log.info("수집함에 새 링크 없음")
        return []
    log.info(f"새 링크 {len(new)}개: {new}")
    known_tags = article_tags()
    folders, blocked = [], []
    for url in new[:MAX_NEW_PER_RUN]:
        log.info(f"[{url}] 본문 가져오는 중...")
        title, text = fetch_article(url)
        partial = len(text) < MIN_TEXT
        if partial:
            log.warning(f"      직접 추출 실패({host(url)}) → Duet이 웹에서 직접 읽도록 표시")
            blocked.append(host(url))
        key = hashlib.sha1(norm_url(url).encode("utf-8")).hexdigest()[:10]
        folder = duet_work.new_folder(ARTICLE_JOB, key)
        task = {"url": clean_url(url), "inbox_url": url, "title": title, "partial": partial,
                "known_tags": known_tags, "regen": regen}
        prompt = draft_prompt(clean_url(url), title, SOURCE_FILE_LINE, known_tags)
        if partial:
            prompt += PARTIAL_PROMPT
        duet_work.write_task(folder, task, prompt, draft_schema(), source=text[:MAX_SOURCE_CHARS])
        log.info(f"      준비: {folder.relative_to(ROOT).as_posix()} (제목 {title!r}, {len(text)}자)")
        folders.append(folder)
    if len(new) > MAX_NEW_PER_RUN:
        log.info(f"나머지 {len(new) - MAX_NEW_PER_RUN}개는 다음 실행에서 처리")
    if blocked:
        log.info(f"원문을 직접 못 받은 도메인: {', '.join(sorted(set(blocked)))}")
    return folders


def save_draft(path, content):
    if DRY_RUN:
        log.info(f"DRY_RUN: {path.relative_to(ROOT).as_posix()}\n{content}")
    else:
        path.write_text(content, encoding="utf-8", newline="\n")
    log.info(f"      저장: {path.name}")


def failure_line(url, reason):
    n = sum(1 for l in read_status() if "❌" in l and norm_url(url) in {norm_url(x) for x in find_urls(l)}) + 1
    return f"- {stamp()} ❌ 실패 ({n}/{MAX_FAILURES}): {url} — {reason}"


def finalize():
    """Duet 실행용: 작업 폴더마다 result.json 으로 초안을 만들거나 실패를 기록하고, 끝난 폴더는 지운다"""
    import duet_work

    status = []
    for folder in duet_work.folders(ARTICLE_JOB):
        task = duet_work.read_task(folder)
        url = task["inbox_url"]
        log.info(f"[{url}]")
        try:
            draft = read_draft(folder)
            if task["title"]:
                draft["title"] = task["title"]
            path = draft_path(draft["title"], versioned=task["regen"])
            save_draft(path, render_draft(task["url"], draft, task["partial"]))
            warn = (f" ⚠️ {host(url)} 원문을 직접 못 받아 Duet이 웹에서 읽은 내용으로 작성(빠진 내용이 있을 수 있음)"
                    if task["partial"] else "")
            status.append(f"- {stamp()} ✅ 초안: [[{path.stem}]] ← {url}{warn}")
        except Exception as e:  # 예상 못 한 예외도 그 링크의 실패로 남기고 다음 링크로(앞 링크의 ✅ 기록이 사라지지 않게)
            reason = " ".join(str(e).split())[:200]
            if not isinstance(e, RuntimeError):
                reason = f"{type(e).__name__}: {reason}"
            if task["partial"]:
                reason = f"{host(url)} 원문을 직접 못 받음, {reason}"
            log.warning(f"      실패: {reason}")
            status.append(failure_line(url, reason))
        if not DRY_RUN:
            shutil.rmtree(folder)
    if status:
        write_status(status)
    return status


def prepare_clips():
    """(이 PC에서만) _drafts/_clips/의 Web Clipper 노트마다 .duet_work/clips/<클립 이름>/ 작업 폴더를 만든다"""
    import duet_work

    duet_work.clear(CLIPS_JOB)
    clips = sorted(CLIPS.glob("*.md")) if CLIPS.exists() else []
    if not clips:
        log.info(f"{CLIPS.relative_to(ROOT).as_posix()}/에 클립이 없습니다")
        return []
    known_tags = article_tags()
    seen = seen_urls()
    folders = []
    for clip in clips:
        text = clip.read_text(encoding="utf-8")
        parts = split_front(text)
        data, body = {}, text
        if parts:
            try:
                data = yaml.safe_load(parts[0]) or {}
            except yaml.YAMLError:
                data = {}
            body = parts[1]
        urls = [str(data.get(k)) for k in ("source", "url") if data.get(k)] or find_urls(body)[:1]
        if not urls:
            log.info(f"[{clip.name}] 원문 링크(source 속성)가 없어 건너뜀")
            continue
        url = clean_url(urls[0])
        title = " ".join(str(data.get("title") or "").split())
        if len(body.strip()) < 300:
            log.info(f"[{clip.name}] 본문이 너무 짧아 건너뜀 ({len(body.strip())}자)")
            continue
        folder = duet_work.new_folder(CLIPS_JOB, clip.stem)
        task = {"url": url, "title": title, "clip": clip.name, "versioned": norm_url(url) in seen}
        duet_work.write_task(folder, task, draft_prompt(url, title, SOURCE_FILE_LINE, known_tags), draft_schema(),
                             source=body.strip()[:MAX_SOURCE_CHARS])
        log.info(f"[{clip.name}] {url}, {len(body)}자 → {folder.relative_to(ROOT).as_posix()}")
        folders.append(folder)
    return folders


def finalize_clips():
    """(이 PC에서만) result.json 으로 초안을 만들고 클립을 지운다. _status.md는 건드리지 않는다(obsidian-git 충돌 방지)"""
    import duet_work

    written = []
    for folder in duet_work.folders(CLIPS_JOB):
        task = duet_work.read_task(folder)
        try:
            draft = read_draft(folder)
        except RuntimeError as e:
            log.warning(f"[{task['clip']}] 실패: {e}")
            continue
        if task["title"]:
            draft["title"] = task["title"]
        path = draft_path(draft["title"], versioned=task["versioned"])
        save_draft(path, render_draft(task["url"], draft))
        if not DRY_RUN:
            (CLIPS / task["clip"]).unlink(missing_ok=True)
            shutil.rmtree(folder)
        written.append(path.name)
    return written


def main(argv=None):
    """인자 없음: 게시 + 빈 새 글 템플릿 + 상태 기록(초안은 Duet 몫). --clips prepare|finalize: 클립으로 초안"""
    argv = argv or []
    if "--clips" in argv:
        i = argv.index("--clips") + 1
        step = argv[i] if i < len(argv) else ""
        if step == "prepare":
            folders = prepare_clips()
            for folder in folders:
                log.info(f"작성할 폴더: {folder.as_posix()}")
            log.info(f"작성할 클립 {len(folders)}개")
        elif step == "finalize":
            finalize_clips()
        else:
            log.error("사용법: python scripts/article_draft.py --clips prepare|finalize")
            return 2
        return 0
    status = publish_drafts()
    ensure_blank_draft()
    if status:
        write_status(status)
    return 0


if __name__ == "__main__":
    import sys

    from logsetup import setup_logging

    setup_logging()
    sys.exit(main(sys.argv[1:]))

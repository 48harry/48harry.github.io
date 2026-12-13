import json
import logging
import os
import re
from datetime import datetime, timezone, timedelta
import requests
import yaml
from google.genai import types
from gemini_util import call_gemini, make_client
from tags import normalize_tags

log = logging.getLogger(__name__)

KST = timezone(timedelta(hours=9))
now_kst = datetime.now(KST)
date_str = now_kst.strftime("%Y-%m-%d")
# 글 시각은 매일 09:00으로 통일. 9시 전에 수동 실행하면 미래 시각이 되어 글이 숨겨지므로 실제 시각을 씀
post_time = min(now_kst, now_kst.replace(hour=9, minute=0, second=0, microsecond=0))
datetime_jekyll = post_time.strftime("%Y-%m-%d %H:%M:%S +0900")


def fetch_hacker_news(top_n=3):
    """Hacker News 상위 N개 기사 수집"""
    top_ids = requests.get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=10).json()
    articles = []
    for item_id in top_ids[:15]:
        item = requests.get(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json", timeout=10).json()
        if item and item.get("type") == "story" and item.get("url"):
            articles.append({
                "title": item.get("title"),
                "url": item.get("url"),
                "score": item.get("score", 0)
            })
        if len(articles) >= top_n:
            break
    return articles


def fetch_quote():
    """오늘의 명언 API 수집"""
    try:
        res = requests.get("https://zenquotes.io/api/today", timeout=10).json()
        return f'"{res[0]["q"]}" - {res[0]["a"]}'
    except Exception:
        return '"Simplicity is prerequisite for reliability." - Edsger W. Dijkstra'


def generate_blog_post(client, articles, quote):
    """Gemini API로 블로그용 Jekyll Markdown만 생성"""
    articles_text = "\n".join(
        [f"- 제목: {a['title']} / URL: {a['url']} / 점수: {a['score']}" for a in articles]
    )

    prompt = f"""
너는 데이터 분석, MLOps, AI 시스템 아키텍처를 전문으로 다루는 시니어 테크 엔지니어링 블로거야. 
아래 제공된 3개의 기사를 바탕으로 GitHub Pages(Jekyll)에 바로 올릴 수 있는 마크다운(.md) 포스트를 작성해 줘.

[기사 데이터]
{articles_text}

[오늘의 명언]
{quote}

[필수 출력 규칙 - 위반 시 에러 발생]
1. 맨 첫 줄은 무조건 --- 기호로 시작해야 하며, 절대로 백틱(```markdown)으로 감싸지 마.
2. YAML Front Matter의 각 항목은 반드시 아래와 같이 정확히 줄바꿈(Newline)을 적용해 줘:

---
layout: post
title: "[3개 기사의 핵심을 관통하는 매력적인 테크 제목]"
date: {datetime_jekyll}
categories: [Tech, News]
tags: [Hacker News, Tech Trend]
keywords: ["키워드1", "키워드2", "키워드3", "키워드4"]
---

3. 본문 작성 및 기사 요약 규칙:
   - 도입부는 2~3줄로 오늘 다룰 핵심 주제를 흥미롭게 요약할 것.
   - 각 기사별로 아래 서식을 엄격히 준수하여 풍부한 내용으로 작성할 것:

   ### [기사 1 제목]
   - **원문 읽기:** [Hacker News 기사 링크 바로가기](기사1_URL)
   - **핵심 요약:**
     * (기사 핵심 내용 1 - 상세하게 작성)
     * (기사 핵심 내용 2 - 상세하게 작성)
     * (기사 핵심 내용 3 - 상세하게 작성)
   - **💡 데이터/AI 엔지니어의 시선:** (이 기술이나 소식이 AI, MLOps, 백엔드, 데이터 파이프라인 관점에서 어떤 의미를 갖는지 시니어 엔지니어의 깊이 있는 인사이트를 덧붙일 것. 추가할만한 설명이 있으면 자세하게 기술해도 좋아.)

4. 제목(title) 및 본문에 쌍따옴표(")를 중첩해서 사용하여 YAML 문법 에러가 나지 않도록 주의할 것.

5. 약간의 위트를 추가해도 좋아.

6. 자기소개는 생략하고 규칙에 따라서만 작성해줘. 네가 어떤 직군을 가지는지, 직업이 뭔지는 본문이나 제목에 설명할 필요가 없어.

7. keywords에는 블로그 홈 화면에서 이 글의 각 기사로 바로 찾아 들어가는 짧은 키워드를 최대 5개 넣을 것.
   - 제품·모델·언어·도구·프로젝트·테크 기업 이름(예: OpenDLSS, Gemini 4, Rust)이나 짧은 기술 주제어(예: 오픈소스, 업스케일링, 데이터 유출)로.
   - 기술 키워드만 넣을 것. 사람 이름, 나라·도시·기관·정부, 정치·경제·법·의학·생물·순수 수학 같은 비기술 주제, 뜻이 모호한 일반 단어(예: Postmortem, Scarcity)는 넣지 말 것.
   - 비기술 기사에는 키워드를 넣지 않아도 되며, 기술 키워드가 4개가 안 되면 있는 만큼만 넣을 것(최소 1개).
   - 각 키워드는 본문에서 그 기사의 ### 제목이나 요약에 쓴 표기 그대로(대소문자, 띄어쓰기까지) 쓸 것.
   - 키워드마다 큰따옴표로 감싸고, 키워드 안에는 따옴표, 쉼표, 콜론, &를 쓰지 말 것.
"""
    blog_md = call_gemini(client, prompt)
    return normalize_post(blog_md)


def normalize_post(blog_md):
    """코드펜스 제거, front matter 검증, date를 실행 시각으로 고정"""
    lines = blog_md.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
    blog_md = "\n".join(lines).strip()

    match = re.match(r"^---\n(.*?)\n---\n", blog_md, re.DOTALL)
    if not match or "title:" not in match.group(1):
        raise ValueError(f"Gemini 응답에 올바른 front matter가 없습니다:\n{blog_md[:500]}")

    front = match.group(1)
    if re.search(r"^date:", front, re.MULTILINE):
        front = re.sub(r"^date:.*$", f"date: {datetime_jekyll}", front, flags=re.MULTILINE)
    else:
        front += f"\ndate: {datetime_jekyll}"
    front = normalize_tag_line(front)
    return f"---\n{front}\n---\n" + blog_md[match.end():]


def normalize_tag_line(front: str) -> str:
    """Gemini가 고정 태그 뒤에 붙인 영어 태그(Security 등)를 기존 한국어 태그로 맞춘다.
    한 줄 목록(tags: [...])만 고치고, 읽을 수 없으면 그대로 둔다."""
    match = re.search(r"^tags:\s*(\[.*\])\s*$", front, re.MULTILINE)
    if not match:
        return front
    try:
        value = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return front
    plain = lambda t: t if re.fullmatch(r"[\w .+-]+", t) else json.dumps(t, ensure_ascii=False)
    line = "tags: [" + ", ".join(plain(t) for t in normalize_tags(value)) + "]"
    return front[: match.start()] + line + front[match.end():]


MAX_KEYWORDS = 5
BAD_KEYWORD_CHARS = set('"\',:&[]#')


def split_post(blog_md):
    """front matter와 본문으로 나눔"""
    match = re.match(r"^---\n(.*?)\n---\n", blog_md, re.DOTALL)
    return match.group(1), blog_md[match.end():]


def news_items(body):
    """### 기사 단위로 자른 본문 (홈 화면이 키워드를 찾아 링크하는 범위). 명언 섹션은 뺌"""
    parts = re.split(r"(?m)^(?=### )", body)
    return [p.strip() for p in parts if p.startswith("### ") and "명언" not in p.splitlines()[0]]


def current_keywords(front):
    match = re.search(r"^keywords:\s*(\[.*\])\s*$", front, re.MULTILINE)
    if not match:
        return []
    try:
        value = json.loads(match.group(1))
    except ValueError:
        return []
    return [k for k in value if isinstance(k, str)]


def pick_keywords(items, candidates):
    """기사 본문에 표기 그대로 있는 것만, 중복 없이, 최대 5개"""
    picked, seen = [], set()
    for k in candidates:
        if not isinstance(k, str):
            continue
        k = k.strip()
        if not k or len(k) > 40 or BAD_KEYWORD_CHARS & set(k) or k.lower() in seen:
            continue
        if not any(k in item for item in items):
            continue  # 본문에 없으면 홈 화면에서 기사로 링크할 수 없음
        picked.append(k)
        seen.add(k.lower())
        if len(picked) == MAX_KEYWORDS:
            break
    return picked


def set_keywords(blog_md, keywords):
    front, body = split_post(blog_md)
    line = "keywords: " + json.dumps(keywords, ensure_ascii=False)
    if re.search(r"^keywords:.*$", front, re.MULTILINE):
        front = re.sub(r"^keywords:.*$", lambda _: line, front, count=1, flags=re.MULTILINE)
    else:
        front += "\n" + line  # 블록 리스트(tags: 다음 줄들)를 깨지 않도록 맨 끝에 추가
    return f"---\n{front}\n---\n" + body


def keyword_prompt(items):
    joined = "\n\n".join(items)
    return f"""
아래는 블로그 글의 기사들이야. 블로그 홈 화면에 떠다니며 각 기사로 링크되는 기술 키워드를 뽑아 줘.

[규칙]
1. 기술 키워드만: 제품·모델·프로그래밍 언어·도구·라이브러리·프로토콜·프로젝트·테크 기업 이름(예: Rust, Gemini 4, PostgreSQL, OpenSSL, Cloudflare)이나 짧은 기술 주제어(예: 데이터 유출, 양자화, 프롬프트 인젝션).
2. 넣지 말 것: 사람 이름, 나라·도시·기관·정부·법원, 정치·경제·법·의학·생물·우주·순수 수학 주제, 뜻이 모호한 일반 단어(예: Postmortem, Scarcity, Big Tech, 인간미).
3. 각 키워드는 아래 본문에 쓰인 표기 그대로(대소문자, 띄어쓰기, 하이픈까지) 복사할 것. 본문에 없는 말을 만들지 말 것.
4. 기술 기사마다 1~2개, 전체 최대 {MAX_KEYWORDS}개. 비기술 기사는 건너뛸 것. 키워드는 짧게(1~4단어).
5. 키워드 안에 따옴표, 쉼표, 콜론, &, 대괄호를 쓰지 말 것.
6. JSON 문자열 배열 하나만 출력할 것. 예: ["Rust", "Nvdriver", "데이터 유출"]

[기사]
{joined}
"""


def extract_keywords(client, blog_md):
    """글과 따로 Gemini를 한 번 더 불러 기술 키워드만 뽑고, 본문 표기와 맞는지 코드로 검사.
    실패하면 글을 쓸 때 나온 키워드 중 본문에 있는 것만 남김. 둘 다 없으면 그대로 둠 (게시는 막지 않음)"""
    front, body = split_post(blog_md)
    items = news_items(body)
    original = current_keywords(front)
    picked = []
    try:
        raw = call_gemini(
            client,
            keyword_prompt(items),
            config=types.GenerateContentConfig(response_mime_type="application/json"),
            attempts_per_model=1,  # 모델당 1번 + 짧은 timeout: Gemini가 막혀도 몇 분 안에 끝나 job 시간 제한(40분)을 넘지 않음
        )
        candidates = json.loads(raw)
        if not isinstance(candidates, list):
            raise ValueError(f"배열이 아님: {raw[:200]}")
        picked = pick_keywords(items, candidates)
        log.info(f"      추출: {candidates} → 채택: {picked}")
    except Exception as e:
        log.warning(f"      키워드 추출 실패, 기존 키워드로 대체: {e}")
    if not picked:
        picked = pick_keywords(items, original)
        log.info(f"      기존 키워드 {original} → 채택: {picked}")
    if not picked:
        log.info("      쓸 수 있는 키워드 없음 → 그대로 둠")
        return blog_md
    return set_keywords(blog_md, picked)


def save_blog_post(markdown_content):
    """Jekyll _posts 폴더에 마크다운 파일 저장 (DRY_RUN이면 출력만)"""
    if os.environ.get("DRY_RUN") == "true":
        log.info(markdown_content)
        log.info("DRY_RUN: 파일을 저장하지 않았습니다.")
        return
    os.makedirs("_posts", exist_ok=True)
    filename = f"_posts/{date_str}-hacker-news-daily.md"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(markdown_content + "\n")
    log.info(f"블로그 포스트 저장 완료: {filename}")


def main():
    """오늘 글이 없으면 HN 수집 → 명언 → Gemini 글 → 키워드 → 저장"""
    post_path = f"_posts/{date_str}-hacker-news-daily.md"
    dry_run = os.environ.get("DRY_RUN") == "true"
    if os.path.exists(post_path) and os.environ.get("FORCE") != "true" and not dry_run:
        log.info(f"{post_path} 이미 있음 → 건너뜀 (덮어쓰려면 force로 수동 실행)")
        return
    log.info("[1/5] Hacker News 수집 중...")
    articles = fetch_hacker_news(top_n=3)
    log.info(f"      {len(articles)}개 기사: {[a['title'] for a in articles]}")
    log.info("[2/5] 명언 수집 중...")
    quote = fetch_quote()
    log.info("[3/5] Gemini로 포스트 생성 중...")
    client = make_client()
    blog_md = generate_blog_post(client, articles, quote)
    log.info(f"      {len(blog_md)}자 생성 완료")
    log.info("[4/5] 기술 키워드 추출 중...")
    blog_md = extract_keywords(make_client(timeout_ms=45_000), blog_md)
    log.info("[5/5] 저장")
    save_blog_post(blog_md)


if __name__ == "__main__":
    from logsetup import setup_logging

    setup_logging()
    main()

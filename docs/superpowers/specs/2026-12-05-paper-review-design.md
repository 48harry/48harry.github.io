# 논문리뷰 자동화 설계 (2026-12-05)

## 왜

TTT layer 논문을 찾아보다가, 새 AI 논문을 꾸준히 접하고 그중 일부를 전문적인 리뷰 글로 남기고 싶어짐.
목표는 두 가지다.
- **새 논문을 꾸준히 훑어보기.** 3일 안팎마다 화제가 된 논문 10개 남짓을 본다.
- **고른 논문만 깊이 있는 리뷰로 남기기.** 글은 소수지만 질이 높아야 한다.

참고 글은 `_posts/2025-10-8-F3 The Open-Source Data File Format for the Future.md`.
짜임은 배경 → 문제 정의 → 목적 → 차별점 → 기대효과 → 마치면서이고, 논문 그림이 들어간다.

## 목표 / 비목표 / 실패 조건

**목표**
- 3일 안팎마다 Hugging Face Daily Papers에서 화제성(upvotes) 높은 논문 후보 노트가 Obsidian에 생긴다.
- 노트에서 체크한 논문은 다음 동기화 때 리뷰 초안이 된다. 초안에는 논문 그림이 들어간다.
- 수집함(`_drafts/_inbox.md`)에 arXiv 링크를 붙여도 같은 리뷰 초안이 만들어진다(예: 예전 TTT 논문).
- "논문리뷰"가 아티클의 하위 카테고리로 생긴다(BDAI와 같은 방식).

**비목표**
- 완전 자동 게시. 초안은 항상 `published: false`로 만들고, 사용자가 다듬은 뒤 직접 켠다.
- 학회 채택 여부 판별. OpenReview는 봇 challenge(403)로 막히고, Semantic Scholar는 키 없이 429가 나서 쓰지 않는다.
- HF Daily Papers 밖의 소스(arXiv 전체 피드 등)에서 후보를 모으는 것.

**실패 조건**
- 리뷰가 초록을 다시 쓴 수준이라 F3 글보다 얕음.
- 봇이 사용자가 편집 중인 파일을 덮어써서 obsidian-git과 충돌함.
- 그림 경로가 깨지거나, 초안의 front matter 하나 때문에 사이트 빌드 전체가 실패함.

## 지금 구조 (이 위에 얹는다)

- 아티클 초안 흐름: `.github/workflows/article_draft.yaml`이 `_drafts/**` push 때 `scripts/article_draft.py`를 돌린다.
  - `publish_drafts()`는 `_drafts/*.md`(하위 폴더 제외, `_`로 시작하는 파일 제외) 중 `published: true`를 `_posts/<오늘>-<slug>.md`로 옮긴다.
  - `make_drafts()`는 수집함의 새 URL로 아티클 초안을 만든다. 결과는 `_drafts/_status.md`에 쓰고, 수집함은 읽기만 한다.
- Gemini 호출: `scripts/gemini_util.py`의 `make_client()`와 `call_gemini()`. 재시도와 flash 모델 폴백이 들어 있다. 키는 `GEMINI_API_KEY` secret.
- 하위 카테고리: `_data/sections.yml`의 `bdai`(`parent: articles`, `kind: b`).
  - 연결된 곳(`grep -rn bdai`로 찾음): `_includes/post-section.html`, `tag-label.html`, `related-posts.html`, `series.html`, `_layouts/post.html`, `archive.html` 범례, `BDAI.md` 목록 페이지, `_config.yml`의 `system-tags`.
- 수식: `_includes/mathjax.html`이 쓰는 `cdn.mathjax.org`는 2017년에 종료된 주소라, 지금 `mathjax: true`여도 수식이 렌더되지 않는다.
- `docs/`와 `scripts/`는 `_config.yml` exclude에 들어 있다.

## 확인한 데이터 (2026-12-05에 직접 호출)

- `GET https://huggingface.co/api/daily_papers?date=YYYY-MM-DD&limit=100`는 키 없이 JSON을 준다.
  - 항목마다 `paper.id`(arXiv id), `title`, `summary`, `upvotes`, `ai_keywords`, `githubRepo`가 있다.
- 하루 논문 수(11-27 ~ 12-04)는 평일 22~94편이고 주말은 0편이다.
  - upvotes 10 이상은 하루 9~47편이다.
  - 하루 최고 upvotes는 110~230 정도다.
- `https://arxiv.org/html/<id>`(LaTeX에서 변환된 HTML)에는 그림이 상대 경로 png로 들어 있다(예: `2612.04123v1/ape-arch.png`). 캡션은 `<figure>`/`<figcaption>`.

## 고른 방식

| 방식 | 장점 | 단점 |
|---|---|---|
| **A. 별도 스크립트 `scripts/paper_review.py` (선택)** | 논문 전용 일(PDF, 그림, 주기 수집)이 아티클 스크립트와 섞이지 않음. Gemini 유틸과 게시 단계는 재사용 | 파일·워크플로 하나 추가 |
| B. `article_draft.py` 확장 | 파일이 적음 | 350줄 스크립트에 성격 다른 일이 섞임 |

사용자가 A를 골랐다. 후보 소스로는 화제성 위주(HF upvotes)를 골랐다.

## 사용자가 정한 것

- 후보는 자동으로 모으고, 리뷰할 논문은 사용자가 고른다.
- 소스는 HF Daily Papers, 순서는 upvotes 순(화제성 위주).
- 주기는 일주일보다 짧게, 3일 안팎. 한 번에 읽을 후보는 10개 남짓이다.
- 논문 그림은 출처를 달고 복사한다.
- 구현은 A(별도 스크립트).
- 그림을 첨부하고, 글은 전문적으로 쓴다. 짜임은 F3 글을 따른다.

## 설계

### 1. 후보 노트

**언제**
- 새 워크플로 `.github/workflows/paper_candidates.yaml`가 **월·목 아침(KST)** 에 돈다.
- "3일에 한 번"을 요일로 고정한 것이다. HF는 주말에 비어 있어서 월요일 노트는 목·금, 목요일 노트는 월·화·수를 담는다. `*/3`(일자 기준)은 월말에 간격이 1일로 줄어서 쓰지 않는다.
- 뉴스레터에서 겪은 cron 지연과 누락에 대비해, 시간을 어긋나게 cron을 2~3개 건다.
- 이번 회차 노트가 이미 있으면 바로 끝낸다(idempotent).

**무엇을 담나**
- 지난 노트가 덮은 마지막 날짜 다음 날부터 **실행일 이틀 전(KST)** 까지의 HF 논문을 모은다.
  - (내 결정) 어제 날짜까지 넣으면 그날 논문은 몇 시간밖에 추천을 못 받았는데, 다음 노트는 다시 보지 않는다. 그래서 하루 늦춰 모든 날이 1.5일 이상 추천을 모은 뒤에 들어가게 한다.
  - 그 결과 월요일 노트는 수~토(평일 수·목·금), 목요일 노트는 일~화(평일 월·화)를 담는다.
- 마지막 날짜는 직전 노트의 front matter `covers: [시작, 끝]`에서 읽는다. 노트가 없으면 최근 3일.
- **upvotes 상위 12편**을 담는다. 사용자가 3일에 훑어볼 양을 "10개 남짓"으로 정했다.
  - 숫자는 스크립트 상단 상수 `CANDIDATES_PER_NOTE = 12`로 둬서 쉽게 바꾸게 한다.
  - 기간 안의 논문은 평소 100~250편이라 12편은 항상 채워진다. 모자라면 있는 만큼만 담는다.

**어디에**
- `_drafts/papers/YYYY-MM-DD.md`(만든 날짜).
- `_drafts` 하위 폴더라 사이트 빌드와 `publish_drafts()`의 대상이 아니다.

**모양**
- 편수가 적어서 주제 그룹으로 묶지 않고 upvotes 순으로 나열한다.
- Gemini가 초록을 보고 논문마다 한국어 두 줄을 붙인다. 한 번에 JSON으로 받는다.
  - 첫 줄: 무엇을 했는지.
  - 둘째 줄: 왜 눈여겨볼 만한지.
- 분야 태그 1개(LLM, 에이전트, 비전, 생성 모델, 로보틱스, 시스템 등)를 함께 붙인다.

```
---
covers: [2026-12-03, 2026-12-05]
---
# 논문 후보 2026-12-03 ~ 12-05
체크하면 다음 동기화 때 리뷰 초안이 _drafts/에 생겨요. 이 노트는 봇이 다시 건드리지 않아요.

- [ ] ▲231 `LLM` [Title in English](https://arxiv.org/abs/2612.xxxxx) · [code](https://github.com/...)
  무엇을 했는지 한 줄
  왜 볼 만한지 한 줄
- [ ] ▲192 ...
```

**충돌 방지:** 봇은 노트를 만들 때만 쓰고, 그 뒤로는 읽기만 한다. 체크 상태는 사용자 소유다.

### 2. 리뷰 초안 만들기

**언제**
- `article_draft.yaml`(push to `_drafts/**`)에 두 번째 step으로 `python scripts/paper_review.py`를 추가한다.
- 한 job 안에서 순서대로 돌기 때문에 두 워크플로가 같은 파일을 두고 경쟁하지 않는다.
- 커밋 단계의 `git add`에 `assets/img/papers/`를 추가한다.

**대상**
- (a) `_drafts/papers/*.md`에서 `- [x]`로 체크된 줄의 arXiv id.
- (b) `_drafts/_inbox.md`의 `arxiv.org/abs|pdf|html/<id>` 링크와 `huggingface.co/papers/<id>` 링크.
  - `article_draft.py`는 이 링크들을 건너뛰도록 한 줄 고친다. 같은 링크가 아티클과 논문 둘 다로 처리되면 안 되기 때문이다.
- 이미 처리한 id는 **논문리뷰 글과 초안(tags에 `paper-review`)의 첫 줄 `논문 :` 링크**와 `_drafts/_status.md`의 논문 기록으로만 판단한다.
  - (내 결정) 뉴스레터나 다른 글의 참고 링크에 같은 arXiv id가 있어도 건너뛰지 않는다.
- 실패하면 `MAX_FAILURES`번까지 재시도한다.
- 한 번 실행에 최대 3편. 나머지는 다음 실행에서 처리한다.

**재료**
- arXiv PDF(`https://arxiv.org/pdf/<id>`)를 Gemini에 파일 파트로 넣는다. 그래야 표, 수식, 그림까지 읽는다.
- arXiv HTML에서 그림 목록(번호, 이미지 URL, 캡션)을 뽑아 프롬프트에 같이 준다.
- 메타데이터(제목, 저자, 날짜, comment의 학회 표기)는 arXiv API에서 가져온다.

**출력:** JSON으로 받는다(title, description, tags, body, figures).
- **title:** 원제를 영어 그대로.
- **description:** 목록용 한국어 한 줄(40~60자).
- **tags:** 기존 아티클 태그 중 맞는 것 1~3개.
- **body:** 아래 짜임의 마크다운. 그림이 들어갈 자리에 `{{FIG:n}}` 자리표시를 둔다.
- **figures:** 고른 그림 번호 2~4개. 구조도와 핵심 결과 위주로 고른다.

**본문 짜임:** F3 글을 기반으로 전문성을 높인다.
- `### 배경`
- `### 문제 정의`: 기존 방법의 한계를 구체적으로.
- `### 핵심 아이디어`: 한 문단 직관 설명. F3 글의 도서관 비유처럼 쉬운 비유 하나를 허용한다.
- `### 방법`: 핵심 수식을 LaTeX(`$...$`, `$$...$$`)로 쓰고, 기호마다 뜻을 붙인다.
- `### 실험 결과`: 데이터셋, 비교 대상, 수치(표나 리스트). 논문에 있는 숫자만 쓴다.
- `### 한계와 열린 질문`: 논문이 밝힌 한계와 리뷰어 관점의 의문.
- `### 마치면서`: 사용자가 쓸 자리. `<!-- ✏️ 내 생각 -->` 주석만 둔다.

**문체:** 기존 아티클처럼 간결한 한국어(~함/~이다). 기술 용어는 영어 그대로. 굵게, 이모지, 인사말은 쓰지 않는다. 논문에 없는 내용은 지어내지 않는다.

**그림 처리**
- 라이선스와 관계없이 복사하고 출처를 단다(사용자 결정). F3 글과 같은 방식이다. 리뷰당 최대 4장.
- 고른 그림을 `assets/img/papers/<arxiv-id>/fig<n>.<ext>`로 내려받는다.
- 가로 1600px를 넘으면 Pillow로 줄인다.
- `{{FIG:n}}`을 다음으로 바꾼다.
  ```
  ![Figure n](/assets/img/papers/<id>/fig<n>.png)
  *Figure n. 캡션 요약 (출처: 논문)*
  ```
- HTML 판이 없거나 그림 받기에 실패하면, 자리표시를 `<!-- 🖼 Figure n: 캡션 — 직접 붙여넣기 -->`로 바꾸고 초안은 그대로 만든다.

**front matter**
```yaml
layout: post
title: "<원제>"
subtitle:
description: "..."
tags: ["paper-review", ...주제 태그]
mathjax: true
author: Geunyeong Cho
published: false
```

**본문 첫 줄**
```
논문 : [arXiv <id>](https://arxiv.org/abs/<id>) · <저자 3명 + et al.> · <학회 표기가 있으면>
```

**파일 이름:** `_drafts/<slug>.md`. 게시는 기존 `publish_drafts()`가 그대로 처리한다.

### 3. 논문리뷰 카테고리

- `_data/sections.yml`에 `paper-review`를 추가한다.
  - `name: 논문리뷰`, `url: /papers/`, `parent: articles`.
  - `kind`는 새 글자 하나. 아카이브 색은 기존 kind 색 체계에 맞춘다.
- 판별 태그도 `paper-review`다.
  - (내 결정) 섹션 키와 태그를 같은 이름으로 둔다. `Tech Articles.md`의 하위 카테고리 pill이 `site.tags[섹션 키]`로 글을 찾기 때문이다. 이름이 다르면 pill이 뜨지 않는다.
  - 사용자에게 보이는 주소는 `/papers/`다. 태그는 system-tags라 태그 페이지에 나오지 않는다.
  - `_includes/post-section.html` 등 bdai를 특별 취급하는 곳 가운데 필요한 곳에 같은 분기를 추가한다.
  - 연재(series)와 이전·다음 글 묶음은 BDAI 전용이므로 논문리뷰에는 붙이지 않는다.
  - `_config.yml`의 `system-tags`에 `paper-review`를 넣는다.
- 목록 페이지는 루트에 `Paper Reviews.md`(permalink `/papers/`)로 만든다. 최신 글이 위로 오고, `Tech Articles.md`처럼 첫 글은 카드, 나머지는 행으로 보여 준다.

### 4. 수식 렌더링 고치기

- `_includes/mathjax.html`을 MathJax 3(jsDelivr `mathjax@3/es5/tex-mml-chtml.js`)로 바꾼다.
- 인라인 `$...$`를 켠다.
- kramdown이 `$$`를 처리하는 방식과 `hard_wrap: true`에서 수식이 깨지지 않는지 로컬 Docker 빌드로 확인한다.

### 5. 품질 확인 (워크플로를 켜기 전에)

- (내 결정) 워크플로를 main에 올리기 전에, TTT 논문(arXiv 2407.04620, "Learning to (Learn at Test Time): RNNs with Expressive Hidden States")으로 `DRY_RUN` 리뷰 초안을 만든다.
- 그림을 넣고 로컬 빌드한 화면을 사용자에게 보여 준다.
- F3 글보다 얕다는 판단이 나오면 프롬프트를 고쳐 다시 만든다. 사용자가 괜찮다고 하면 켠다.
- 후보 노트도 실제 데이터로 한 회차를 만들어 보여 준다.

## 제약

- GitHub Pages 레거시 빌드다. 초안 front matter의 YAML이 잘못되면 사이트 전체가 실패한다. 문자열은 `json.dumps`로 인용한다(`render_draft()` 방식).
- obsidian-git이 열려 있으면 작업 트리 변경을 자동으로 push한다. 봇은 사용자 파일(수집함, 후보 노트의 체크)을 쓰지 않는다.
- Actions job은 30분 제한이다. 논문 한 편에 Gemini 호출 1~2번, PDF는 보통 수 MB다.
- Gemini 모델은 `gemini_util.PRIMARY_MODEL`과 그 폴백. PDF 입력을 지원하는 flash 모델이어야 한다.
- arXiv API는 요청 사이 3초 간격 권장. HF API는 키가 없다.

## 빌더에게 맡기는 것

- 스크립트를 두 서브커맨드(`candidates`, `drafts`)로 나눌지, 파일을 둘로 나눌지.
- 분야 태그 목록의 최종안.
- cron 정확한 시각.
- PDF를 inline bytes로 넣을지 Files API로 넣을지.
- 테스트 방식. `DRY_RUN`과 `ARTICLE_ROOT`(임시 폴더)로 기존 스크립트처럼 검증한다.

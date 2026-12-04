# 논문리뷰 자동화 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 월·목마다 HF Daily Papers 상위 12편 후보 노트를 만들고, 체크(또는 수집함 arXiv 링크)된 논문을 그림이 들어간 전문적인 리뷰 초안으로 만들며, 사이트에 "논문리뷰" 하위 카테고리와 동작하는 수식 렌더링을 추가한다.

**Architecture:** 기존 아티클 초안 흐름(`scripts/article_draft.py` + `article_draft.yaml`) 옆에 논문 전용 모듈 4개를 둔다. 게시(`publish_drafts`), Gemini 호출(`gemini_util`), 상태 기록(`_drafts/_status.md`)은 재사용한다. 후보 수집은 새 cron 워크플로, 초안 작성은 기존 `_drafts/**` push 워크플로의 두 번째 step이다.

**Tech Stack:** Python 3.11, google-genai, requests, lxml, Pillow, PyYAML, pytest; GitHub Actions; Jekyll 3.10(GitHub Pages legacy), MathJax 3.

**Spec:** `docs/superpowers/specs/2026-12-05-paper-review-design.md`

## Global Constraints

- 작업은 worktree(`EnterWorktree`, `.claude/worktrees/` 아래)에서 한다. main 작업 트리는 obsidian-git이 자동 push한다.
- main에 push하는 것은 Task 6에서 사용자가 승인한 뒤에만 한다(push = 즉시 배포).
- 봇은 `_drafts/_inbox.md`와 이미 존재하는 `_drafts/papers/*.md`를 절대 쓰지 않는다.
- 초안 front matter 문자열은 `json.dumps(s, ensure_ascii=False)`로 인용한다(`article_draft.render_draft` 방식). 사이트 빌드가 YAML 하나로 전체 실패하기 때문이다.
- 시간은 KST(`article_draft.KST`, `now_kst`) 기준이다.
- `DRY_RUN=true`이면 파일을 쓰지 않고 출력만 한다. `ARTICLE_ROOT`로 루트를 바꿀 수 있다. 두 env 모두 기존 스크립트와 같다.
- 후보 수: `CANDIDATES_PER_NOTE = 12`. 리뷰 한 번 실행당 최대 `MAX_REVIEWS_PER_RUN = 3`편. 실패는 `MAX_FAILURES = 3`(article_draft 값 재사용)까지 재시도한다.
- 그림: 리뷰당 최대 4장, `assets/img/papers/<id>/fig<n>.<ext>`, 가로 1600px 초과 시 축소, 캡션 끝에 `(출처: 논문)`.
- 섹션 키 = 태그 = `paper-review`. 이름 `논문리뷰`, URL `/papers/`, `parent: articles`.
- Liquid에서 하이픈 태그는 `site.tags["paper-review"]`처럼 대괄호로 읽는다.

## Review Focus

1. Gemini 본문의 LaTeX에 `{{`나 `{%`가 들어가면 Liquid가 사이트 빌드를 깨뜨린다. 저장 전에 `{ {`/`{ %`로 바꿔야 한다. → Task 4 `test_sanitize_liquid`
2. Gemini가 고르지 않은 번호나 없는 번호의 `{{FIG:n}}`을 본문에 남긴다. 그 자리표시는 흔적 없이 빠져야 한다. → Task 4 `test_place_figures_drops_unknown`
3. arXiv HTML 판이 없는 논문(404)도 초안은 만들어져야 한다. 그림 자리에는 "직접 붙여넣기" 주석만 남는다. → Task 4 `test_place_figures_missing_image_leaves_comment`
4. 후보 요약 Gemini 호출이 실패해도 후보 노트는 써져야 한다. 요약 줄만 빠진다. → Task 3 `test_render_note_without_blurbs`
5. 같은 논문이 버전만 다르게(`2407.04620v2`) 오거나, 여러 날 HF에 오거나, 노트와 수집함에 동시에 있어도 한 번만 처리된다. → Task 1 `test_arxiv_id_strips_version`, Task 3 `test_pick_top_dedupes`, Task 4 `test_pending_ids_dedupes`

---

### Task 1: 테스트 기반 + arXiv id 유틸 + 아티클 쪽 건너뛰기

**Files:**
- Create: `scripts/paper_ids.py`, `scripts/tests/conftest.py`, `scripts/tests/test_paper_ids.py`
- Modify: `scripts/article_draft.py` (`make_drafts`의 새 URL 수집 루프), `.github/workflows/ci.yml` (python 테스트 job 추가)

**Interfaces:**
- Produces:
  - `paper_ids.arxiv_id(url: str) -> str | None`
    - `arxiv.org/abs|pdf|html/<id>[vN][.pdf]`와 `huggingface.co/papers/<id>`에서 신식 id(`\d{4}\.\d{4,5}`)를 버전 없이 반환한다.
    - 구식 id(`cs/0701001`)는 None.
  - `paper_ids.is_paper_url(url: str) -> bool` (= `arxiv_id(url) is not None`)
  - `paper_ids.abs_url(id: str) -> str` → `https://arxiv.org/abs/<id>`

- [ ] **Step 1: conftest와 실패하는 테스트 작성**
  - `conftest.py`는 `scripts/`를 `sys.path`에 넣는다.
  ```python
  def test_arxiv_id_variants():
      assert arxiv_id("https://arxiv.org/abs/2407.04620") == "2407.04620"
      assert arxiv_id("https://arxiv.org/pdf/2407.04620v2.pdf") == "2407.04620"
      assert arxiv_id("http://www.arxiv.org/html/2612.04123v1") == "2612.04123"
      assert arxiv_id("https://huggingface.co/papers/2612.04123") == "2612.04123"
  def test_arxiv_id_strips_version():
      assert arxiv_id("https://arxiv.org/abs/2407.04620v3") == arxiv_id("https://arxiv.org/abs/2407.04620")
  def test_non_paper_urls():
      assert arxiv_id("https://simonwillison.net/2024/Dec/31/llms-in-2024/") is None
      assert arxiv_id("https://arxiv.org/abs/cs/0701001") is None
      assert arxiv_id("https://arxiv.org/list/cs.LG/recent") is None
  ```
- [ ] **Step 2: 실패 확인.** Run: `python -m pytest scripts/tests -q`. Expected: ImportError로 FAIL.
- [ ] **Step 3: `scripts/paper_ids.py` 구현.** 정규식 하나로 처리한다.
- [ ] **Step 4: 통과 확인.** Run: `python -m pytest scripts/tests -q`. Expected: 3 passed.
- [ ] **Step 5: `article_draft.make_drafts`가 논문 링크를 건너뛰게 수정.**
  - 새 URL을 모으는 루프에서 `is_paper_url(u)`이면 제외한다.
  - 테스트 `test_article_inbox_skips_papers`를 추가한다. `ARTICLE_ROOT`를 tmp로 두고, 수집함에 arXiv 링크 1개만 있을 때 `make_drafts()`가 `[]`를 반환하고 Gemini 클라이언트를 만들지 않는지 본다(`gemini_util.make_client`를 monkeypatch해서 호출되면 실패).
  - 모듈 전역 `ROOT`가 import 시점에 정해지므로 테스트에서는 env를 설정한 뒤 `importlib.reload(article_draft)`를 한다.
- [ ] **Step 6: CI에 테스트 job 추가.** `ci.yml`에 `test` job을 둔다: `actions/setup-python@v5`(3.11) → `pip install pytest pyyaml requests lxml pillow` → `python -m pytest scripts/tests -q`.
- [ ] **Step 7: 커밋.** `git commit -m "feat: arXiv id helpers; article drafts skip paper links"`

### Task 2: 외부 소스 파서 (HF, arXiv API, arXiv HTML 그림)

**Files:**
- Create: `scripts/paper_sources.py`, `scripts/tests/test_paper_sources.py`, `scripts/tests/fixtures/hf_day.json`, `scripts/tests/fixtures/arxiv_meta.xml`, `scripts/tests/fixtures/arxiv_html.html`

**Interfaces:**
- Produces (파서는 순수 함수, `fetch_*`는 얇은 네트워크 래퍼):
  - `parse_hf_day(data: list) -> list[dict]`
    - 각 dict: `{"id": str, "title": str, "summary": str, "upvotes": int, "github": str | None, "day": "YYYY-MM-DD"}`.
    - `day`는 `submittedOnDailyAt`의 날짜. id는 버전 없음.
  - `fetch_hf_day(day: date) -> list[dict]`
    - `GET https://huggingface.co/api/daily_papers?date=YYYY-MM-DD&limit=100`, timeout 30초.
    - 빈 배열(주말)이면 `[]`.
  - `parse_arxiv_meta(xml: str) -> dict`
    - `{"id", "title", "authors": list[str], "published": "YYYY-MM-DD", "comment": str | None}`.
    - title의 줄바꿈과 연속 공백은 한 칸으로 줄인다.
  - `fetch_arxiv_meta(id: str) -> dict`
    - `https://export.arxiv.org/api/query?id_list=<id>`. 호출 전에 3초 쉰다.
  - `venue_from_comment(comment: str | None) -> str | None`
    - 학회명 목록(NeurIPS, ICML, ICLR, CVPR, ICCV, ECCV, ACL, EMNLP, NAACL, AAAI, IJCAI, KDD, SIGMOD, VLDB, COLM, CoRL, RSS, ICRA)과 뒤따르는 4자리 연도를 찾아 `"NeurIPS 2025"` 형태로 반환한다. 연도가 없으면 학회명만.
  - `parse_figures(html: str, page_url: str) -> list[dict]`
    - 각 dict: `{"n": int, "src": 절대 URL, "caption": str}`.
    - `figure.ltx_figure` 중 figcaption이 `Figure N`으로 시작하는 것만 다룬다. 표(`ltx_table`)는 제외.
    - 그림 안에 img가 여러 개면 첫 img를 쓴다. src는 `urllib.parse.urljoin(page_url, src)`.
    - 캡션은 "Figure N:" 접두어를 뗀 텍스트.
  - `fetch_figures(id: str) -> list[dict]`
    - `https://arxiv.org/html/<id>`를 받는다. 404나 기타 실패면 `[]`.
  - `download(url: str, max_bytes: int) -> bytes`
    - 크기 초과 시 `ValueError("too large")`.

- [ ] **Step 1: 픽스처 준비.**
  - `hf_day.json`: 2026-12-04 실제 응답에서 2개 항목을 잘라 둔다.
  - `arxiv_meta.xml`: `id_list=2407.04620` 실제 응답.
  - `arxiv_html.html`: `figure.ltx_figure` 2개(하나는 img 2개), `figure.ltx_table` 1개, 캡션 `Figure 1: ...`/`Figure 2: ...`를 담은 최소 HTML. 손으로 써도 된다.
- [ ] **Step 2: 실패하는 테스트 작성.**
  ```python
  def test_parse_hf_day(): items = parse_hf_day(load("hf_day.json")); assert items[0]["id"] == "2612.04123" and isinstance(items[0]["upvotes"], int) and items[0]["day"] == "2026-12-04"
  def test_parse_arxiv_meta(): m = parse_arxiv_meta(load("arxiv_meta.xml")); assert m["id"] == "2407.04620" and m["title"].startswith("Learning to (Learn at Test Time)") and len(m["authors"]) > 3
  def test_venue_from_comment():
      assert venue_from_comment("Accepted at NeurIPS 2025 (spotlight)") == "NeurIPS 2025"
      assert venue_from_comment("23 pages, 9 figures") is None
      assert venue_from_comment(None) is None
  def test_parse_figures():
      figs = parse_figures(load("arxiv_html.html"), "https://arxiv.org/html/2612.04123")
      assert [f["n"] for f in figs] == [1, 2]
      assert figs[0]["src"] == "https://arxiv.org/html/2612.04123v1/ape-arch.png"
      assert not figs[0]["caption"].startswith("Figure")
  ```
- [ ] **Step 3: 실패 확인.** Run: `python -m pytest scripts/tests/test_paper_sources.py -q`. Expected: FAIL.
- [ ] **Step 4: 구현.** 파싱은 `lxml.html`과 `xml.etree.ElementTree`(Atom 네임스페이스)로 한다. HTTP는 `requests`로 하고, User-Agent는 일반 이름(`48harry-blog-bot`)을 쓴다.
- [ ] **Step 5: 통과 확인.** Expected: 4 passed.
- [ ] **Step 6: 실제 네트워크 스모크(수동, 커밋 안 함).**
  - Run: `python -c "import sys; sys.path.insert(0,'scripts'); import paper_sources as s, datetime; print(len(s.fetch_hf_day(datetime.date(2026,12,4))), len(s.fetch_figures('2407.04620')))"`
  - Expected: 66 근처의 수와 0보다 큰 수.
- [ ] **Step 7: 커밋.** `git commit -m "feat: HF daily papers and arXiv parsers"`

### Task 3: 후보 노트 + 주간 워크플로

**Files:**
- Create: `scripts/paper_candidates.py`, `scripts/tests/test_paper_candidates.py`, `.github/workflows/paper_candidates.yaml`

**Interfaces:**
- Consumes: `paper_sources.fetch_hf_day`, `paper_ids.abs_url`, `article_draft.split_front`, `article_draft.now_kst`, `gemini_util.make_client/call_gemini`.
- Produces:
  - `note_window(run_date: date, prev_end: date | None) -> tuple[date, date] | None`
    - end = run_date − 2일. start = prev_end + 1일이고, prev_end가 None이면 end − 2일.
    - start > end면 None.
  - `latest_covers_end(notes_dir: Path) -> date | None`
    - `_drafts/papers/*.md` front matter의 `covers: [start, end]` 중 가장 늦은 end.
  - `pick_top(papers: list[dict], n: int) -> list[dict]`
    - id로 중복을 없앤다(upvotes 큰 쪽을 남김). upvotes 내림차순, 동률은 id 오름차순으로 상위 n개.
  - `summarize(client, papers: list[dict]) -> dict[str, dict]`
    - Gemini JSON 배열 `[{id, field, what, why}]`를 받아 id → `{field, what, why}`로 반환한다.
    - `field`는 LLM, 에이전트, 비전, 멀티모달, 생성 모델, 로보틱스, 시스템, 강화학습, 기타 중 하나.
    - `what`/`why`는 한국어 한 문장씩, 초록에 없는 내용 금지.
  - `render_note(start: date, end: date, papers: list[dict], blurbs: dict) -> str`
  - `main()`
    - 오늘 노트 `_drafts/papers/<run_date>.md`가 있으면 종료한다.
    - 창 계산 → 각 날짜 `fetch_hf_day` → `pick_top(…, CANDIDATES_PER_NOTE)` → `summarize`(실패하면 `{}`) → 쓰기.

- [ ] **Step 1: 실패하는 테스트 작성.**
  ```python
  def test_note_window_monday_after_thursday(): assert note_window(date(2026,12,7), date(2026,12,1)) == (date(2026,12,2), date(2026,12,5))
  def test_note_window_first_run(): assert note_window(date(2026,12,7), None) == (date(2026,12,3), date(2026,12,5))
  def test_note_window_nothing_new(): assert note_window(date(2026,12,7), date(2026,12,5)) is None
  def test_pick_top_dedupes():
      ps = [{"id":"a","upvotes":5},{"id":"b","upvotes":9},{"id":"a","upvotes":7}]
      assert [p["id"] for p in pick_top(ps, 12)] == ["b","a"] and pick_top(ps,12)[1]["upvotes"] == 7
  def test_render_note_format():
      text = render_note(date(2026,12,3), date(2026,12,5), [{"id":"2612.00001","title":"T","upvotes":231,"github":"https://github.com/x/y"}], {"2612.00001":{"field":"LLM","what":"무엇","why":"왜"}})
      assert text.startswith("---\ncovers: [2026-12-03, 2026-12-05]\n---\n# 논문 후보 2026-12-03 ~ 12-05\n")
      assert "- [ ] ▲231 `LLM` [T](https://arxiv.org/abs/2612.00001) · [code](https://github.com/x/y)\n  무엇\n  왜\n" in text
  def test_render_note_without_blurbs():
      text = render_note(date(2026,12,3), date(2026,12,5), [{"id":"2612.00001","title":"T","upvotes":3,"github":None}], {})
      assert "- [ ] ▲3 [T](https://arxiv.org/abs/2612.00001)\n" in text and "code" not in text
  def test_latest_covers_end(tmp_path): ...  # 노트 2개(covers 끝 12-01, 12-05) → date(2026,12,5); 폴더 없으면 None
  ```
- [ ] **Step 2: 실패 확인.** Run: `python -m pytest scripts/tests/test_paper_candidates.py -q`. Expected: FAIL.
- [ ] **Step 3: 구현.** 노트 머리 문구는 스펙의 예시를 그대로 쓴다. 제목 안의 `[`/`]`는 `\[`/`\]`로 이스케이프한다.
- [ ] **Step 4: 통과 확인.** Expected: 6 passed.
- [ ] **Step 5: 워크플로 `paper_candidates.yaml` 작성.**
  - 구조는 `daily_newsletter.yaml`을 따른다(checkout, python 3.11, pip install `requests google-genai pyyaml lxml`, `GEMINI_API_KEY`, `DRY_RUN` 입력, 커밋 단계).
  - cron(UTC): `'17 22 * * 0,3'`, `'47 23 * * 0,3'`, `'17 2 * * 1,4'`. 모두 KST 월·목.
  - `concurrency: paper-candidates`.
  - 커밋 메시지: `🤖 chore: paper candidates`. `git add _drafts/papers/`.
- [ ] **Step 6: 로컬 dry run.**
  - Run: `DRY_RUN=true GEMINI_API_KEY=… python scripts/paper_candidates.py`
  - Expected: 12편 노트가 출력되고 파일은 생기지 않는다. 키가 없으면 `summarize`가 실패하고 요약 없는 노트가 출력돼야 한다. 그것도 통과로 본다.
- [ ] **Step 7: 커밋.** `git commit -m "feat: twice-weekly paper candidate notes"`

### Task 4: 리뷰 초안

**Files:**
- Create: `scripts/paper_review.py`, `scripts/tests/test_paper_review.py`
- Modify: `.github/workflows/article_draft.yaml` (pip에 `lxml pillow` 추가, `python scripts/paper_review.py` step 추가, `git add`에 `assets/img/papers/` 추가)

**Interfaces:**
- Consumes: Task 1~2의 함수 전부, `article_draft.{split_front, read_status, write_status, stamp, slugify, draft_path, article_tags, norm_url, find_urls, MAX_FAILURES, DRAFTS, POSTS, INBOX, ROOT, DRY_RUN}`, `gemini_util`.
- Produces:
  - `checked_ids(note_text: str) -> list[str]`
    - `^\s*- \[[xX]\] ` 줄에 있는 첫 arXiv 링크의 id.
  - `reviewed_ids(review_texts: list[str], status_lines: list[str]) -> set[str]`
    - review_texts 중 front matter tags에 `paper-review`가 있는 글에서만 `논문 :` 줄의 id를 모은다.
    - status에서는 `📄` 줄의 id를 모으고, `❌ 논문` 줄이 `MAX_FAILURES`번 쌓인 id도 넣는다.
  - `pending_ids(note_texts: list[str], inbox_text: str, done: set[str]) -> list[str]`
    - 노트 체크 순서, 그다음 수집함 순서. 중복 제거, done 제외.
  - `sanitize_liquid(text: str) -> str`: `{{`→`{ {`, `{%`→`{ %`, `}}`→`} }`.
  - `place_figures(body: str, figs: dict[int, dict]) -> str`
    - figs: n → `{"caption": 한국어 캡션, "path": "/assets/img/papers/<id>/fig<n>.png" | None}`.
    - path가 있으면 `![Figure n](path)\n*Figure n. caption (출처: 논문)*`.
    - path가 None이면 `<!-- 🖼 Figure n: caption — 직접 붙여넣기 -->`.
    - figs에 없는 `{{FIG:k}}`는 지운다(남는 빈 줄은 하나로).
  - `render_review(meta: dict, draft: dict, body: str) -> str`
  - `write_review(client, pdf: bytes, meta: dict, figures: list[dict], known_tags: list[str]) -> dict`
    - 반환 스키마: `{title, description, tags[], body, figures: [{n, caption}]}`.
  - `save_figure(data: bytes, dest: Path) -> None`: Pillow로 가로 1600 초과 시 비율 유지 축소.
  - `main() -> list[str]`: 상태 줄 반환 후 `write_status`.

- [ ] **Step 1: 실패하는 테스트 작성.**
  ```python
  def test_checked_ids(): assert checked_ids("- [x] ▲9 [A](https://arxiv.org/abs/2612.00001)\n- [ ] ▲8 [B](https://arxiv.org/abs/2612.00002)\n- [X] ▲7 [C](https://arxiv.org/abs/2612.00003v2)") == ["2612.00001","2612.00003"]
  def test_reviewed_ids_only_counts_reviews():
      news = "---\ntags: [Hacker News]\n---\n[x](https://arxiv.org/abs/2611.27425)"
      review = "---\ntags: [\"paper-review\"]\n---\n논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A"
      assert reviewed_ids([news, review], []) == {"2407.04620"}
  def test_reviewed_ids_gives_up_after_failures():
      line = "- 2026-12-05 10:00 ❌ 논문 실패 (1/3): https://arxiv.org/abs/2612.00009 — x"
      assert "2612.00009" not in reviewed_ids([], [line]*2) and "2612.00009" in reviewed_ids([], [line]*3)
  def test_pending_ids_dedupes(): assert pending_ids(["- [x] [A](https://arxiv.org/abs/2612.00001)"], "https://arxiv.org/abs/2612.00001v2\nhttps://arxiv.org/abs/2407.04620", {"2407.04620"}) == ["2612.00001"]
  def test_sanitize_liquid(): assert "{{" not in sanitize_liquid(r"$$\frac{{a}}{b}$$ {%x%}") and "{%" not in sanitize_liquid("{%x%}")
  def test_place_figures():
      out = place_figures("A\n\n{{FIG:1}}\n\nB", {1: {"caption":"구조", "path":"/assets/img/papers/2612.00001/fig1.png"}})
      assert "![Figure 1](/assets/img/papers/2612.00001/fig1.png)\n*Figure 1. 구조 (출처: 논문)*" in out
  def test_place_figures_drops_unknown(): assert "{{FIG" not in place_figures("A\n\n{{FIG:7}}\n\nB", {})
  def test_place_figures_missing_image_leaves_comment(): assert "<!-- 🖼 Figure 2: 결과 — 직접 붙여넣기 -->" in place_figures("{{FIG:2}}", {2: {"caption":"결과","path":None}})
  def test_render_review_front_matter():
      text = render_review({"id":"2407.04620","authors":["A","B","C","D"],"comment":"Accepted at ICML 2025"}, {"title":"T: \"x\"","description":"설명","tags":["LLM","article"]}, "### 배경\n\n본문")
      front = yaml.safe_load(split_front(text)[0])
      assert front["tags"][0] == "paper-review" and "article" not in front["tags"] and front["mathjax"] is True and front["published"] is False
      assert "논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · A, B, C et al. · ICML 2025" in text
  ```
- [ ] **Step 2: 실패 확인.** Run: `python -m pytest scripts/tests/test_paper_review.py -q`. Expected: FAIL.
- [ ] **Step 3: 순수 함수 구현.**
  - `render_review` front matter 순서: layout post, title, subtitle(빈 값), description, tags(`paper-review` + 주제 최대 3, `article`/`paper-review` 중복 제거), mathjax true, author Geunyeong Cho, published false.
  - 본문 끝: `\n<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->\n`.
  - 최종 본문에는 `sanitize_liquid`와 `article_draft.clean_body`를 적용한다.
- [ ] **Step 4: 통과 확인.** Expected: 9 passed.
- [ ] **Step 5: `write_review` 프롬프트와 `main` 구현.**
  - 입력: `contents=[types.Part.from_bytes(data=pdf, mime_type="application/pdf"), prompt]`. `call_gemini`가 그대로 넘긴다. JSON 스키마 응답.
  - PDF가 18MB를 넘으면 `RuntimeError("PDF가 너무 큼")`.
  - 프롬프트가 지켜야 할 것(스펙 §2):
    - 헤딩은 `### 배경`, `### 문제 정의`, `### 핵심 아이디어`, `### 방법`, `### 실험 결과`, `### 한계와 열린 질문`, `### 마치면서` 순서다. 마치면서 아래는 `<!-- ✏️ 내 생각 -->`만 둔다.
    - 수식은 kramdown용 `$$...$$`로 쓴다. 문장 안 인라인도 `$$...$$`다. 기호마다 뜻을 붙인다.
    - 실험 수치는 논문에 있는 값만 쓴다. 표나 리스트로 정리한다.
    - 문체는 ~함/~이다. 기술 용어는 영어 그대로다. 굵게, 이모지, 인사말은 쓰지 않는다.
    - 핵심 아이디어에 쉬운 비유 하나를 허용한다.
    - 그림 목록(번호와 캡션)을 주고, 2~4개를 골라 들어갈 자리에 `{{FIG:n}}`을 두게 한다. 각 그림에는 한국어 캡션 한 줄을 받는다.
    - tags는 기존 아티클 태그(`article_tags()`)에서 1~3개 고른다.
  - `main`의 순서:
    1. `pending_ids[:3]`의 각 id마다 메타 → 그림 목록 → PDF → `write_review` → 고른 그림 다운로드(실패하면 path None) → `place_figures` → `draft_path(title)`에 쓴다.
    2. 성공하면 상태 줄 `- {stamp} 📄 논문 초안: [[slug]] ← https://arxiv.org/abs/<id>`.
    3. 실패하면 `- {stamp} ❌ 논문 실패 (n/3): https://arxiv.org/abs/<id> — reason`.
  - 리뷰 텍스트 대상은 `_posts/*.md` + `_drafts/*.md`(`_`로 시작하는 파일 제외)다.
- [ ] **Step 6: `article_draft.yaml` 수정.**
  - 기존 step 뒤에 `- name: Paper review drafts` / `run: python scripts/paper_review.py`를 추가한다. env는 같다.
  - `git add _drafts/ _posts/ assets/img/papers/`.
  - 커밋 메시지는 그대로 둔다.
- [ ] **Step 7: 전체 테스트.** Run: `python -m pytest scripts/tests -q`. Expected: all passed.
- [ ] **Step 8: 커밋.** `git commit -m "feat: paper review drafts with figures"`

### Task 5: 논문리뷰 카테고리 + MathJax 3

**Files:**
- Modify:
  - `_data/sections.yml`
  - `_includes/post-section.html:10` (bdai 분기 옆)
  - `_includes/tag-label.html:7`
  - `_layouts/post.html:109-119` (nav_posts case)
  - `archive.html:29-33` (범례)
  - `assets/css/custom.css` (`--kind-p` light/dark, `.cell.kind-p`, `.kind-dot.kind-p`, `.archive-kind.kind-p`; `kind-b`가 있는 모든 줄을 따라 한다)
  - `_config.yml` `system-tags`
  - `_includes/mathjax.html`
- Create: `Paper Reviews.md`

**Interfaces:**
- Produces: 섹션 키 `paper-review`. `kind: p`, 아이콘 `file-lines`(스프라이트에 있음).

- [ ] **Step 1: 섹션과 분류.**
  - `sections.yml` bdai 아래에 다음을 추가한다:
    ```yaml
    paper-review:
      name: 논문리뷰
      url: /papers/
      icon: file-lines
      kind: p
      parent: articles
    ```
  - `post-section.html`에 `{%- elsif _sp.tags contains "paper-review" -%}{%- assign section_key = "paper-review" -%}`를 추가한다.
  - `tag-label.html`에 `when "paper-review"`를 추가한다.
  - `post.html` case에 `{%- when "paper-review" -%}{%- assign nav_posts = site.tags["paper-review"] | sort: "date" -%}`를 추가한다.
  - `system-tags`에 `paper-review`를 넣는다.
  - series와 related-posts는 바꾸지 않는다.
- [ ] **Step 2: 색.** `--kind-p`는 light `#8250DF`, dark `#A371F7`로 한다(내 결정, 기존 초록·주황·파랑과 구분). archive 범례에 `kind-p` 항목을 추가한다.
- [ ] **Step 3: 목록 페이지 `Paper Reviews.md`.**
  - `layout: page`, `title: 논문리뷰`, `subtitle: 아티클 › 새 AI 논문 리뷰`, `permalink: /papers/`.
  - 본문: `site.tags["paper-review"]`를 날짜 내림차순으로 둔다. `Tech Articles.md`처럼 첫 글은 `post-card.html featured=true`, 나머지는 `post-row.html`이다.
  - 글이 0편이면 아무것도 안 그린다.
- [ ] **Step 4: MathJax 3.**
  - `mathjax.html`을 다음으로 바꾼다. `page.mathjax`일 때만 넣는 조건은 유지한다.
    - `MathJax = {tex: {inlineMath: [['\\(','\\)']], displayMath: [['\\[','\\]']]}, options: {skipHtmlTags: ['script','noscript','style','textarea','pre','code']}}`
    - `<script defer src="https://cdn.jsdelivr.net/npm/mathjax@3/es5/tex-chtml.js"></script>`
  - kramdown은 `$$...$$`를 `\(...\)`/`\[...\]`로 바꿔 준다.
- [ ] **Step 5: 로컬 Docker 빌드로 확인.**
  - 메모리의 Docker 절차를 따른다(`ruby:3.3-slim`, `--baseurl ""`).
  - `/work/_posts`에 테스트 글 하나를 넣는다. 조건: `tags: ["paper-review", "LLM"]`, `mathjax: true`, 인라인 `$$W_t = W_{t-1} - \eta \nabla \ell$$`, 블록 수식 한 단락, `{ {` 들어간 수식, 그림 한 장.
  - Expected:
    - 빌드 성공.
    - `_site/papers/index.html`에 글이 보인다.
    - `_site/articles/index.html`에 "논문리뷰 1" pill이 있고 본 목록에는 그 글이 없다.
    - 글 HTML에 `\(` `\[`가 있다.
    - Playwright(`channel: 'chromium'`) 스크린샷에서 `mjx-container`가 렌더된다.
    - `_site/archive/index.html`의 그 글 kind가 `p`다.
- [ ] **Step 6: 커밋.** `git commit -m "feat: 논문리뷰 sub-category and MathJax 3"`

### Task 6: 품질 확인 (사용자 게이트) → 배포

**Files:** 없음(검증). 결과물은 worktree 안에서만 만든다.

- [ ] **Step 1: TTT 리뷰 초안 생성.**
  - `GEMINI_API_KEY`가 로컬 env에 없으면 사용자에게 터미널에서 직접 설정해 달라고 한다. 채팅으로 받지 않는다.
  - Run: worktree 루트에서 `_drafts/_inbox.md`(worktree 사본)에 `https://arxiv.org/abs/2407.04620`만 두고 `python scripts/paper_review.py`.
  - Expected: `_drafts/learning-to-learn-at-test-time-…md`와 `assets/img/papers/2407.04620/fig*.png` 2~4장.
- [ ] **Step 2: 후보 노트 생성.** Run: `python scripts/paper_candidates.py`. Expected: `_drafts/papers/<오늘>.md`에 12편과 요약.
- [ ] **Step 3: 화면 확인.**
  - 초안을 `published: true`, `date`를 붙여 `_posts`로 옮긴 테스트 사본으로 Docker 빌드한다.
  - `/papers/`와 글 페이지를 light/dark로 스크린샷한다.
- [ ] **Step 4: 사용자 검토.**
  - 초안 원문, 스크린샷, 후보 노트를 보여 준다.
  - "F3 글보다 얕다"는 피드백이 오면 프롬프트를 고치고 Step 1로 돌아간다.
- [ ] **Step 5: 사용자 승인 후 배포.**
  - 테스트 산출물(초안, 그림, 후보 노트, 수집함 변경)을 되돌린다. TTT 초안을 실제로 남길지는 사용자에게 묻는다.
  - `git push origin HEAD:main`.
  - `gh api repos/48harry/48harry.github.io/pages/builds/latest`로 빌드 성공을 확인한다(memory: 레포 이름이 든 명령은 scratchpad 스크립트로 실행).
- [ ] **Step 6: 첫 실행 확인.**
  - `gh workflow run paper_candidates.yaml -f dry_run=true`로 Actions에서 성공하는지 본다.
  - 실제 실행은 다음 월·목 cron에 맡긴다.

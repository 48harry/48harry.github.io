# Generic Space

[![CI](https://github.com/48harry/48harry.github.io/actions/workflows/ci.yml/badge.svg)](https://github.com/48harry/48harry.github.io/actions/workflows/ci.yml)

**https://48harry.github.io** 의 소스입니다. 기술 아티클, 매일 나오는 Hacker News 뉴스레터, AI 논문 리뷰를 올리는 Jekyll 블로그이고, 뉴스레터는 GitHub Actions 와 Gemini, 아티클 초안·논문 후보 요약·논문 리뷰 초안은 Claude Duet 으로 자동화했습니다.

## 메뉴

| 메뉴 | 내용 |
|---|---|
| 아티클 | 읽은 글을 정리하고 생각을 덧붙인 글 (`BDAI` 시리즈 포함) |
| 뉴스 | 매일 Hacker News 상위 기사 3개를 요약한 뉴스레터 |
| 논문리뷰 | 화제의 AI 논문을 골라 읽고 정리한 리뷰 |

## 자동화

글 쓰는 공간은 Obsidian 볼트(이 저장소)이고, `obsidian-git` 으로 저장소와 동기화합니다. 봇은 초안까지만 만들고, 게시 여부는 사람이 정합니다.

| 워크플로 | 하는 일 | 실행 |
|---|---|---|
| `daily_newsletter.yaml` | HN 상위 기사 → Gemini 요약 → 기술 키워드 추출 → `_posts/` 에 게시 | 매일 (KST 09시 전후, 실패 대비 여러 번) |
| `article_draft.yaml` | `published: true` 인 초안을 `_posts/` 로 게시, 빈 `새 글.md` 준비 (LLM 없음) | `_drafts/` 푸시 때 |
| `paper_candidates.yaml` | (Gemini 판, 예약 꺼짐) 후보 노트를 수동으로 만들 때만 | 수동 |
| `ci.yml` | 스크립트 테스트(커버리지 100%) + Jekyll 빌드 확인 | 푸시·PR |
| (Duet 예약 실행) | `_drafts/_inbox.md` 의 새 링크로 아티클 초안 작성, Hugging Face Daily Papers 화제 논문으로 후보 노트(`_drafts/papers/`) 작성. 논문 리뷰 초안은 요청 때만. `scripts/duet.py prepare` → Claude 가 작업 폴더마다 작성 → `finalize`. 절차는 [docs/duet-runs.md](docs/duet-runs.md) | 실행 일정대로 (후보 월·목) |

사용 흐름:

1. 읽을 글 링크를 `_drafts/_inbox.md` 에 붙여넣는다 → 다음 실행에서 `_drafts/<slug>.md` 초안이 생긴다.
2. 논문은 후보 노트에서 `- [ ]` 를 `- [x]` 로 체크하거나 arXiv 링크를 수집함에 넣고 Duet 에 리뷰를 부탁한다 → 그림이 들어간 리뷰 초안이 생긴다.
3. 초안을 다듬고 front matter 의 `published` 를 `true` 로 바꾼다 → 다음 실행에서 오늘 날짜로 게시된다.
4. 처리 결과와 실패한 링크는 `_drafts/_status.md` 에 남는다. 실패는 3번까지 자동으로 다시 시도한다.

수동 실행(`workflow_dispatch`)에서는 `dry_run` 으로 파일을 바꾸지 않고 결과만 로그로 볼 수 있습니다.

## 폴더 구성

| 경로 | 내용 |
|---|---|
| `_posts/` | 게시된 글 |
| `_drafts/` | 초안, 수집함(`_inbox.md`), 처리 기록(`_status.md`), 논문 후보 노트(`papers/`) |
| `scripts/` | 자동화 스크립트 (Python 3.11) |
| `scripts/tests/` | pytest 테스트. 네트워크와 Gemini 는 가짜로 바꿔 실제 호출 없음 |
| `_layouts/`, `_includes/`, `assets/` | 테마 (beautiful-jekyll 기반으로 수정) |
| `_templates/` | Obsidian 글 템플릿 |

## 로컬에서

```bash
# 스크립트 테스트 (커버리지 100% 미만이면 실패)
pip install pytest pytest-cov pyyaml requests lxml pillow google-genai pypdf trafilatura
python -m pytest scripts/tests --cov

# Web Clipper 로 저장한 원문(_drafts/_clips/, git 제외)으로 초안 만들기 (Claude Code 가 사이에서 result.json 작성)
python scripts/article_draft.py --clips prepare
python scripts/article_draft.py --clips finalize

# 사이트 미리보기
bundle install && bundle exec jekyll serve
```

Actions 는 저장소 시크릿 `GEMINI_API_KEY` 를 씁니다. 키는 코드나 파일에 넣지 않습니다.

## 라이선스

테마는 [beautiful-jekyll](https://github.com/daattali/beautiful-jekyll) (MIT, `LICENSE`) 를 바탕으로 했습니다. 글의 저작권은 글쓴이에게 있습니다.

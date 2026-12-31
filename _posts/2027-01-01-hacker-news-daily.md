---
layout: post
title: "2.66조 파라미터 오픈 모델 River-1-Base, Claude Desktop 추적 의혹, AI 논문 감사의 딜레마"
date: 2027-01-01 08:22:00 +0900
categories: [Tech, News]
tags: [Hacker News, Tech Trend]
keywords: ["River-1-Base", "MoE", "Sift Science", "Claude Desktop"]
---

2027년 첫 Hacker News는 거대한 오픈 웨이트 모델 공개, Claude Desktop의 사기 탐지 추적을 둘러싼 의혹, 그리고 AI로 과학 논문을 감사하는 일의 명암으로 문을 연다. 새해 첫날에도 질문은 같다. 무엇을 열고, 무엇을 지키고, 누구를 믿을 것인가.

### River-1-Base: 2.66T-parameter open-weight model
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://river.ai/river-1-base)
- **핵심 요약:**
  * River AI가 12월 31일 공개한 오픈 웨이트 기반 모델로, 전체 2.66조 파라미터 중 토큰당 52.8B가 활성화되는 MoE 구조다. 62개 층마다 routed expert 1,536개(토큰당 16개 사용)와 shared expert 2개를 두고, 기본 1M 토큰 컨텍스트를 지원한다. 회사는 미국의 네 명짜리 팀이 약 60일 만에 만들었다고 소개한다.
  * 15.42조 토큰으로 학습했고, NVIDIA GB300 GPU 2,304개로 약 138만 GPU-시간을 썼다고 밝힌다. 회사가 공개한 벤치마크로는 SWE-bench Verified Func 59.91%, MATH 4-shot 82.18%로 DeepSeek-V4-Pro-Base(각각 44.40%, 71.24%)보다 높다. 다만 SimpleQA·TriviaQA 같은 사실 회상에서는 DeepSeek-V4-Pro-Base에 뒤진다고 스스로 적었다.
  * River Open Model License는 상업적 사용, 파인튜닝, 증류, 재배포를 허용하되 배포하는 파생 모델 이름에 "River"를 넣도록 한다. 가중치는 Hugging Face에 올라 있고, 후학습은 회사 API로 제공한다. 실행·서빙에 필요한 하드웨어는 페이지에 없다.
- **💡 데이터/AI 엔지니어의 시선:** 체크포인트만 4.96 TiB에 이르는 모델이 "오픈"이라는 것은 누구나 받을 수는 있어도 누구나 돌릴 수는 없다는 뜻이다. 대부분의 팀에게 현실적인 활용은 이 모델을 직접 서빙하기보다 증류나 후학습 API로 작은 모델을 만드는 쪽일 것이다. 라이선스가 파생 모델 이름에 "River"를 요구하므로, 사내 모델 이름 규칙과 배포 정책도 미리 확인해 둘 필요가 있다.

### Claude Sift Beacon Evidence
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://github.com/DavidBellamy/claude-sift-beacon-evidence)
- **핵심 요약:**
  * 저장소 작성자는 macOS용 Claude Desktop의 캐시 파일 두 개를 증거로 공개했다. 작성자에 따르면 Anthropic이 공개 하위 처리자 목록에 "사기·악용 탐지" 용도로 올린 외부 서비스 Sift Science의 스크립트가 `s-cdn.anthropic.com` 주소를 통해 실렸고, 그 추적 요청에 채팅 제목, 채팅 URL, 계정·세션 ID, 기기 지문 값이 함께 담겼다고 주장한다.
  * 작성자는 이 주소가 Sift 쪽 CDN으로 연결되는 방식이 자기 도메인 이름으로 외부 추적기를 감추는 "CNAME 클로킹"이라고 본다. 메시지 본문은 확인한 요청에 없었다는 점도 함께 밝힌다.
  * 저장소에 인용된 Anthropic 측 자료는 하위 처리자 목록 한 줄뿐이고, 다른 공식 입장은 실려 있지 않다. 파일 내용과 해석은 모두 작성자의 주장이며 독립적으로 검증된 것은 아니다. 작성자는 독자에게 자기 캐시를 직접 확인해 보라고 권한다.
- **💡 데이터/AI 엔지니어의 시선:** 사실관계와 별개로, 이 사례는 "무엇을 보내는지"뿐 아니라 "외부 스크립트가 무엇을 볼 수 있는지"가 개인정보 문제라는 점을 보여 준다. 웹·데스크톱 앱에 분석이나 사기 탐지 SDK를 붙일 때는 그 스크립트가 페이지 제목과 URL 같은 기본 정보만 모아도 사용자 콘텐츠가 섞여 나갈 수 있다는 점을 점검 항목에 넣어야 한다. 채팅 제목처럼 사용자가 만든 텍스트가 URL이나 문서 제목에 들어가지 않게 설계하는 것이 가장 확실한 방어다.

### Honest errors or fraud? AI audits of scientific papers raise host of questions
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://www.science.org/content/article/honest-errors-or-fraud-ai-audits-scientific-papers-raise-host-questions)
- **핵심 요약:**
  * 원문은 Science 기사인데, 이번에는 원문을 읽지 못했다. 아래 내용은 제목만 보고 쓴 것이라 실제 기사와 다를 수 있다.
  * 제목으로 보면 AI로 과학 논문의 오류를 찾아내는 감사가 늘면서, 찾아낸 문제가 단순 실수인지 조작인지를 어떻게 가를지에 대한 질문이 커지고 있다는 내용이다. 구체적인 사례와 수치, 각 쪽의 입장은 원문에서 확인해야 한다.
  * AI가 표시한 문제를 곧바로 부정행위로 받아들이지 않고, 저자에게 해명 기회를 주는 절차가 중요하다는 점은 제목만으로도 짐작할 수 있는 쟁점이다.
- **💡 데이터/AI 엔지니어의 시선:** 이상 탐지 모델을 운영해 본 사람이라면 익숙한 문제다. 모델이 "이상"이라고 표시한 것과 실제로 "잘못"인 것은 다르고, 그 사이를 메우는 것은 정밀도·재현율 같은 숫자와 사람의 검토 절차다. 사람의 평판이 걸린 판정에 AI를 쓸 때는 오탐 비용을 따로 계산하고, 결과를 "확인이 필요한 후보"로 다루는 설계가 필요하다.

---

> "If the grass is greener on the other side, maybe that's because you're not taking good care of your grass." - Unknown

남의 잔디를 부러워하기보다 내 잔디를 가꾸는 2027년이 되기를. 새해 복 많이 받으세요.

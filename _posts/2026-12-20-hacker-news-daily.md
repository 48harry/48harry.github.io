---
layout: post
title: "TypeScript는 SQL을 읽고, 추론 비용은 캐시로 녹고, GIF는 Rust로 다시 태어난다"
date: 2026-12-20 09:00:00 +0900
categories: [Tech, News]
tags: [Hacker News, Tech Trend]
keywords: ["TypeScript 7.1", "Content Mapper", "DeepSeek V4.1 Flash", "Supergif", "Rust"]
---

오늘의 세 꼭지는 모두 '이미 있는 틀 안에서 더 많이 해내기'다. TypeScript 컴파일러가 SQL과 CSS까지 타입 검사하게 되고, 오픈 웨이트 모델 추론 값은 캐시 덕에 바닥으로 내려가고, 1989년 포맷인 GIF는 Rust로 다시 짠 인코더로 더 가벼워진다.

### TypeScript's new Content Mapper API is a big deal
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://colinhacks.com/essays/typescript-content-mappers)
- **핵심 요약:**
  * TypeScript 7.1에 Content Mapper라는 1st-party 플러그인 시스템이 들어왔다. `tsconfig.json`의 `contentMappers`에 패키지를 등록하면, `tsc`가 등록된 확장자의 import를 만났을 때 파일 내용을 외부 실행 파일에 JSON-RPC(stdio)로 보내고, 매퍼는 가상의 TypeScript 모듈을 돌려준다.
  * 매퍼는 진단(diagnostics)을 돌려줘 원래 파일의 줄·열에 일반 `tsc` 오류로 띄울 수 있고, span mapping으로 가상 코드와 원본 파일을 이어 hover, 정의로 이동, 이름 바꾸기가 원본에서 동작한다. 외부 코드를 실행하므로 CLI에서는 `--runExternalCode`가 필요하고, VS Code에서는 workspace trust 뒤에 놓인다. 타입 검사만 하므로 실행 시점에는 여전히 번들러 플러그인이나 Node 로더가 필요하다.
  * 글쓴이는 지금까지 `.d.ts`를 디스크에 써 대는 codegen watcher, `vue-tsc`·`svelte-check` 같은 래퍼 컴파일러가 하던 일을 이것이 대신한다고 본다. 예시로 개발 DB에 붙어 `.sql` 파일의 파라미터·컬럼 타입과 nullability를 추론하는 Reylo(글쓴이가 만든 것), CSS Module 클래스 이름 오타를 잡는 css-modules-content-mapper, `.graphql`을 스키마로 검사하는 @gql.tada/content-mapper 등을 든다.
- **💡 데이터/AI 엔지니어의 시선:** 데이터 파이프라인에서 가장 자주 깨지는 곳은 코드와 SQL·스키마 파일 사이의 이음새다. 쿼리 결과 타입이 컴파일 단계에서 잡히면 '컬럼 이름 하나 바뀌어서 배치가 새벽에 죽는' 종류의 사고를 CI에서 먼저 막을 수 있다. 다만 매퍼가 개발 DB에 붙어 타입을 추론하는 구조라면, CI 환경에서 그 DB를 어떻게 띄우고 스키마 버전을 맞출지가 새 숙제가 된다. 외부 실행 파일을 컴파일러가 돌리는 구조이니 의존성 공급망 점검도 함께 챙길 일이다.

### Cheapest/Fastest Uncensored DeepSeek v4.1 1214 Flash – 812 token/s
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://compute.cheap/models/deepseek-v4-1-flash)
- **핵심 요약:**
  * Compute Cheap은 검열을 걷어낸(abliterated) 오픈 웨이트 모델을 토큰 단위로 팔고 스팟 NVIDIA GPU를 시간 단위로 빌려주는 서비스다. 이 페이지는 DeepSeek V4.1 Flash(1214 릴리스)의 abliterated 버전을 다루며, 컨텍스트 길이 1M에 텍스트·이미지 입력을 받는다고 적혀 있다.
  * 표시 가격은 100만 토큰당 입력 $0.0938, 캐시된 입력 $0.003(입력 가격의 3.2%), 출력 $0.375이다. 새 입력 4.1%, 캐시 입력 95.2%, 출력 0.72%라는 트래픽 구성을 가정한 '실제 비용' 추정치는 $0.0094이고, 페이지는 실제 청구액이 사용 방식에 따라 다르다고 밝힌다.
  * 같은 기준으로 다른 업체(Abliterator $0.026, Boundless $0.028 등)와 비교한 표를 싣고, 12월 14일에 확인한 값이라고 적었다. 제목의 812 token/s 속도나 하드웨어 정보는 페이지 본문에서는 찾지 못했다.
- **💡 데이터/AI 엔지니어의 시선:** 눈여겨볼 숫자는 표시 가격보다 '캐시 입력 95.2%'라는 가정이다. 같은 시스템 프롬프트와 문서를 반복해서 보내는 에이전트·RAG 워크로드라면 실제 비용은 캐시 적중률이 거의 다 정한다. 그래서 업체를 비교할 때는 우리 트래픽의 캐시 비율로 다시 계산해 봐야 한다. 검열을 걷어낸 모델은 안전 장치도 함께 빠졌다는 뜻이니, 서비스에 붙인다면 입력·출력 필터를 애플리케이션 쪽에서 따로 둬야 한다.

### Show HN: Supergif – Rethinking GIF compression 38 years later
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://github.com/jordanful/supergif)
- **핵심 요약:**
  * Supergif는 Rust로 처음부터 새로 짠 GIF 인코더다. 표준 GIF89a 포맷 안에서 픽셀 하나를 압축하는 비용을 보고 색을 고른다는 것이 핵심 아이디어다.
  * 장면마다 팔레트를 새로 만들고, 앞 프레임에서 바뀌지 않은 부분은 다시 쓰고, 남은 픽셀을 그릴 때는 압축기가 효율적으로 저장할 수 있는 패턴을 찾는다.
  * README는 11개 벤치마크 클립에서 비슷한 화질 기준으로 gifski, FFmpeg, gifsicle보다 26~32% 적은 바이트를 썼다고 밝힌다(gifski 대비 25.8%, FFmpeg 대비 30.7%, FFmpeg + gifsicle `--lossy=80` 대비 32.2%). 영상 전체를 메모리에 올려 인코딩하므로 짧은 클립부터 시작하라고 권한다.
- **💡 데이터/AI 엔지니어의 시선:** 새 포맷을 만들지 않고 디코더 쪽은 그대로 둔 채 인코더만 똑똑하게 만든 점이 좋다. 배포 비용 없이 바로 이득을 보는 전형적인 방법이다. 모델 데모나 대시보드 화면 녹화를 GIF로 문서에 붙이는 일이 많은 팀이라면 저장소와 CDN 트래픽이 줄어든다. 다만 영상 전체를 메모리에 올리는 방식이라 서버에서 일괄 변환한다면 클립 길이와 동시 작업 수에 상한을 두는 편이 안전하다.

---

> "Health is the greatest of all possessions." - Jonathan Swift

컴파일러도, 추론 비용도, GIF도 더 가벼워진 하루다. 오늘은 몸도 조금 가볍게 챙기자.

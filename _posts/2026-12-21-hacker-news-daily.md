---
layout: post
title: "새어 나온 Gemini 채팅 제목, 해부된 Mistral 5, 그리고 스스로 조이는 화물 고리"
date: 2026-12-21 08:49:44 +0900
categories: [Tech, News]
tags: [Hacker News, Tech Trend]
keywords: ["Gemini", "Punctual", "Mistral 5", "Gated DeltaProduct", "MoE"]
---

오늘 Hacker News 상위권은 보이지 않던 곳에서 새어 나온 데이터, 모델 안쪽 설계도, 그리고 트럭 짐칸을 단단히 묶는 작은 고리 하나다. 보안, 아키텍처, 물리 세계의 엔지니어링이 나란히 올라왔다.

### I got a live feed of everyone's Gemini chat titles
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://paul.koeck.dev/writeups/gemini-chat-titles)
- **핵심 요약:**
  * 글쓴이는 Gemini의 업데이트 피드에서 다른 사용자들의 채팅 제목과 ID가 흘러나오는 것을 발견했다. Gemini는 백그라운드 작업 완료 같은 갱신을 받으려고 Punctual이라는 서비스에 "watch"를 등록하는데, watch 경로에서 자기 계정 필터를 빼도 다른 사용자의 갱신이 돌아왔다. 로그인하지 않은 상태, 쿠키나 OAuth 토큰 없이도 같은 피드가 동작했다.
  * 비공개 객체는 로그아웃 상태에서 `UNAUTHENTICATED`로 막혔지만, 사용자별 Gemini 알림은 소유자가 `is_public`으로 설정돼 있었다. 경로 한 칸에 프롬프트로 만든 채팅 제목이 들어 있었고 작업이 `in_progress`일 때부터 보였다. 노출된 것은 채팅 제목, 채팅·턴 ID, 작업 상태, 시각 정보, 가명 사용자 식별자이고, 전체 프롬프트나 Gemini 답변은 들어 있지 않았다고 글쓴이는 밝힌다.
  * 9월 7일 제보, 9월 10일 접수, 11월 19일 수정 완료(제보 70일 뒤) 순서로 처리됐고, 보상은 $31,337, 심각도는 "critical"로 적혀 있다. 개념 증명은 HTTP 요청 4번으로 끝났다.
- **💡 데이터/AI 엔지니어의 시선:** 프롬프트 본문은 막았지만 프롬프트로 만든 제목이 메타데이터 경로에 실려 나갔다는 점이 핵심이다. LLM 서비스에서 요약, 제목, 태그 같은 파생 데이터는 원문만큼 민감한데도 로그·큐·알림 같은 주변 시스템에서는 덜 민감한 값처럼 다뤄지기 쉽다. 이벤트 스트림이나 pub/sub 토픽에 사용자 콘텐츠에서 만든 값을 넣을 때는 권한 필터를 클라이언트가 넣는 경로 조건에 맡기지 말고 서버에서 강제해야 한다.

### Mistral 5 Architecture Notes
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://sebastianraschka.com/blog/2026/mistral-5-architecture-notes.html)
- **핵심 요약:**
  * Mistral 5 Flash는 전체 422B, 토큰당 활성 약 24B 파라미터에 디코더 블록 52개이고, Mistral 5 Nano는 전체 95B, 활성 약 7B에 블록 40개다. Flash는 Gated DeltaProduct 선형 어텐션 층 40개와 희소 multi-query attention 층 12개를 섞는다. 글은 두 모델이 Mistral과 NVIDIA Nemotron 팀이 함께 사전학습해 Nemotron 3.5 Super VL과 닮았다고 설명한다.
  * 소프트맥스 어텐션은 모든 query head가 key·value head 하나를 공유하는 MQA이고, DeepSeek Sparse Attention에서 가져온 인덱서가 새 토큰마다 최대 2,048개 위치만 고른다. 1M 토큰 컨텍스트에서는 query head마다 약 0.2%의 토큰만 보지만 KV 캐시는 모든 키와 값을 그대로 저장한다. Gated DeltaProduct는 토큰마다 delta-rule 갱신을 세 번 하고 한 번 읽는 Gated DeltaNet 변형이다.
  * MoE 층마다 routed expert가 512개이고, Flash는 토큰당 10개를 고르고 모든 토큰을 처리하는 shared expert를 하나 더 돌린다. routed expert는 Flash 기준 5,632 대신 1,536차원 잠재 공간에서 동작한다. 글쓴이의 DGX Spark(llama.cpp, 4비트 expert 가중치)에서 Nano는 초당 약 22토큰을 생성했고, 최대 RAM은 8,192 토큰 컨텍스트에서 56.2 GiB, 1M 토큰 컨텍스트에서 77.5 GiB였다.
- **💡 데이터/AI 엔지니어의 시선:** 선형 어텐션과 희소 어텐션을 섞어 긴 컨텍스트 계산량을 줄여도, KV 캐시는 여전히 전부 저장된다는 대목이 서빙 관점에서 중요하다. 1M 컨텍스트를 광고대로 쓰면 계산보다 메모리가 먼저 한계에 닿는다는 뜻이고, 실제로 같은 모델의 최대 RAM이 컨텍스트 길이에 따라 크게 달라졌다. 자체 호스팅을 검토한다면 벤치마크 점수보다 우리 워크로드의 평균 컨텍스트 길이에서 메모리를 먼저 재 보는 편이 맞다.

### The Load Choker: An Australian Invention That Makes Tie-Down Faster and Safer
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://www.core77.com/posts/145995/The-Load-Choker-An-Australian-Invention-That-Makes-Tie-Down-Faster-and-Safer)
- **핵심 요약:**
  * Load Choker는 트럭 화물을 묶을 때 쓰는 호주 발명품으로, 기사는 "a glorified horseshoe"(말발굽을 그럴듯하게 키운 것)라고 묘사한다. 체인용으로 소뿔 모양 버전도 있다.
  * 끈을 짐칸 한쪽에서 Load Choker를 거쳐 화물 아래로 돌리고, 반대편으로 올려 다시 Choker를 지나 반대쪽에 거는 방식이다. 조이면 끈이 화물을 감싸 단면이 가장 작아지고, 급정거로 화물이 움직이려 하면 오히려 더 세게 조인다.
  * 위로만 래칫 스트랩을 걸치는 일반적인 방식은 운송 중 화물 모양이 바뀌면 끈이 더는 잡아 주지 못할 수 있다는 문제를 해결하려는 것이다. 트럭 운전자들은 화물 전체를 한 바퀴 감는 "belly-wrapping"보다 훨씬 빠르다고 한다고 기사는 전한다. 가격이나 수치 자료는 기사에 없다.
- **💡 데이터/AI 엔지니어의 시선:** 하중이 바뀔수록 더 단단해지는 구조는 시스템 설계에서도 반가운 성질이다. 장애가 날 때 상태가 풀리는 대신 안전한 쪽으로 조여지게 만드는 fail-safe 설계, 예를 들어 배포 중 이상 신호가 커질수록 트래픽을 자동으로 줄이는 롤백 장치와 같은 생각이다. 도구가 단순할수록 현장에서 실제로 쓰인다는 점도 같다.

---

> "Health is the greatest of all possessions." - Jonathan Swift

데이터는 단단히 묶고, 몸은 가볍게 푸는 월요일이 되기를.

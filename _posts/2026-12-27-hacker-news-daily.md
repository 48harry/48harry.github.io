---
layout: post
title: "노트북 위 AI는 11개월 늦게 온다, 꽃무늬로 채우는 알고리즘, 오프라인 거래 분류기"
date: 2026-12-27 09:00:00 +0900
categories: [Tech, News]
tags: [Hacker News, Tech Trend]
keywords: ["Epoch Capabilities Index", "Poisson disk sampling", "Voronoi"]
---

일요일 Hacker News에는 노트북 위의 AI가 프런티어를 얼마나 늦게 따라오는지 잰 분석, 꽃무늬로 아무 모양이나 채우는 알고리즘, 그리고 은행 거래 내역을 오프라인으로 분류하는 작은 도구가 올라왔다.

### Frontier AI arrives in laptop-sized open models approximately 11 months later
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://epoch.ai/data-insights/laptop-open-models-eci-gap)
- **핵심 요약:**
  * Epoch AI는 48GB MacBook Pro에 들어가는 40B 파라미터 미만 오픈 웨이트 모델을 Epoch Capabilities Index(ECI)로 추적해 프런티어 모델과 비교했다. 2024년 1월 이후 가장 좋은 작은 오픈 모델이 프런티어 성능에 도달하기까지 평균 11.2개월(90% 신뢰구간 9.8~12.2개월)이 걸렸다.
  * 기록을 세운 작은 오픈 모델은 해마다 ECI 약 13.5점씩, 프런티어는 17.2점씩 올랐다. 벤치마크마다 차이가 커서 Terminal-Bench 4.1, FrontierCode 2.0, CritPt v2에서는 약 5~7개월 뒤처졌지만, 오프라인 사실 회상 벤치마크인 SimpleQA Verified에서는 약 28개월 뒤처졌다. 이 벤치마크 점수 분산의 약 73%는 파라미터 수로 설명된다.
  * 48GB MacBook Pro(M5 Pro)에서 1시간짜리 코딩 에이전트 과제를 돌린 시험에서 Qwen4 35B-A3B, Inkling 2 Mini, Muse Glimmer 1.5 세 모델 모두 코딩 부분을 시간 안에 끝냈다. 다만 속도 결과는 과제 하나에서 나온 것이라 모든 작업을 대표하지 않는다고 Epoch AI는 밝힌다.
- **💡 데이터/AI 엔지니어의 시선:** 코딩·에이전트 작업은 몇 달 차이인데 사실 회상은 2년 넘게 차이 난다는 결과가 실무에 주는 힌트가 크다. 작은 로컬 모델은 지식을 외우는 일보다 도구를 쓰고 추론하는 일에 강하다는 뜻이니, 로컬 모델을 쓸 때는 검색이나 RAG로 사실 정보를 바깥에서 넣어 주는 구성이 자연스럽다. 공장이나 연구실처럼 데이터를 밖으로 못 내보내는 곳에서 로컬 모델 도입을 검토할 때 이 차이를 기준으로 작업을 나눠 볼 만하다.

### Filling arbitrary shapes with non-overlapping procedural floral patterns
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://www.media.mit.edu/projects/non-overlapping-floral-patterns/overview/)
- **핵심 요약:**
  * MIT Media Lab의 프로젝트로, 임의의 모양을 서로 겹치지 않는 꽃과 잎 무늬로 채우는 절차적 알고리즘이다. 만든 이는 핵심 아이디어가 대부분의 장식 무늬로 일반화될 수 있다고 본다.
  * Poisson disk sampling으로 고르게 퍼진 기준점을 찍고, 그 Voronoi 다이어그램으로 각 요소의 칸을 정한다. 덩굴은 칸을 가로지르지 않고 칸 테두리를 따라가며, Lloyd relaxation으로 간격을 고르게 하고, 가장 덜 꺾이는 경로를 고르는 신장 숲으로 덩굴 네트워크를 만든다. 칸 넓이와 꺾임 각도로 꽃과 잎을 배정하고, 남은 칸은 떨어진 꽃잎이 된다.
  * 입력 폰트를 꽃무늬 장식 폰트로 바꾸는 데 쓸 수 있고(OTF의 COLR 테이블로 색까지), 1비트 영상 "Bad Apple"의 모든 프레임에 적용해 스트레스 테스트도 했다.
- **💡 데이터/AI 엔지니어의 시선:** 생성 모델 없이도 고전적인 계산 기하 도구 몇 개를 잘 엮으면 꽤 그럴듯한 생성 결과가 나온다는 좋은 예다. Poisson disk sampling과 Voronoi는 센서 배치, 공간 데이터 샘플링, 물류 거점 구역 나누기처럼 데이터 쪽에서도 자주 쓰는 도구라, 이렇게 눈에 보이는 결과로 익혀 두면 응용할 곳이 많다.

### Offline 2026 IRS Schedule C bank CSV categorizer
- **원문 읽기:** [Hacker News 기사 링크 바로가기](https://github.com/CARSONBOO/2026-schedule-c-csv-categorizer)
- **핵심 요약:**
  * 원문은 GitHub 저장소인데, 이번에는 페이지를 읽지 못했다. 아래 내용은 제목만 보고 쓴 것이라 실제 저장소 내용과 다를 수 있다.
  * 제목으로 보면 은행에서 내려받은 CSV 거래 내역을 인터넷 연결 없이 미국 국세청(IRS) Schedule C 항목으로 분류해 주는 도구다. 어떤 방식으로 분류하는지, 어떤 제약이 있는지는 저장소에서 확인해야 한다.
  * 세금 신고에 쓰기 전에는 결과를 직접 확인하고 전문가 조언을 받는 편이 안전하다.
- **💡 데이터/AI 엔지니어의 시선:** 금융 거래 내역처럼 민감한 데이터를 다루는 도구가 "오프라인"을 앞세운다는 점이 요즘 흐름을 보여 준다. 거래 내역 분류는 규칙 기반으로 시작해 애매한 건만 사람이나 모델에게 넘기는 구조가 흔한데, 어느 방식이든 분류 결과에 근거(어떤 규칙이나 키워드로 분류했는지)를 함께 남겨야 나중에 검토하고 고칠 수 있다.

---

> "It's your life-but only if you make it so." - Eleanor Roosevelt

주말의 끝, 다음 주를 내 손으로 설계해 보는 일요일이 되기를.

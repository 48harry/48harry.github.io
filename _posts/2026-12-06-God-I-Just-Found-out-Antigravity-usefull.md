---
layout: post
title: God I just found out antigravity usefull
subtitle:
description: 무료 CLI툴 (근데 성능이 그나마 괜찮은)
tags:
  - LLM
mathjax: true
author: Geunyeong Cho
published: false
date: 2026-12-06 12:54:40 +0900
---
### 흑수저를 위한 코딩 CLI툴 Antigravity

사실 이거 외에 다른 코딩 에이전트 툴이 있을지 모르겠지만 Gemini에서 제공하던 CLI툴이 있었는데 올해 6월부터 범 android 플랫폼 아래 Antigravity로 떨어져 나왔다

Gemini는 크게 4가지 요금체계가 있는데 (CC랑 비교한거)
Individual (free) / Plus / Pro (pro) / Ultra (max)

대학생이면 1년동안 주는 google ai plus가 클로드로 치면 토큰량이 free랑 pro 사이에 있는, 근데 프런티어모델은 건들지 못하는. 이라고 보면 된다

GPT, Claude랑 다르게 Gemini 애네는 맨날 네이밍을 바꿔대서 (헤비유저도 아니라서 관심도 크게 없음) 헷갈리는데, 11월부터 Hydrogen-Neon-Argon-Carbon 이렇게 나뉜다
근데 오늘 Antigravity로 정말 간단한 바이브코딩을 해보니 Hydrogen이 Haiku까지는 아니고 그래도 Sonnet급정도는 되는것같다.

### K-패스 카운팅 전용 앱 제작

이번달부터 출근을 안하게 되니 K패스 환급 최소기준인 월 15회를 카운팅을 해야했다. K패스 공식앱에서 누적 몇회를 탑승했는지, 어떤 혜택이 적용되는지 (모두의카드 or 일반형 등등) 확인을 할 수 있는데 이게 지연이 3-5일정도 있어서 이걸로는 계산을 하는데 번거로움이 있다. 그래서 정말 초단순하게 버스나 지하철을 탈때마다 버튼 클릭해서 확인하는 위젯을 만들고싶었다.

뭔가 이거한다고 클로드토큰쓰기는 아까워서 시험삼아 Antigravity로 작업해봤다 (사실 이정도는 CLI까지 갈 필요도 없긴한데 그냥 손도 안대고 )
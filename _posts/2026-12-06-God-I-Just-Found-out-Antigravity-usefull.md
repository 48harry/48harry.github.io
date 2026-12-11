---
layout: post
title: God I just found out antigravity usefull
subtitle:
description: 초간단 K패스 카운팅앱 만들기
tags:
  - LLM
  - Antigravity
mathjax: true
author: Geunyeong Cho
published: true
date: 2026-12-06 12:54:40 +0900
---
### 흑수저를 위한 코딩 CLI툴 Antigravity

사실 이거 외에 다른 코딩 에이전트 툴이 있을지 모르겠지만 Gemini에서 제공하던 CLI툴이 있었는데 올해 6월부터 범 android 플랫폼 아래 Antigravity로 떨어져 나왔다

Gemini는 크게 4가지 요금체계가 있는데 (ClaudeCode랑 비교한거)
Individual (free) / Plus / Pro (pro) / Ultra (max)

대학생이면 1년동안 주는 google ai plus가 클로드로 치면 토큰량이 free랑 pro 사이에 있는, 근데 프런티어모델은 건들지 못하는. 이라고 보면 된다

GPT, Claude랑 다르게 Gemini 애네는 맨날 네이밍을 바꿔대서 (헤비유저도 아니라서 관심도 크게 없음) 헷갈리는데, 11월부터 Hydrogen-Neon-Argon-Carbon 이렇게 나뉜다
근데 오늘 Antigravity로 정말 간단한 바이브코딩을 해보니 Hydrogen이 Haiku까지는 아니고 그래도 Sonnet급정도는 되는것같다.

### K-패스 카운팅 전용 앱 제작

이번달부터 출근을 안하게 되니 K패스 환급 최소기준인 월 15회를 카운팅을 해야했다. K패스 공식앱에서 누적 몇회를 탑승했는지, 어떤 혜택이 적용되는지 (모두의카드 or 일반형 등등) 확인을 할 수 있는데 이게 지연이 3-5일정도 있어서 이걸로는 계산을 하는데 번거로움이 있다. 그래서 정말 초단순하게 버스나 지하철을 탈때마다 버튼 클릭해서 확인하는 위젯을 만들고싶었다.

뭔가 이거한다고 안그래도 허덕이는 클로드토큰을 쓰기는 아까워서 시험삼아 Antigravity로 작업해봤다 (사실 이정도는 코딩툴까지지 갈 필요도 없긴한데 그냥 손도 안대고 테스트해보고싶어서)

``` prompt
일반버스, 광역버스, 신분당선을 몇번탔는지 기록하는 안드로이드 앱 및 위젯을 만들거야.
위젯으로 탈때마다 클릭해서 숫자를 기록하게하고 K패스 충족기준인 15회가 넘는지 체크하는 앱을 만들어줘.
(Model : Hydrogen - high)
```

![291](assets/img/Pasted%20image%2020261211181350.png)![293](assets/img/Pasted%20image%2020261211181336.png)
진짜 초간단하게 딱 이렇게 프롬프트짜서 보냈더니 (Automode기준) 5분만에 앱을 만들어줬다
필요한 기능은 다 구현되어있고 구체적으로 설명해주지 않은 월별기록, 전월조회, 알림기능도 알아서 구현해줬다.


![235](assets/img/Pasted%20image%2020261211181428.png)
위젯도 정상적으로 필요한것만 딱 구현된모습

### 토큰사용량은?

정확히 얼마나 되는지 파악을 못하긴 했는데 주간사용량 기준으로 10-15% 사용한것같다.
놀랍게도 Individual/Plus는 5시간세션이 따로 없고 주간세션만 있어서 긴급할때 써먹기 유용할것같다. (그래봐야 free 주간세션이 pro 5시간세션의 2-3배남짓이겠지만)
아니면 CC / Codex를 메인으로 쓰고 agy는 검증용 subagent 혹은 security check정도로 역할분담을 해도 좋을것같다. (gemini 피셜 hydrogen은 sonnet보다는 security/halucination 측면에서 근소우위라고 함)

논외로 6월달에 Antigravity로 미리 코딩에이전트의 참맛을 알았더라면 그때부터 CC쓰기 시작했을것같긴하다. 이걸 왜 이제야 알았지?
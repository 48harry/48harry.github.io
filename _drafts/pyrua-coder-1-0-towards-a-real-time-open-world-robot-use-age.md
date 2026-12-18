---
layout: post
title: "PyRUA-Coder 1.0: Towards a Real-Time Open-World Robot-Use Agent"
subtitle:
description: "코드 속 짧은 주석으로 추론을 대신하는 실시간 제로샷 로봇 조작 에이전트를 제안한 논문 리뷰"
tags: ["paper-review", "에이전트", "LLM", "AI"]
date: 2026-12-18 13:47:13 +0900
mathjax: true
author: Geunyeong Cho
published: false
---

논문 : [arXiv 2612.17172](https://arxiv.org/abs/2612.17172) · Ruiyang Si, Guodong Lv, Jiayu Huang et al.

### 배경

로봇 조작에서 대규모 Vision-Language-Action(VLA) 모델은 시뮬레이션 벤치마크 점수를 꾸준히 올려 왔지만, 학습 분포를 벗어난 환경에서는 잘 일반화하지 못한다. 반대 방향으로 frontier 언어 모델이 코드를 써서 로봇 API를 호출하는 Code-as-Policy 계열은 범용 추론 능력 덕분에 새 과제에 강하다. 그러나 이런 에이전트는 매 단계 긴 chain-of-thought를 생성하고 거대 모델을 원격으로 호출하므로, 한 턴에 수 초에서 수십 초가 걸리고 에피소드 하나에 수만에서 수십만 토큰을 쓴다. 실시간으로 움직여야 하는 로봇에는 맞지 않는다.

PyRUA-Coder 1.0은 그 중간을 노린다. 27B 규모의 열린 모델로 frontier 에이전트에 가까운 제로샷 일반화를 얻으면서, 한 턴을 1초 안쪽으로 줄이는 것이 목표다.

### 문제 정의

논문이 해결하려는 질문은 세 가지다.

- 추론 과정을 별도의 긴 생각 블록 없이도 유지할 수 있는가
- 시뮬레이션 두 곳에서만 학습한 모델이 처음 보는 벤치마크와 실제 로봇으로 옮겨 가는가
- 이 모든 것을 단일 소비자 GPU에서 실시간 속도로 돌릴 수 있는가

### 핵심 아이디어

핵심은 Residual Contextual Reasoning(RCR)이다. 모델은 따로 chain-of-thought를 쓰지 않고, 실행할 파이썬 코드 안에 줄 단위 주석으로 짧은 추론을 남긴다. 주석은 바로 다음 줄이 왜 필요한지만 적고, 전체 계획은 대화 맥락에 이미 남아 있는 관찰과 이전 코드에 기댄다. 추론이 행동과 같은 자리에 붙어 있으니 생각이 길어지지 않고, 다음 턴에서도 지난 판단이 코드와 함께 다시 읽힌다.

![Figure 2](/assets/img/papers/2612.17172/fig2.png)
*Figure 2. 통일된 harness와 Residual Context Distillation, 강화학습으로 이어지는 전체 방법 (출처: 논문)*

행동 표현으로는 end-effector 좌표 대신 코드를 쓴다. 저자들은 Code as Action이 EEF as Action을 포함한다고 본다. 코드 한 셀 안에서 관찰만 할 수도, 동작 하나만 할 수도, 여러 동작을 반복문으로 묶을 수도 있기 때문이다. 실제 학습 데이터에서 셀의 20.4%는 관찰만 하고, 49.3%는 동작 하나, 30.3%는 그 이상을 묶었으며 셀당 평균 동작 수는 1.43이었다.

### 방법

로봇과의 접점은 하나의 harness로 통일한다. 같은 system prompt, 12개 함수로 된 Robot API, 그리고 로봇마다 다른 Embodiment Card가 들어간다. Robot API는 관찰(task, state, image, show, camera_meta), 인식(locate, segment, back_project), 구동(move_to, set_gripper, home, finish)으로 나뉜다. Embodiment Card는 팔 개수, 좌표계, 그리퍼 특성처럼 로봇마다 달라지는 내용만 적는다.

기반 모델은 Qwen3.8-27B이고 vision encoder는 고정한다. 학습 환경은 LIBERO와 RoboDojo 두 곳뿐이며 전체 비용은 약 12,000 H100-hour다.

1단계 Residual Context Distillation은 GPT-6 Astra가 만든 궤적 2,048개로 SFT를 한다. 핵심은 teacher에게만 추가 안내를 주고 학생 데이터에는 그 안내를 지운다는 점이다. teacher는 extended thinking을 끈 상태에서 RCR 형식으로 코드를 쓰도록 유도되고, 학생은 안내 없이 같은 코드를 재현하도록 배운다. 데이터는 두 환경을 1:1로 섞는다.

2단계는 GRPO에 Score Centering을 더한 강화학습이다. critic과 KL 항이 없고, 기반 모델 성공률이 5~85% 사이인 LIBERO 40개 과제와 RoboDojo 21개 과제만 쓴다. 성공 판정 함수는 모델에게 숨기고, 모델이 finish("success")를 부른 경우에만 이진 보상을 준다. 이 덕분에 모델은 끝났다고 선언하는 시점까지 스스로 판단해야 한다. 390 step 동안 평균 보상이 0.53에서 0.75로 올랐고, 올바른 finish 호출 비율이 66.2%에서 74.0%로 개선됐다.

### 실험 결과

먼저 harness 설계의 효과다. 인식 도구를 하나씩 빼면 Qwen 기반 모델의 LIBERO-PRO 성공률이 28.8에서 22.5, 12.5, 0.0으로 떨어졌다. GPT-6 Astra도 69.3에서 36.9로 떨어졌지만 GPT-6.2 Astra는 RGB만으로 77.6%를 냈다. 저자들은 이를 약한 모델일수록 더 강한 harness가 필요하다고 요약한다. 학습 전 기반 모델은 LIBERO 3.0%, RoboDojo 2.6%에 그쳤다.

학습 후에는 LIBERO 88.5, LIBERO-PRO 80.6, RoboDojo 34.1을 기록했다. 같은 PEAR 프로토콜에서 최대 effort의 GPT-6 Astra는 LIBERO 77.5, LIBERO-PRO 73.1이었다.

기존 코드 에이전트 PEAR와 비교하면 LIBERO, LIBERO-PRO, RoboDojo, RoboTwin, RoboLab에서 각각 75.5 / 62.4 / 2.6 / 12.2 / 33.3 대 88.5 / 80.6 / 34.1 / 57.1 / 61.2였다. 에피소드당 토큰은 PEAR가 48k~176k인 데 비해 PyRUA-Coder는 1.7k~8.8k로 18~45배 적었다. PEAR 에피소드의 약 3분의 2는 256k 토큰 한도에 걸렸다.

RCR의 효과는 학습 분포 안과 밖에서 다르게 나타난다.

![Figure 6](/assets/img/papers/2612.17172/fig6.svg)
*Figure 6. Residual Contextual Reasoning 유무에 따른 학습 분포 안팎의 성능 차이 (출처: 논문)*

- 학습한 벤치마크에서는 RCR 유무 차이가 약 ±1포인트로 거의 없다.
- 처음 보는 RoboTwin에서는 42.0에서 48.6으로 6.6포인트, RoboLab에서는 40.4에서 52.5로 12.1포인트 올랐다.
- 같은 행동을 반복하는 loop 비율은 12.7%와 35.8%에서 0.4%와 3.3%로 줄었고, 올바른 finish 비율은 54.6/43.0에서 69.9/56.1로 올랐다.
- RCR 응답은 52~85% 길고 토큰도 13~66% 더 쓰지만, 새로 풀게 된 에피소드에서는 API 호출 수가 30~51% 적었다. 한 줄 주석이 헛도는 시도를 줄인 셈이다.

제로샷 일반화는 RoboLab-120에서 20.0, 52.5, 61.2, RoboTwin 2.0에서 23.3, 48.6, 57.1로 기반 모델, SFT, RL 순서로 올랐다. RoboTwin 2.0에서 최고 VLA인 Pelican-VLA 0.5는 4.0%, 최고 World Action Model인 Dream-1은 15.0%, PEAR는 12.2%였고 PyRUA-Coder는 57.1%로 3.8배 높았다. 비교한 9개 모델 중 4개는 0%였다.

![Figure 7](/assets/img/papers/2612.17172/fig7.svg)
*Figure 7. 기반 모델, SFT, RL 단계별 제로샷 벤치마크 성능 (출처: 논문)*

속도 면에서는 한 턴 평균 출력이 154 토큰으로 PEAR의 2,850 토큰보다 훨씬 짧다. multi-token prediction의 평균 수락 길이를 3.75에서 5.75로 53% 늘렸고 Block Verification을 쓰면 최대 7.90까지 올랐다. 그 결과 RTX 4090 48GB 한 장에서 FP8로 턴당 0.91초가 걸렸는데, 이는 PEAR(12.9초)보다 14배, GPT-6 Astra(22.3초)보다도 빠르다. 2×B300에서는 턴당 0.15초였다.

실제 로봇 실험은 양팔 Franka FR3에서 7개 과제군으로 진행했다. 쌓기 과제는 10번 중 7번 성공(평균 99.6초, 12.1회 호출)했고, 실패 3번은 운영자 정지 2번과 연결 오류 1번이었으며 잘못된 성공 선언은 없었다. 어지러운 장면에서 물건 찾기는 10번 중 8번 성공했다. 실패는 햄버거 장난감을 거북이로 착각한 경우와 자기 충돌로 멈춘 경우였다.

![Figure 10](/assets/img/papers/2612.17172/fig10.png)
*Figure 10. 실제 양팔 로봇에서 수행한 쌓기 과제 시행 기록 (출처: 논문)*

### 한계와 열린 질문

저자들이 밝힌 한계는 다음과 같다.

- 27B 백본과 비교적 작은 SFT 데이터를 쓴다. 긴 양팔 과제에서는 여전히 frontier 상용 모델에 뒤진다.
- 과제 지시문이 얼마나 명확한지에 성능이 좌우된다.
- 두 환경을 1:1로 섞은 비율의 영향은 따로 실험하지 않았다.
- 가림, 유리 같은 투명 물체, 캘리브레이션 표류처럼 인식이 흔들리는 상황은 집중적으로 시험하지 않았다.

리뷰어 관점에서 남는 질문도 있다.

- RoboTwin 2.0의 VLA와 WAM 수치는 Open-HumanWAM에서 과제당 50 에피소드로 잰 값이고, PEAR와 PyRUA-Coder는 논문 자체 프로토콜로 쟀다. RoboDojo의 공개 리더보드(22.48%)도 다른 프로토콜이다. 3.8배라는 격차를 그대로 읽기는 어렵다.
- 성능 상당 부분이 locate, segment 같은 인식 도구에서 나온다. 도구를 빼면 0%까지 떨어지는 결과는 모델 자체의 시각 이해보다 harness 의존도가 높다는 뜻으로도 읽힌다.
- 실제 로봇 실험은 과제당 10번이라 성공률의 신뢰구간이 넓다.

### 마치면서

<!-- ✏️ 내 생각 -->

<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->

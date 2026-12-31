---
layout: post
title: "GWM-Elysium-v1: Towards Agent-Driven World Models for Real-Time Omni Streaming Interaction"
subtitle:
description: "에이전트가 관리하는 참조 시퀀스로 영상과 소리를 실시간 생성하는 world model을 제안한 논문 리뷰"
tags: ["paper-review", "AI", "에이전트", "성능"]
date: 2026-12-31 10:36:03 +0900
mathjax: true
author: Geunyeong Cho
published: false
---

논문 : [arXiv 2612.45408](https://arxiv.org/abs/2612.45408) · Dianyi Wang, Leheyi De, Shu Yao et al.

### 배경

world model은 행동에 따라 환경이 어떻게 변하는지 예측하는 모델이다. 이 논문은 그 변화를 소리와 영상이 맞물린 연속 스트림으로 실시간 렌더링하는 상호작용형 world model을 다룬다. 한 세션 안에서 사용자는 3D 장면을 돌아다니고, 참조 이미지로 캐릭터를 불러오고, 캐릭터와 대화하면서 주변을 바꿀 수 있다. 한 번의 지시가 이후 요청에서 언급하지 않아도 계속 효력을 가져야 하므로, 모델은 어떤 이전 제약이 아직 살아 있는지 판단하면서 진행 중인 움직임이나 대화를 끊지 않고 새 지시를 반영해야 한다.

기존의 양방향(bidirectional) 영상 diffusion 모델은 클립 전체에 attention을 걸어 텍스트, 이미지, 영상을 결합한다. 하지만 라이브 스트림에서는 미래 프레임이 오기 전에 현재 chunk를 만들어야 한다. 스트리밍 편집, 카메라 제어, 공간 proxy 렌더링을 각각 다루는 causal 모델은 있었지만, 부분적인 사용자 요청을 하나의 causal 시청각 렌더러용 제어로 일관되게 바꾸는 장치가 필요했다.

### 문제 정의

저자들은 이 설정에서 네 가지 과제를 든다.

- 조정: planner와 renderer가 턴 단위 지시, 지속되는 대상 참조, 프레임 단위 시각 입력을 맞춰야 한다.
- 인과성: 참조 인코딩과 시청각 denoising 전체에서 미래 chunk 정보가 새지 않아야 한다.
- 연속성: 긴 시퀀스에서 자기회귀 오차 누적을 막고, 지시가 바뀌는 지점에서도 진행 중인 움직임을 유지해야 한다.
- 지연: renderer는 재생 속도를 따라가야 하고, 헤드셋은 chunk 사이에도 머리 움직임에 반응해야 한다.

### 핵심 아이디어

GWM-Elysium-v1은 VLM 에이전트인 Omni Planner와 33B 시청각 diffusion transformer인 Omni Streaming Renderer를 Stateful Multimodal Reference Sequence라는 하나의 인터페이스로 묶는다. 이 시퀀스는 planner가 관리하는 세계 상태이면서 동시에 renderer의 조건 입력이다. 구조화된 텍스트로 대상과 참조 이미지를 연결하고, 첫 프레임, 라이브 영상, 공간 proxy를 선택적으로 포함한다.

![Figure 4](/assets/img/papers/2612.45408/fig4.svg)
*Figure 4. Omni Planner가 만든 참조 시퀀스로 공유 causal DiT가 720p 영상과 소리를 생성하는 전체 구조 (출처: 논문)*

planner는 턴 $t$마다 다음처럼 갱신 계획을 만든다.

$$ \Delta_t = \mathcal{P}(x_t, o_{t-1}, \mathcal{R}_{t-1}, m_{t-1}) $$

- $x_t$: 사용자 입력(텍스트, 이미지, 영상, 음성 인식 결과)
- $o_{t-1}$: 직전에 렌더링된 프레임
- $\mathcal{R}_{t-1}$: 현재 활성 참조 시퀀스, $m_{t-1}$: 대상과 참조의 연결 기록인 상호작용 기억
- $\Delta_t$: 바꿀 대상, 의도한 효과, 시점, 새 지시나 참조를 담은 갱신 계획

planner는 요청과 관련된 항목만 고친다. 사용자가 사진 속 안경을 아바타에게 씌운 뒤 모자를 추가하면, 안경의 참조는 그 사진으로 그대로 남는다. renderer는 다음 chunk 경계에서 갱신된 시퀀스와 최근 시청각 기록을 합쳐 생성한다. 같은 백본 하나가 7가지 과제(텍스트·이미지 기반 생성, 라이브 영상 편집, 참조 기반 생성과 편집, 대화형 아바타, 공간 영상, proxy 렌더링)에서 720p 영상과 스테레오 소리를 만든다.

### 방법

renderer는 양방향 모델인 MiniMax-H3를 스트리밍용 causal 모델로 바꾼 것이다. 들어오는 영상을 chunk 하나씩(24fps에서 17프레임) 인코딩하고, attention은 chunk 안에서는 양방향, 최근 chunk들의 sliding window에 대해서는 causal로 건다.

<!-- 🖼 Figure 7: chunk 안은 양방향, chunk 사이는 causal인 attention mask — 직접 붙여넣기 -->

학습은 네 단계다.

- 1단계: 7개 과제를 함께 학습한 양방향 teacher를 만든다. 영상과 소리가 같은 시간값을 공유하는 flow matching을 쓴다.
- 2단계: chunk 단위 teacher forcing으로 causal student를 학습한다. 각 noisy chunk는 앞선 clean chunk를 최대 7개까지 본다.
- 3단계: 지시가 중간에 바뀌는 시청각 시퀀스를 섞어, 진행 중인 동작을 이으면서 새 지시에 반응하는 법을 배운다.
- 4단계: Self Gradient Forcing과 distribution matching distillation(DMD)으로 student가 자기 생성 결과를 기록으로 쓰면서 4단계 denoising을 배운다.

4단계의 핵심 기법이 segment-aligned scoring이다. 채점 창을 고정하면 서로 다른 두 지시에 걸칠 수 있다. 그렇다고 지시별 구간만 따로 채점하면 전환 시점의 시각 맥락이 사라진다. 그래서 다중 이벤트 rollout마다 한 지시가 적용되는 구간 하나를 골라 그 지시로만 채점하고, 지시가 바뀐 뒤의 구간이면 teacher와 critic에게 student가 전환 직전에 만든 마지막 프레임도 함께 준다.

<!-- 🖼 Figure 10: 지시가 바뀐 뒤 구간을 전환 직전 프레임과 함께 채점하는 segment-aligned scoring — 직접 붙여넣기 -->

실시간 서빙을 위해 인코딩, denoising, 디코딩을 여러 GPU에 나눠 pipeline으로 돌리고, 조건이 바뀌면 segmented KV cache를 제자리에서 갱신한다. 공간 상호작용에서는 정적인 장면을 3D Gaussian splatting으로 그리고, 생성한 동적 사건 영상을 현재 시점에 합성한다. 2단계 회전 재투영으로 헤드셋은 영상 생성 속도와 별개로 화면 갱신마다 머리 움직임에 반응한다.

### 실험 결과

5개 과제, 6개 벤치마크에서 평가했다. 저자들은 기반 모델인 MiniMax-H3를 공유한 5개 벤치마크 모두에서 앞섰다고 보고한다.

- RefVIE-Bench(참조 기반 편집): 종합 4.68로 1위였다. 상용 모델 Wan 3.0(4.56), Seedance 2.5(4.53)보다 높았다.
- WorldDraft(proxy 렌더링): 종합 67.44로 10개 모델 중 1위였다. Seedance 2.5보다 2.71, Wan 3.0보다 4.08 높았다.
- SolarRenderer-Bench 일반화 split: Elo 1359.69로 1위였고, 기반 모델 MiniMax-H3는 1346.27이었다.
- OpenVE-Bench(라이브 편집): 3.66으로 오픈소스 1위, 전체 3위였다. Wan 3.0(4.22), Seedance 2.5(3.81)가 더 높았고, 기반 모델(3.62)과의 차이는 0.04다.
- Physics-IQ Verified: 39.58로 오픈소스 1위, 전체 2위였다. Seedance 2.5가 39.93으로 더 높았다.
- StreamAV-Bench Interactive: 11개 지표 중 8개에서 앞섰다. 영상 갱신 달성률은 0.714로 TaoMate-HD-preview(0.284)의 약 2.5배였다.

segment-aligned scoring의 효과는 238개 다중 턴 세션에서 쟀다.

- 고정 창 채점은 지시 실행률(CER) 0.53, 전환 지점 끊김률(SBR) 0.175였다.
- 지시별 구간 채점만 하고 전환 직전 프레임을 주지 않으면 CER은 0.60으로 올랐지만 SBR이 0.997로 거의 모든 전환에서 끊겼다.
- 전환 직전 프레임까지 주면 CER 0.68, SBR 0.006으로, 50단계 teacher forcing 기준선(0.029)보다도 끊김이 적었다.

![Figure 18](/assets/img/papers/2612.45408/fig18.svg)
*Figure 18. H200 구성별 chunk당 지연 시간과 24fps 재생 예산 (출처: 논문)*

속도는 H200 노드 두 개에서 1344×768 해상도로 쟀다. 17프레임 chunk 하나의 pipeline 시간 중앙값은 442.3ms로, 24fps 재생 예산 708.3ms 안에 들어왔다. 노드 하나에서는 663.4ms로 겨우 예산 안이었다. 클라이언트가 체감하는 지연 중앙값은 927.2ms였다.

### 한계와 열린 질문

저자들이 밝힌 한계는 다음과 같다.

- 제어 갱신이 chunk 경계에서만 적용되고, 사용자가 끼어들고 방향을 바꾸는 full-duplex 상호작용은 아직 지원하지 않는다.
- planner와 renderer를 따로 학습했으며, 함께 학습하는 것은 다음 과제다.
- 종단 지연, 해상도, 시점 일관성과 위치에 따라 바뀌는 공간 음향을 더 개선해야 한다.

리뷰어 관점에서 남는 질문도 있다.

- 실시간이라는 속도 측정은 오디오 denoising을 끈 영상 경로 기준이다. 소리까지 함께 생성할 때 예산 안에 들어오는지는 따로 보고되지 않았다.
- 대부분의 벤치마크 점수가 VLM이나 LLM 평가자 채점이고, StreamAV-Bench에서 비교 대상은 원래 프롬프트를, GWM-Elysium-v1은 에이전트가 다듬은 조건을 썼다. 일부 비교에는 planner의 효과가 섞여 있다.
- 기반 모델 대비 개선 폭은 과제마다 크게 다르다. OpenVE-Bench와 SolarRenderer에서는 차이가 작다.
- H200 노드 두 개가 필요한 구성이라, 일반 사용자 환경에서의 실시간성과는 거리가 있다.

### 마치면서

<!-- ✏️ 내 생각 -->

<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->

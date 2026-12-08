---
layout: post
title: "Seeing Motion from the Right Perspective: Improving MLLMs with Question-Aligned Relative Trajectories for 4D Understanding"
subtitle:
description: QA 맞춤형 상대 궤적을 활용하여 MLLM의 4D 동적 공간 이해 성능을 향상시키는 Quartet4D 프레임워크
tags:
  - paper-review
  - AI
  - 머신러닝
  - LLM
mathjax: true
author: Geunyeong Cho
published: true
date: 2026-12-06 11:00:46 +0900
---
논문 : [arXiv 2612.04349](https://arxiv.org/abs/2612.04349) · Woojeong Jin, Ho-Deok Jang, Inwoong Lee et al.

### 배경
비디오 관찰에서 2D 그래픽 표현은 카메라 이동과 객체 이동이 얽혀(entangled) 존재한다. 따라서 객체의 3D 위치 변화와 시간에 따른 공간적 관계 변화를 이해하는 4D 이해(4D understanding) 기술이 Multimodal Large Language Models (MLLMs) 분야에서는 중요하게 다루어진다. 최근 MLLM은 단일 이미지의 공간 관계 파악에서 다중 뷰 및 동적 환경에서의 3D 공간 추론으로 확장되고 있다. DSI-Bench, VLM4D 등 4D 이해 능력을 평가하기 위한 벤치마크가 등장하며 동적 비주얼 환경에서 **3D 궤적(3D trajectory) 정보를 MLLM의 기하학적 추론 입력으로 활용하려는 시도가 활발해지고 있다.**

### 문제 정의
기존 4D 공간 추론 연구는 질문과 관련 있는 기하학적 특성에 주목하도록 attention을 유도하거나 3D 궤적 시각화 및 텍스트 설명을 추론 근거로 전달하는 방식을 사용했다. 그러나 이러한 방법들은 주로 질문을 통해 '어떤 객체를 추적할 것인가'만을 선택하며 궤적 자체는 '고정된 세계 좌표계'(world coordinate system) 기반으로 제공하는 한계가 있다. 동일한 3D 움직임이라도 질문이 요구하는 perspective, 즉 기준 위치(reference position)와 기준 방향(reference orientation)에 따라 이동 방향과 속도 해석이 달라진다. 세계 좌표계 궤적 $$\mathbf{p}_t$$와 질문에서 지정한 기준 원점 및 방향 정보($$\mathbf{o}_t, \mathbf{R}_t$$)를 단순히 별도 입력으로 제공하더라도(World + origin + R) MLLM이 이를 직접 조합하여 질문 관점의 움직임으로 변환하고 추론하는 데는 실패한다. BEDLAM2-Val 평가 결과 비궤적 SFT 기준 77.3% 대비 World Trajectory는 78.3%, World + origin + R은 77.9%에 불과하여 세계 좌표계 궤적 제공만으로는 제한적인 성능 향상만 얻을 수 있음을 확인했다.

### 핵심 아이디어
질문이 요구하는 관점을 궤적 표현 자체에 직접 내재화하여 MLLM이 별도의 좌표 변환 부담 없이 모션 증거를 쉽게 소화할 수 있도록 만드는 것이다. 마치 무인 자동차에 카메라 원본 영상과 외래 좌표 값만 건네주고 스스로 조향 방향을 계산하게 하는 대신 운전자 시점에서 정리된 상대 이동 좌표계 지도를 바로 제공하여 바로 운전 경로를 파악하게 하는 것과 같다. Quartet4D는 **질문을 바탕으로 추적 대상과 기준 위치 및 방향을 접지(grounding)한 후 전환된 질문 맞춤형 상대 궤적(question-aligned relative trajectory)을 생성**하여 QA 모델의 입력으로 통합한다.

![Figure 3](/assets/img/papers/2612.04349/fig3.svg)
*Figure 3. 동일 3D 궤적이라도 질문 관점에 맞춘 상대 궤적으로 표현할 때 4D QA 성능이 대폭 상승함을 보여주는 동기 부여 실험 결과. (출처: 논문)*

### 방법
Quartet4D 파이프라인은 

1. 관점 접지(Perspective Grounding)
2. 상대 궤적 구축(Relative Trajectory Construction)
3. 궤적 지도 QA(Trajectory-guided QA)

의 3단계로 구성된다.

![Figure 4](/assets/img/papers/2612.04349/fig4.png)
*Figure 4. 관점 접지, 질문 맞춤 상대 궤적 생성, 궤적 지도 QA MLLM으로 구성된 Quartet4D 전체 파이프라인 구조. (출처: 논문)*

1. 질문 맞춤 관점 접지 (Question-aligned Perspective Grounding)
질문과 비디오 프레임 입력으로부터 대상(TARGET), 기준 위치(ORIGIN), 기준 방향(ORIENTATION) 및 이들의 동적/정적 모드(Dynamic/Static)와 기준 타임스텝(ORIGIN_T, ORIENTATION_T)을 구조화된 텍스트 필드로 자기회귀 생성한다.
구조화 텍스트 내 `<SEG>` 토큰을 기반으로 SAM2 기반 마스크 데코더를 통해 타겟 및 기준 객체의 마스크 시퀀스를 예측한다.
각 타임스텝 $$t$$에 대해 2프레임 패치 특징을 참조하는 회전 데코더(Rotation Decoder)를 적용하여 현재 카메라 좌표계 기준의 6D 회전 표현을 예측하고 이를 직교화하여 기준 방향 회전 행렬 $$\mathbf{R}_t \in SO(3)$$를 복원한다.

2. 상대 궤적 구축 (Relative Trajectory Construction)
비디오 기하 모델 D4RT를 사용해 마스크 내부 3D 포인트 트랙을 추출하여 타깃의 세계 좌표 위치 $$\mathbf{p}_t \in \mathbb{R}^3$$ 및 기준 위치 $$\mathbf{o}_t \in \mathbb{R}^3$$를 구한다.
기준 위치 $$\mathbf{o}_t$$는 모드에 따라 다음과 같이 결정된다.

$$ o_t = \begin{cases} r_t & \text{Dynamic} \\ r_{t_{\text{org} } } & \text{Static} \end{cases} $$

- $$o_t$$: $$t$$ 시점의 세계 좌표계 기준 원점 위치 Vector
- $$r_t$$: $$t$$ 시점의 선택된 기준 위치 Vector
- $$t_{\text{org} }$$: 정적 기준 위치의 앵커 타임스텝

카메라 좌표계에서 세계 좌표계로 변환하는 회전 행렬 $$\mathbf{F}_t$$를 적용하여 질문 맞춤형 기준 기저 $$\mathbf{C}_t \in SO(3)$$를 다음과 같이 설정한다.

$$ C_t = \begin{cases} F_t R_t & \text{Dynamic} \\ F_{t_{\text{ori} } } R_{t_{\text{ori} } } & \text{Static} \end{cases} $$

- $$C_t$$: 질문 맞춤 기준 방향 행렬
- $$F_t$$: $$t$$ 시점의 카메라-세계 좌표계 변환 행렬
- $$R_t$$: $$t$$ 시점의 예측된 카메라 좌표계 기준 회전 행렬
- $$t_{\text{ori} }$$: 정적 기준 방향의 앵커 타임스텝

최종 질문 맞춤형 상대 위치 $$\mathbf{x}_t \in \mathbb{R}^3$$는 아래 수식으로 좌표 변환된다.

$$ x_t = C_t^\top (p_t - o_t) $$

- $$x_t$$: 질문 맞춤 기준 좌표계에서의 상대 위치 Vector
- $$C_t$$: 질문 맞춤 기준 방향 행렬
- $$p_t$$: 세계 좌표계 기준 타깃 위치 Vector
- $$o_t$$: 세계 좌표계 기준 원점 위치 Vector

각 프레임별로 16차원 궤적 특징 벡터 $$\mathbf{f}_t \in \mathbb{R}^{16}$$를 구성함. 특징 벡터는 상대 위치($$\mathbf{x}_t$$, 3차원), 인접 프레임 간 변위($$\mathbf{x}_t - \mathbf{x}_{t-1}$$, 3차원), 첫 유효 위치 대비 변위($$\mathbf{x}_t - \mathbf{x}_{t_0}$$, 3차원), 이미지 평면 좌표(2차원), 정규화된 시간 정보(2차원), 유효성 지표(3차원)로 이루어진다.

3. 궤적 지도 질문 답변 (Trajectory-guided Question Answering)
공유 MLP $$\phi: \mathbb{R}^{16} \to \mathbb{R}^d$$를 사용해 궤적 토큰 $$\mathbf{z}_t$$를 생성한다.

$$ z_t = v_t \phi(f_t) $$

- $$z_t$$: $$t$$ 시점의 궤적 임베딩 토큰 ($$d$$차원)
- $$v_t \in \{0, 1\}$$: $$t$$ 시점 궤적의 유효성 플래그
- $$f_t$$: $$t$$ 시점의 16차원 궤적 특징 벡터
- $$\phi$$: 16차원을 $$d$$차원으로 변환하는 MLP 레이어

Trajectory-QA MLLM은 비디오 토큰, 궤적 토큰 $$\mathbf{z}_t$$, 질문 및 선택지 임베딩 $$\mathbf{X}$$를 함께 입력받아 답안 $$a = (a_1, \dots, a_L)$$를 생성하도록 음의 로그 우도 손실 $$\mathcal{L}_{\text{QA} }$$로 학습된다.

$$ \mathcal{L}_{\text{QA} } = -\sum_{i=1}^L \log p_\theta(a_i \mid \mathbf{X}, a_{<i}) $$

- $$\mathcal{L}_{\text{QA} }$$: QA 모듈 학습을 위한 Next-token 예측 손실
- $$\mathbf{X}$$: 비디오, 궤적 토큰, 질문 및 선택지가 결합된 입력 임베딩
- $$a_{<i}$$: 이전 시점까지 생성된 답안 토큰 시퀀스
- $$\theta$$: QA MLLM의 학습 대상 파라미터

4. 학습 손실 함수
접지 모듈은 손실 함수 $$\mathcal{L}_{\text{ground} }$$로 공동 학습된다.

$$ \mathcal{L}_{\text{ground} } = \mathcal{L}_{\text{role} } + \mathcal{L}_{\text{mask} } + \mathcal{L}_{\text{rot} } + \lambda \mathcal{L}_{\text{temp} } $$

- $$\mathcal{L}_{\text{role} }$$: 구조화 필드 토큰 교차 엔트로피 손실
- $$\mathcal{L}_{\text{mask} }$$: 이진 교차 엔트로피 및 Dice 손실의 조합
- $$\mathcal{L}_{\text{rot} }$$: 회전 행렬 원소별 제곱 오차 손실
- $$\mathcal{L}_{\text{temp} }$$: 인접 프레임 간 상대 회전 오차 손실 (가중치 $$\lambda = 0.25$$)

### 실험 결과
실험은 DSI-Bench와 VLM4D 외부 벤치마크 및 자체 검증 데이터셋인 Quartet4D-Val(1,750개 질문, 7개 범주 각 250개)에서 진행된다. 아래는 벤치마크 평가결과의 요약이다.

DSI-Bench 및 VLM4D 벤치마크 평가:
- Quartet4D (Qwen3.5-9B 기반) 모델은 DSI-S에서 63.3%, DSI-G에서 51.9%의 정확도를 기록하여 기존 전문 4D 모델인 GSM(49.0% / 27.1%), GeoSR-4D(43.2% / 18.2%)를 크게 앞섬.
- 상용 모델인 Gemini-2.5-Pro(46.9% / 27.1%), GPT-5(40.1% / 21.9%)보다 뛰어난 성능을 보이며, GPT-5.6-Sol(58.8% / 42.2%) 대비 DSI-S 및 DSI-G 전체에서 우월한 성적을 거둠.
- VLM4D 전체 성능에서도 Quartet4D (Qwen3.5-9B)가 65.9%를 달성하여 GSM(63.5%), GeoSR-4D(59.5%)를 상회함.

Quartet4D-Val 소스 데이터셋 평가:
Qwen3.5-4B 및 Qwen3.5-9B 백본 기반으로 비교 모델들과 매칭된 학습 조건에서의 평가 결과:
- Qwen3.5-4B 백본: Quartet4D (64.5%) > GSM (58.8%) > SFT Baseline (54.7%) > GeoSR-4D (53.7%) > Zero-shot (43.5%).
- Qwen3.5-9B 백본: Quartet4D (68.6%) > GSM (64.1%) > SFT Baseline (60.9%) > GeoSR-4D (59.0%) > Zero-shot (50.4%).

질문 관점 변환 유무 소거 연구 (DSI-S 기준):
- Qwen3.5-9B 모델 기준, SFT Baseline (48.2%), World Trajectory (49.0%), Zero Geometry (47.1%) 대비 Quartet4D (63.3%)로 월등한 상승폭을 보임.
- 궤적 정보를 제거한 Zero Geometry 대비 성능 향상은 Quartet4D가 궤적 모션 증거를 실제로 학습하여 활용하고 있음을 증명함.

![Figure 7](/assets/img/papers/2612.04349/fig7.png)
*Figure 7. 질문 맞춤 상대 궤적을 사용하여 이동 방향을 정밀하게 파악하는 정성적 비교 결과. (출처: 논문)*

### 한계와 열린 질문
논문이 스스로 밝힌 한계:
1. 소형 객체의 방향 오인: 화면 내 차지하는 화소 수가 매우 적은 원거리 객체의 경우, 객체의 전면과 후면을 구별하기 어려워 기준 좌표계 방향이 180도 뒤집히는 오류가 발생한다.
2. 3D 트래킹 유실: 비디오 기하 모델(D4RT)이 화면 끝단이나 일부 프레임에서 3D 궤적 추적에 실패할 경우, 해당 이후 프레임의 상대 궤적 정보를 모델에 전달하지 못해 추론 오류로 이어진다.

추가적인 의문:
1. 접지 모듈과 QA MLLM 간의 분리된 2단계 구조로 인한 error propagation 문제
	   접지 모듈의 회전/마스크 예측 실패가 궤적 생성 단계 전체의 오차로 이어지는데 이걸 엔드투엔드(End-to-End) 형태로 미분 가능하게 연동할 수 있는 방법에 대한 고민이 필요할듯 하다.
	   
2. 복잡한 다중 객체 동적 상호작용 환경으로의 확장성
	   현재 단일 타깃과 단일 기준 위치/방향 위주의 궤적 구성에서 3개 이상의 다중 객체가 복합적으로 이동하고 상호작용하는 복잡한 장면에서의 확장성 평가가 추가적으로 요구된다.
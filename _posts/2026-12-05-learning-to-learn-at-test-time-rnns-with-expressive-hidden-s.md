---
layout: post
title: "Learning to (Learn at Test Time): RNNs with Expressive Hidden States"
subtitle:
description: RNN 은닉 상태를 모델로 두고 테스트 시점에 자가지도 학습으로 갱신하는 TTT 계층을 제안한 논문 리뷰
tags:
  - paper-review
  - LLM
  - 머신러닝
  - AI
mathjax: true
author: Geunyeong Cho
published: true
date: 2026-12-05 12:54:40 +0900
---
논문 : [arXiv 2407.04620](https://arxiv.org/abs/2407.04620) · Yu Sun, Xinhao Li, Karan Dalal et al.

### 배경

자연어 처리와 대규모 언어 모델 분야에서 Self-attention 기반 Transformer는 긴 문맥(long context) 처리에서 우수한 성능을 보여주며 사실상의 표준 아키텍처로 자리 잡았다. 그러나 Self-attention은 시퀀스 길이 $$t$$에 대해 시간 및 메모리 복잡도가 $$O(t^2)$$로 증가하는 구조적 문제를 안고 있다. 반면 전통적인 RNN 계열과 최근 제안된 선형 순환 모델(RWKV, Mamba 등)은 선형적인 시간 복잡도 $$O(t)$$와 일정한 추론 상태 크기를 유지하여 긴 문맥 처리에 유리하다는 이론적 장점을 제공한다.

그러나 순환 신경망은 이전 문맥 전체를 고정된 크기의 은닉 상태(hidden state)에 압축해 담아야 한다. 이로 인해 문맥이 수천에서 수만 토큰 이상으로 길어질 때 정보 손실이 발생하며, 문맥 길이에 따른 언어 모델링 성능 향상이 한계에 부딪히는 문제가 지속적으로 제기되어 왔다.

### 문제 정의

Kaplan et al. (2020)의 스케일링 법칙 연구에서 이미 지적되었듯, 전통적인 RNN인 LSTM은 모델 규모 확장과 긴 문맥 활용에서 Transformer에 미치지 못했다. 최근 등장한 Mamba와 같은 현대적 선형 RNN은 계산량(FLOPs) 대비 스케일링에서 큰 진전을 이루었으나, 긴 문맥의 토큰 활용 면에서는 여전히 근본적인 한계를 드러낸다.

정상적인 시퀀스 모델이라면 문맥이 길어질수록 뒤에 위치한 토큰을 예측할 때 조건부 정보가 많아져 평균 Perplexity가 감소해야 한다. Transformer는 32k 문맥 길이 전반에 걸쳐 토큰 인덱스별 평균 Perplexity가 지속적으로 감소한다. 반면 Mamba는 16k 컨텍스트 이후 Perplexity 개선이 정체(plateau)된다. RNN 계열이 갖는 $$O(t)$$ 점근적 이점은 하드웨어 특성상 8k 이상의 긴 문맥에서 비로소 발휘되는데, 바로 그 지점에서 기존 RNN의 은닉 상태 압축 휴리스틱이 한계에 직면한다는 모순이 존재한다.

### 핵심 아이디어

대규모 사전학습에서 자가지도 학습이 방대한 데이터셋의 의미적 관계를 모델 가중치에 압축해 넣는 원리를 시퀀스 레벨의 은닉 상태 압축 휴리스틱으로 전환한다. 마치 긴 책의 내용을 좁은 요약 노트에 억지로 받아적는 대신, 들어오는 문장을 온라인 데이터 삼아 실시간으로 소형 검색 엔진 모델을 학습시키고 그 모델 자체를 은닉 상태로 유지하는 방식이다.

### 방법

시퀀스 모델링 계층의 은닉 상태 $$s_t$$ 자체를 가중치 $$W_t$$를 갖는 머신러닝 모델 $$f$$로 정의하고, 상태 전이 규칙을 자가지도 손실 함수 $$\ell$$에 대한 경사하강법(Gradient Descent) 스텝으로 구성한다. 테스트 시퀀스를 처리하는 중에도 가중치 $$W$$가 계속 학습되므로 이를 Test-Time Training (TTT) 계층이라 칭한다.

기본 수식 체계는 다음과 같다. 입력 토큰 $$x_t$$에 대해 은닉 상태 가중치 $$W_t$$를 업데이트하고 출력 $$z_t$$를 도출한다.

$$ W_t = W_{t-1} - \eta \nabla \ell(W_{t-1}; x_t) $$

- $$W_t$$: $$t$$ 시점 모델 $$f$$의 내부 가중치(은닉 상태)
- $$\eta$$: 이너 루프(inner loop) 학습률
- $$\ell$$: 자가지도 학습 손실 함수
- $$x_t$$: $$t$$ 시점 입력 토큰 벡터

자가지도 학습 태스크는 다중 뷰 재구성(multi-view reconstruction)으로 설계된다. 입력 벡터 $$x_t$$로부터 학습 뷰 $$\theta_K x_t$$, 레이블 뷰 $$\theta_V x_t$$, 테스트 뷰 $$\theta_Q x_t$$를 선형 투영으로 생성한다.

$$ \ell(W; x_t) = \Vert f(\theta_K x_t; W) - \theta_V x_t \Vert^2 $$

- $$\theta_K$$: 학습 뷰를 위한 외부 투영 행렬
- $$\theta_V$$: 레이블 뷰를 위한 외부 투영 행렬
- $$W$$: 내부 모델 파라미터

최종 출력 토큰은 업데이트된 모델에 테스트 뷰를 통과시켜 생성한다.

$$ z_t = f(\theta_Q x_t; W_t) $$

- $$z_t$$: $$t$$ 시점 출력 벡터
- $$\theta_Q$$: 테스트 뷰를 위한 외부 투영 행렬

![Figure 1](/assets/img/papers/2407.04620/fig1.svg)
*Figure 1. 은닉 상태 자체를 머신러닝 모델로 두고 테스트 타임 학습(TTT)으로 갱신하는 기본 구조도. (출처: 논문)*

전체 네트워크 최적화는 외부 루프(outer loop)와 내부 루프(inner loop)의 이중 최적화 구조를 취한다. 외부 루프는 차기 토큰 예측 손실을 최소화하도록 투영 행렬 $$\theta_K, \theta_Q, \theta_V$$, 초기 가중치 $$\theta_{init} = W_0$$, 학습률 투영 벡터 $$\theta_{lr}$$, 나머지 네트워크 가중치 $$\theta_{rest}$$를 갱신한다. $$\nabla \ell$$을 통과하는 역전파는 메타러닝에서 사용하는 경사의 경사(gradient of gradient) 계산으로 수행된다.

내부 모델 $$f$$의 구조에 따라 두 가지 모델을 제안한다.
1. TTT-Linear: $$f(x) = x + \text{LN}(W x)$$
2. TTT-MLP: $$f(x) = x + \text{LN}(f_{\text{MLP} }(x))$$, 여기서 $$f_{\text{MLP} }$$는 입력 차원의 4배 은닉 차원과 GELU 활성화를 갖는 2계층 MLP이다.

온라인 경사하강법은 순차 의존성으로 인해 병렬화가 불가능하다. 이를 해결하기 위해 TTT 미니배치 크기 $$b$$를 도입하여 미니배치 단위로 경사를 병렬화한다. $$b=16$$을 기본값으로 사용한다. $$\mod(t, b)$$ 연산을 통해 미니배치 시작 지점의 가중치를 기준으로 경사를 동시에 계산한 뒤 누적합(cumsum)으로 $$\sum G_s$$를 반영한다.

![Figure 6](/assets/img/papers/2407.04620/fig6.svg)
*Figure 6. 미니배치 TTT에서 병렬 기울기 계산을 가능하게 하는 연산 그래프. (출처: 논문)*

미니배치 내 개별 외적 행렬 $$G_t$$를 메모리에 구체화(materialize)하지 않기 위해 듀얼 폼(dual form)을 유도한다. 미니배치 입력 행렬을 $$X = [x_1, \dots, x_b]$$라 할 때, 미니배치 끝의 가중치 $$W_b$$와 출력 행렬 $$Z = [z_1, \dots, z_b]$$를 행렬 곱셈(matmul)과 인과 마스크(mask) 연산으로 치환한다.

$$ W_b = W_0 - 2\eta(W_0 X - X)X^T $$

$$ Z = W_0 X - 2\eta \Delta, \quad \Delta = (W_0 X - X)\text{mask}(X^T X) $$

- $$X$$: 미니배치 입력 토큰들을 쌓은 행렬
- $$\Delta$$: 내부 경사 단계들의 출력을 누적하는 행렬
- $$\text{mask}$$: 대각선 위 요소를 0으로 채우는 하삼각 인과 마스크

원시 폼(primal form)의 시간 복잡도가 $$O(b \times d^2)$$인 반면, 듀얼 폼은 $$W_b$$ 계산에 $$O(b \times d^2)$$, $$z_1, \dots, z_b$$ 계산에 $$O(b^2 \times d)$$를 소모한다. $$d$$가 수백이고 $$b=16$$인 환경에서 듀얼 폼은 하드웨어 TensorCore 활용도를 극대화하여 TPU 기준 5배 이상의 학습 가속을 달성한다.

이론적 분석에서 논문은 TTT-Linear에 배치 경사하강법($$b=T$$, $$\eta=1/2$$, $$W_0=0$$)을 적용하면 Katharopoulos et al. (2020)의 Linear Attention과 정확히 일치함을 증명한다(Theorem 1). 또한 비모수 학습자(nonparametric learner)인 Nadaraya-Watson 커널 회귀 추정기로 TTT 계층을 인스턴스화하면 표준 Self-attention과 일치함을 입증한다(Theorem 2).

### 실험 결과

모델 규모는 125M, 350M, 760M, 1.3B로 구성하고 Mamba(130M, 370M, 790M, 1.4B) 및 Llama 구조 기반 Transformer baseline과 비교했다. 학습 데이터셋은 The Pile(2k, 8k)과 긴 문맥 평가를 위한 Books3(1k ~ 32k)를 사용했다. 토크나이저는 Llama tokenizer로 통일했다.

Linear Attention에서 TTT-Linear로 발전하는 구성 요소별 Perplexity 개선 효과(125M 모델, Pile 2k)는 다음과 같다.

| Configuration | Ppl. | Diff. |
| --- | --- | --- |
| Linear attention [44] | 15.91 | - |
| Linear attn. improved | 15.23 | -0.68 |
| TTT equivalence | 15.23 | 0 |
| + learnable $$W_0$$ | 15.27 | +0.04 |
| + LN and residual in $$f$$ | 14.05 | -1.22 |
| + mini-batch TTT ($$b=16$$) | 12.35 | -1.70 |
| + learnable $$\eta$$ | 11.99 | -0.36 |
| + Mamba backbone | 11.09 | -0.90 |

배치 크기를 $$b=2048$$에서 $$b=16$$으로 전환한 미니배치 TTT가 -1.70으로 가장 큰 폭의 개선을 이끌어냈고, 내부 모델에 LayerNorm과 잔차 연결을 추가한 구조가 -1.22의 개선을 제공했다.

![Figure 2](/assets/img/papers/2407.04620/fig2.svg)
*Figure 2. Mamba 및 Transformer와의 8k/32k 컨텍스트 확장 시 FLOPs 대비 Perplexity 비교. (출처: 논문)*

Pile 2k 환경에서 TTT-Linear, Mamba, Transformer는 유사한 성능 곡선을 형성한다. 그러나 문맥 길이가 8k로 늘어나면 TTT-Linear와 TTT-MLP는 Mamba 대비 눈에 띄게 우수한 Perplexity를 기록한다.

Books3 32k 문맥 평가에서 Mamba는 16k 이후 토큰 인덱스별 Perplexity가 정체되지만, TTT-Linear와 TTT-MLP는 Transformer(TF finetune)와 유사하게 32k 토큰 끝까지 Perplexity를 지속적으로 낮춘다. FLOPs를 일치시킨 설정에서 TTT-MLP는 단기 문맥에서는 파라미터 연산 오버헤드로 인해 TTT-Linear보다 불리하지만, 16k 이상의 긴 문맥에서는 더 높은 표현력으로 가장 우수한 Perplexity를 달성한다.

추론 속도의 경우 A100 GPU 측정 결과, Transformer는 시퀀스 길이에 따라 토큰당 지연 시간(prefill 및 decode)이 선형 증가하는 반면, TTT-Linear와 TTT-MLP, Mamba는 일정한 지연 시간을 유지한다.

### 한계와 열린 질문

저자들이 명시한 한계는 다음과 같다.
- TTT-MLP의 실제 벽시계 시간(wall-clock time) 오버헤드: FLOPs 효율성에도 불구하고 MLP 구조의 메모리 I/O 복잡성으로 인해 하드웨어 실행 속도가 TTT-Linear 대비 느리다.
- 백본 의존성: 현재 가장 우수한 성능을 내기 위해 Mamba 백본의 시간적 합성곱(temporal convolution)에 여전히 의존하고 있으며, 순수 Transformer 백본에서는 성능 격차가 존재한다.
- 최적화 커널 부재: GPU용 고성능 융합 훈련 커널(training fused kernel)이 작성되지 않아 GPU 환경 대규모 훈련 검증이 완전하지 않다.

엔지니어 관점의 의문과 검증 과제는 다음과 같다.
- 메타 경사 계산 비용의 확장성: 외부 루프 역전파 시 2차 경사 연산이 요구되는데, 7B 이상의 파라미터 스케일에서 메모리 체크포인팅 및 훈련 안정성이 유지될지 검증이 필요하다.
- 단일 GPU 디코딩 처리량: 생성 단계(decode)에서 primal form을 사용할 때 매 스텝마다 가중치 $$W_t$$를 순차 갱신해야 하므로, 배치 서빙 환경에서 KV 캐시 방식의 vLLM 대비 실제 Throughput 경쟁력이 어느 정도인지 명확한 비교 데이터가 부족하다.
- 다중 뷰 투영의 최적 구조: 선형 투영($$\theta_K, \theta_V, \theta_Q$$) 외에 더 복잡한 자가지도 손실 함수를 설계했을 때의 이점 대비 계산 비용 트레이드오프가 미개척 영역으로 남아 있다.

### 마치면서

<!-- ✏️ 내 생각 -->

<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->

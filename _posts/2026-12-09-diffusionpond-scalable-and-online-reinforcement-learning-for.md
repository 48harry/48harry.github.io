---
layout: post
title: "DiffusionPOND: Scalable and Online Reinforcement Learning for Few-step Diffusion Models"
subtitle:
description: 분포 매칭 기반의 교사 없는 소수 스텝 확산 모델 온라인 강화학습 프레임워크
tags:
  - paper-review
  - AI
  - 머신러닝
  - 성능
mathjax: true
author: Geunyeong Cho
published: false
date: 2026-12-09 10:36:50 +0900
---
논문 : [arXiv 2612.03900](https://arxiv.org/abs/2612.03900) · Zhenglin Cheng, Peng Sun, Jun Xie et al.

### 배경

Diffusion Models 및 Flow Matching Models의 Alignment를 위해 인간 선호도나 특정 품질 점수를 최대화하는 강화학습이 활발히 연구되고 있다. **기존 다단계 확산 모델을 위한 RL 방식**(DDPO, Flow-GRPO, DiffusionNFT 등)**은 롤아웃 시 수십 단계의 디노이징 경로를 반복적으로 거쳐야 하므로 샘플링 비용이 극도로 높다.** 이를 해결하기 위해 강화학습을 거친 다단계 모델을 소수 스텝 생성기로 사후 증류(Distillation)하는 파이프라인을 적용하면 증류 과정의 손실 압축으로 인해 RL로 달성한 보상 향상 폭이 크게 퇴색되는 reward degradation 문제가 발생한다. 따라서 **롤아웃 비용을 줄이고 증류로 인한 보상 손실을 원천 차단하기 위해 Few-step 생성기에 직접 강화학습을 수행하는 기법이 필수적인 과제로 대두**되었다.

### 문제 정의

기존 few-step RL 기법들은 증류된 생성기의 특수성을 온전히 다루지 못하며 다음과 같은 세 가지 구조적 제약이나 결합에 의존해 왔다.

1. Pretrained Teacher 모델 의존성
DMDR, TDM-R1, RTDMD, DIDR 등은 학생 생성기가 붕괴하지 않도록 교사 점수(Teacher score)를 규제항이나 타겟으로 활용한다. 이로인해 추가적인 대형 교사 모델 연산 부담을 초래하며 **교사 역량의 상한에 갇히게 만든다**.

2. 보상 기울기 직접 역전파 또는 대리 보상(Proxy reward) 학습 의존성
ReFL처럼 보상 모델을 미분하여 디노이징 단계를 통과시키는 방식은 블랙박스 보상 모델에 적용할 수 없으며 LaSRO나 TDM-R1처럼 잠재 공간의 대리 보상 네트워크를 별도로 학습시키는 것은 최적화 복잡도를 크게 증가시킨다.

3. 정책 우도(Policy likelihood) 및 밀도 비율(Density ratio) 추정 의존성
RLCM, PSO, FestDPO 등은 전이 확률 밀도를 가정하는 반면 소수 스텝 생성기는 연속적인 순간 속도장(Instantaneous velocity field) 대신 **거시적 점프(Multi-step jump)를 매개변수화하므로 ODE-to-SDE 변환이나 전이 밀도 계산이 불안정**해진다. 다단계 RL 목적식을 증류 모델에 바로 적용할 경우 DMD(Distribution Matching Distillation) 등으로 증류된 모델의 매핑이 붕괴하는 문제가 발생한다.

### 핵심 아이디어

논문은 강화학습을 사전학습된 외부 교사에 매달리는 대신 **정책 자체의 보상 기반 롤아웃으로부터 형성되는 고보상 타겟으로 정책 분포를 직접 이동시키는 분포 수송(Distribution Transport) 문제로 재정의**한다. 마치 당근을 든 낚싯대를 쫓아가는 돼지처럼 외부 안내자 없이 스스로 생성한 표본 중 더 우수한 표본의 분포를 향해 정책을 점진적으로 끌어당기고, 열등한 표본의 분포에서는 밀어내는 방식이다. 이를 위해 지수 이동 평균(EMA) 참조 정책의 롤아웃을 블랙박스 보상으로 정렬하여 양음분포를 구축하고, 온라인 정책과 음성 표본의 혼합 분포를 양성 타겟 분포로 매칭하는 단일 목적식 DiffusionPOND(Positive-Negative Distribution Matching)를 제안한다.

### 방법

**DiffusionPOND**는 외부 교사 모델, 보상 모델의 미분 경로, 복잡한 전이 확률 우도 계산 없이 **오직 블랙박스 스칼라 보상과 점수 크리틱(Score Critic)만을 활용**한다.

전체 최적화 흐름은 크게 롤아웃 및 분포 구성, 크리틱 학습, 생성기 업데이트의 3단계로 구성된다.

![Figure 2](/assets/img/papers/2612.03900/fig2.svg)
*Figure 2. 블랙박스 보상으로 정렬된 롤아웃을 통해 양성과 음성 분포를 구성하고 온라인-음성 혼합 분포를 양성 목표로 수송하는 DiffusionPOND의 구조 개요 (출처: 논문)*

조건 $$c$$에 대해 EMA 참조 생성기 $$G_{\bar{\theta} }$$로부터 $$N$$개의 후보 $$x_0^{1:N} \sim \pi_{\bar{\theta} }$$를 생성하고 블랙박스 보상 $$r(x_0^i, c)$$로 평가한다. 이들을 순위화하여 상위 표본들로 양성 분포 $$\pi^+$$를, 하위 표본들로 음성 분포 $$\pi^-$$를 구성한다. 온라인 생성기 $$G_\theta$$가 생성하는 정책을 $$\pi_\theta$$라 할 때, 음성 혼합 가중치 $$\rho \in [0, 1)$$를 도입하여 혼합 분포 $$\pi_{\text{mix} } = (1 - \rho)\pi_\theta + \rho \pi^-$$를 정의한다.

분포 매칭을 위해 두 개의 보조 속도 크리틱 $$v_{\phi_+}$$와 $$v_{\phi_{\text{mix} } }$$를 학습한다. 임의의 깨끗한 표본 $$x_0$$와 노이즈 $$z' \sim \mathcal{N}(0, \mathbf{I})$$, $$t \sim \mathcal{U}(0, 1)$$에 대해 $$x_t = (1 - t)x_0 + t z'$$를 구성할 때, 크리틱 손실은 다음과 같다.

$$\mathcal{L}_{\text{aux} }(\phi; \pi) = \mathbb{E}_{x_0 \sim \pi, t, z'} \left[ \Vert v_\phi(x_t, t) - (z' - x_0) \Vert_2^2 \right]$$

- $$\phi$$: 크리틱 파라미터
- $$\pi$$: 학습 표본이 추출되는 분포
- $$x_t$$: 시점 $$t$$에서의 선형 보간된 노이즈 상태
- $$z'$$: 전방 노이징에 사용된 표준 정규 잡음
- $$x_0$$: 모델 또는 데이터로부터 생성된 원본 표본

양성 크리틱은 $$\mathcal{L}_{\text{aux} }^+(\phi_+) = \mathcal{L}_{\text{aux} }(\phi_+; \pi^+)$$로 학습되고, 혼합 크리틱은 $$\mathcal{L}_{\text{aux} }^{\text{mix} }(\phi_{\text{mix} }) = (1 - \rho)\mathcal{L}_{\text{aux} }(\phi_{\text{mix} }; \pi_\theta) + \rho \mathcal{L}_{\text{aux} }(\phi_{\text{mix} }; \pi^-)$$로 학습되어 각각 $$s_{+, t} = \nabla_{x_t} \log \pi_t^+$$와 $$s_{\text{mix}, t} = \nabla_{x_t} \log \pi_{\text{mix}, t}$$를 추정한다.

생성기 업데이트는 혼합 분포 $$\pi_{\text{mix}, t}$$와 타겟 양성 분포 $$\pi_t^+$$ 사이의 역방향 KL 발산을 최소화하는 목적식으로 공식화된다.

$$\mathcal{L}_\rho(\theta) = \mathbb{E}_t \left[ \frac{\lambda(t)}{1 - \rho} D_{\text{KL} }(\pi_{\text{mix}, t} \parallel \pi_t^+) \right]$$

- $$\theta$$: 학습 대상인 생성기 파라미터
- $$\rho$$: 혼합 분포 내 음성 표본의 비율 파라미터
- $$\lambda(t)$$: 시간별 가중치 함수
- $$\pi_{\text{mix}, t}$$: 시점 $$t$$에서의 노이즈가 부가된 혼합 분포
- $$\pi_t^+$$: 시점 $$t$$에서의 노이즈가 부가된 양성 타겟 분포

이 목적식의 생성기 파라미터 $$\theta$$에 대한 기울기는 다음과 같이 정리된다.

$$\nabla_\theta \mathcal{L}_\rho = \mathbb{E} \left[ \lambda(t) \left( \frac{\partial x_t}{\partial \theta} \right)^{\top} (s_{\text{mix}, t} - s_{+, t}) \right]$$

- $$\frac{\partial x_t}{\partial \theta}$$: 생성된 표본에 대한 생성기 파라미터의 자코비안
- $$s_{\text{mix}, t}$$: 혼합 분포의 점수 함수 추정치
- $$s_{+, t}$$: 양성 분포의 점수 함수 추정치

국소 음성 기여율 $$\omega_t = \rho \pi_t^-(x_t) / \pi_{\text{mix}, t}(x_t)$$를 정의하면 출력 공간의 하강 방향 $$s_{+, t} - s_{\text{mix}, t}$$는 다음과 같이 정확히 분해된다.

$$s_{+, t} - s_{\text{mix}, t} = (1 - \omega_t)(s_{+, t} - s_{\theta, t}) + \omega_t(s_{+, t} - s_{-, t})$$

- $$\omega_t$$: 상태 $$x_t$$에서의 국소 음성 밀도 비율 가중치
- $$(s_{+, t} - s_{\theta, t})$$: 온라인 분포를 양성 목표로 유인하는 온라인-양성 유인항
- $$(s_{+, t} - s_{-, t})$$: 음성 표본의 영향권을 벗어나 양성으로 밀어내는 양성-음성 대조항

실제 구현에서는 DMD 정규화 대리 손실(Surrogate Loss)을 도입하여 안정성을 확보한다. 변위 벡터 $$d = t [v_{\phi_{\text{mix} } }(x_t, t) - v_{\phi_+}(x_t, t)]$$를 정규화하여 $$d_{\text{norm} } = d / (\text{mean}\lvert x_0 - x_t + t v_{\phi_+}(x_t, t) \rvert + \eta)$$를 구하고, $$\mathcal{L}_G(\theta) = \mathbb{E} [ \Vert x_0 - \text{sg}(x_0 + d_{\text{norm} }) \Vert_2^2 ]$$을 역전파한다. 크리틱과 생성기는 4:1 업데이트 비율을 유지하며, 참조 정책은 매 스텝 $$\bar{\theta} \leftarrow \beta \bar{\theta} + (1 - \beta)\theta$$로 지수 갱신된다. 롤아웃 시 전체 단계를 다시 풀지 않고 무작위 이산 스텝 $$t_j$$에서 노이징하는 random-step replay를 채택하여 데이터 효율성을 극대화한다.

### 실험 결과

SD3.5-M-Turbo 기반 4-step 텍스트-투-이미지(T2I) 실험 결과는 다음과 같다. **DiffusionPOND는 7개 지표 중 6개에서 소수 스텝 베이스라인을 능가**하였다.

| Method              |  NFE  | GenEval↑  |   OCR↑    | PickScore↑ | CLIP Score↑ | HPSv2.1↑  | Aesthetic↑ | ImageReward↑ |
| :------------------ | :---: | :-------: | :-------: | :--------: | :---------: | :-------: | :--------: | :----------: |
| SD3.5-M (Base)      | 40×2  |   0.683   |   0.534   |   22.773   |   29.272    |   0.288   |   5.265    |    0.989     |
| + Flow-GRPO         |  40   |   0.791   |   0.959   |   23.774   |   30.463    |   0.336   |   5.918    |    1.422     |
| + DiffusionNFT      |  40   |   0.913   |   0.953   |   22.618   |   30.829    |   0.271   |   4.932    |    1.078     |
| + DiffusionART      |  40   |   0.684   |   0.942   |   22.508   |   31.082    |   0.311   |   4.748    |    1.254     |
| SD3.5-M-Turbo       |   4   |   0.587   |   0.284   |   22.331   |   28.145    |   0.266   |   5.275    |    0.526     |
| + RTDMD             |   4   |   0.584   |   0.418   |   22.587   |   28.864    |   0.279   |   5.335    |    0.759     |
| + TDM-R1            |   4   |   0.823   |   0.944   |   22.047   |   29.635    |   0.274   |   5.127    |    1.005     |
| + MeanFlowNFT       |   4   |   0.649   |   0.459   |   22.769   |   28.997    |   0.288   |   5.401    |    0.886     |
| **+ DiffusionPOND** | **4** | **0.767** | **0.948** | **23.885** | **30.867**  | **0.328** | **5.608**  |  **1.346**   |

다단계 RL 후 증류를 거치는 방식과 소수 스텝 직접 RL의 비교(Order of RL and distillation)에서, 40스텝 Flow-GRPO를 거친 후 4스텝으로 증류하면 PickScore가 23.774에서 22.924로 하락(-0.850)하고 ImageReward가 1.422에서 1.293으로 감소(-0.129)한다. 
반면 증류된 4스텝 모델에 직접 DiffusionPOND를 적용하면 PickScore 23.885(+1.554), ImageReward 1.346(+0.820)을 달성하여 성능 침식을 피할 수 있음을 입증하였다.

Wan2.1-T2V-1.3B 기반 4-step 텍스트-투-비디오(T2V) 평가 결과는 다음과 같다.

| Method                |  NFE  | GPU Hours | VBench Total↑ | Quality↑  | Semantic↑ |    MQ↑    |    TA↑     |    VQ↑    |
| :-------------------- | :---: | :-------: | :-----------: | :-------: | :-------: | :-------: | :--------: | :-------: |
| Wan2.1-T2V-1.3B       | 50×2  |     –     |     82.65     |   83.30   |   80.08   |   0.480   |   -0.821   |   0.096   |
| + ReFL                | 50×2  |    329    |     82.82     |   83.46   |   80.23   |   0.398   |   -0.547   |   0.006   |
| + Flow-GRPO Fast      | 50×2  |    704    |     82.83     |   83.42   |   80.50   |   0.472   |   -0.712   |   0.157   |
| + DiffusionNFT        | 50×2  |   2,682   |     77.81     |   78.17   |   76.35   |   0.243   |   -1.770   |  -0.557   |
| + DiffusionNFT (best) | 50×2  |     –     |     82.98     |   83.37   |   81.42   |   0.982   |   -0.622   |   0.209   |
| + DiffusionART        |  50   |   1,113   |     75.30     |   78.18   |   63.75   |   3.561   |   -1.187   |   1.251   |
| + DiffusionART (best) |  50   |     –     |     81.72     |   83.11   |   76.12   |   2.935   |   -0.972   |   1.411   |
| Wan2.1-1.3B-rCM       |   4   |     –     |     83.70     |   84.57   |   80.21   |   0.326   |   -0.638   |   0.021   |
| + MeanFlowNFT         |   4   |   1,643   |     80.20     |   79.65   |   82.38   |   0.520   |   -0.557   |   0.151   |
| **+ DiffusionPOND**   | **4** |  **764**  |   **84.25**   | **85.14** | **80.69** | **0.705** | **-0.469** | **0.434** |

기존 다단계 RL 기법(DiffusionNFT, DiffusionART)은 장기 학습 시 정적 프레임 붕괴나 과포화 현상 같은 리워드 해킹에 빠지는 반면 DiffusionPOND는 764 GPU 시간만으로 최고 총점 84.25를 기록하며 자연스러운 움직임을 유지하였다.

![Figure 3](/assets/img/papers/2612.03900/fig3.png)
*Figure 3. Wan2.1-1.3B 기반 비디오 RL에서 기존 기법들의 프레임 정지 및 과포화 리워드 해킹 현상과 DiffusionPOND의 시각적 비교 (출처: 논문)*

증류 방식 확장성 실험에서 DiffusionPOND는 서로 다른 증류 목적식을 가진 rCM(sCM + DMD), AnyFlow(MeanFlow + DMD), SMD(궤적 회귀) 기반 4-step Wan2.1-1.3B 모델 모두에서 테스트 보상을 각각 +0.887, +0.441, +0.650 향상시켰다.

Wan2.1-T2V-14B 스케일링에서 4-step DiffusionPOND는 100개 VidProM 프롬프트에 대한 Gemini 3.8 Flash 블라인드 평가 결과, 50스텝 기본 모델 대비 10.9%, rCM 4스텝 초기화 대비 20.1% 품질 향상을 보였다.

MiniMax-H3-33B 모델에 Pika 초기화와 NFE = 6 조건으로 400 스텝 적용한 오디오-비디오 공동 생성 평가에서 비디오 VA-Judger 0.8005, 오디오 PAM 0.7475, Audiobox PQ 6.9419를 기록하여 오픈소스 모델 중 가장 우수한 종합 성능을 달성하였다.

Causal-rCM 2단계 자가 강제(Self-forcing) 인과적 비디오 모델에서도 청크 크기 3과 1 모두에서 복합 보상 및 모션, 텍스트 일치도가 일관되게 상승하였다.

![Figure 9](/assets/img/papers/2612.03900/fig9.svg)
*Figure 9. 노출 편향을 줄인 2단계 Causal-rCM 모델에서 청크 크기별로 측정된 자기회귀 비디오 RL의 보상 향상 추이 (출처: 논문)*

### 한계와 열린 질문

1. GenEval과 같은 이산형 메트릭 학습 시 후보 표본 간 동점(Tie) 비율이 62.7%에 달하고 그룹의 28.7%가 완전히 동률을 이루어 순위화의 변별력이 약화되는 현상이 존재한다. (Flow-GRPO 대비 GenEval 향상 폭이 제한되었다.)

2. 극단적인 음성 가중치 설정($$\rho \to 1$$) 시 순수 대조 방향만 남아 학습이 극도로 불안정해지는 민감도가 존재한다.

3. 크리틱 2개를 독립적으로 운용하며 4:1 비율로 학습시키는 구조는 단일 스텝 생성기 대비 추가 메모리와 연산 오버헤드를 발생시킨다. 대규모 모델(14B, 33B) 확장 시 LoRA를 적용했음에도 크리틱의 수렴성과 보정 오차가 생성기 파라미터 업데이트의 편향으로 이어지지 않는지 장기 학습 안정성에 대한 검증이 더 필요하다고 생각한다.

4. 비디오 실험에서 비교 대상인 DiffusionNFT와 DiffusionART는 각각 200 스텝 체크포인트와 1,000 스텝 체크포인트 간 급격한 성능 붕괴(Reward hacking)를 겪었다. DiffusionPOND 역시 더 큰 업데이트 횟수(예: 3,000~5,000 스텝 이상)에 노출되었을 때 시각적 아티팩트나 모드 축소가 발생하지 않는지에 대한 상한선 검증이 미흡하므로 추가연구가 이루어져야할 것 같다.

### 마치면서

**Gen AI 시대에 RL이** 한발 물러나 있다는 인상이 무색하게 이제는 초고속 Few-step diffusion과 비디오 생성 모델의 **성능 한계를 돌파하는 핵심 엔진으로서 RL이 깊숙이 결합하고 있음**을 이 논문을 통해 확인할 수 있었다. 개인적으로는 기존 diffusion RL pipeline의 고질적인 의존성을 덜어낸 설계 방식에서 가장 큰 의의를 찾고 싶다.
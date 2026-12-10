---
layout: post
title: "ManyUp: Multi-View Any Feature Upsampling"
subtitle:
description: "3D 포인트맵 기반으로 2D VFM 피처의 다중 뷰 업샘플링과 결합을 동시에 수행하는 ManyUp을 제안한 논문 리뷰"
tags: ["paper-review", "AI", "머신러닝"]
date: 2026-12-11 02:55:41 +0900
mathjax: true
author: Geunyeong Cho
published: false
---

논문 : [arXiv 2612.10935](https://arxiv.org/abs/2612.10935) · Hyeonseo Yu, Hyunah Ko, Mungyeom Kim et al.

### 배경
대규모 2D 웹 이미지 및 비전-언어 데이터셋으로 사전 학습된 2D 비전 파운데이션 모델(Visual Foundation Model, VFM)인 CLIP, SigLIP, DINOv2/v3 등은 풍부하고 일반화 능력이 뛰어난 시각 및 의미적 사전을 제공함. 이러한 2D VFM 피처를 재구성된 3D 기하 구조(Point Cloud 등)로 리프팅(lifting)하여 투영하는 방식은 개방형 어휘(open-vocabulary) 3D 장면 이해 및 로봇 조작 과제에서 널리 활용되고 있음. 그러나 2D VFM 피처를 다중 뷰 3D 장면으로 직접 리프팅하는 과정에는 기하 구조와 2D 피처 해상도 간의 불일치로 인한 해결 과제가 존재함.

### 문제 정의
2D VFM 피처를 3D로 리프팅할 때 크게 두 가지 상호 연관된 한계가 발생함.
첫째, 공간 해상도의 거칠음(coarse spatial resolution) 문제임. VFM은 주로 $14 \times 14$ 또는 $16 \times 16$ 픽셀 단위 패치 그리드로 토큰을 인코딩하므로, 단일 패치 토큰이 복수의 물체나 얇은 경계를 동시에 포함함. 이를 3D 포인트 구름으로 리프팅하면 같은 패치 내 서로 다른 3D 구조가 동일하고 과도하게 평활화된 피처를 상속받게 됨.
둘째, 교차 뷰 불일치(cross-view inconsistency) 문제임. VFM은 개별 이미지를 독립적으로 처리하므로 시점 변화, 가림, 조명 변화에 따라 동일한 3D 표면에 해당하는 픽셀 피처가 시점별로 변동함.
기존 연구인 AnyUp, NAF 등 피처 아그노스틱(feature-agnostic) 업샘플러는 단일 이미지 상에서 패치 토큰을 픽셀 수준으로 복원하지만, 다중 뷰 시각 정보를 활용하지 못하고 시점 간 피처 불일치를 증폭시킴. 반면 FiT3D, MVFM 등 3D 인식 인코더(3D-aware encoder)는 인코더를 파인튜닝하여 시점 간 유사도를 높이지만 패치 수준에서 작용하여 물체 경계가 블러링되고 VFM 본래의 의미 공간(semantic space)에서 이탈하는 현상이 발생함.

![Figure 2](/assets/img/papers/2612.10935/fig2.png)
*Figure 2. 기존 독립적 업샘플링 및 3D 인식 인코더의 한계와 ManyUp의 다중 뷰 일관성 비교 (출처: 논문)*

### 핵심 아이디어
공간 업샘플링과 교차 뷰 결합을 개별적으로 처리하지 않고, 오프더셸프(off-the-shelf) 기하 파운데이션 모델(Geometric Foundation Model, GFM)이 제공하는 3D 포인트맵을 명시적 기하 브리지로 사용하여 단일 피드포워드 패스에서 픽셀 수준 교차 뷰 3D 이웃 어텐션으로 동시에 수행함. 비유하자면, 여러 각도에서 찍은 도서관 서가 사진들을 개별적으로 해상도만 높이는 대신, 3D 공간 좌표라는 공통 색인표를 기준으로 각 픽셀 위치에서 가장 가까운 주변 서가 토큰들을 모든 각도의 사진에서 동시에 끌어와 선명하고 일관된 피처를 재구성하는 방식임.

### 방법
ManyUp은 임의의 동결된 VFM 인코더 $\mathcal{E}(\cdot)$와 N개의 RGB 이미지 $\{I_i\}_{i=1}^N$, GFM(예: VGGT-\Omega$)으로 예측한 픽셀 정렬 3D 포인트맵 $\{X_i\}_{i=1}^N$ 및 신뢰도 맵 $\{\omega_i\}_{i=1}^N$을 입력으로 받음.

입력 이미지 $I_i \in \mathbb{R}^{H \times W \times 3}$에서 추출된 거친 패치 피처 $p_i = \mathcal{E}(I_i) \in \mathbb{R}^{h \times w \times c}$ ($h = H/s, w = W/s$)에 대해, ManyUp은 픽셀 쿼리 인코더, 패치 키 인코더, 채널 아그노스틱 프로젝션을 통해 차원 $d = 128$의 픽셀 쿼리 $Q_i \in \mathbb{R}^{H \times W \times d}$와 패치 키 $K_i \in \mathbb{R}^{h \times w \times d}$를 형성함. 가공되지 않은 VFM 패치 토큰 $p_j(v)$는 밸류(Value)로 직접 사용됨.

각 쿼리 픽셀 $(i, u)$는 3D 좌표 $x_{i,u} = X_i(u) \in \mathbb{R}^3$에 매핑되며, 각 뷰 $j$의 패치 $v$는 신뢰도 가중 3D 중심점 $\mu_{j,v} \in \mathbb{R}^3$로 요약됨:

$$ \mu_{j,v} = \frac{\sum_{u \in P_{j,v} } \omega_j(u) X_j(u)}{\sum_{u \in P_{j,v} } \omega_j(u)} $$

- $\mu_{j,v}$: 뷰 $j$의 패치 $v$에 속한 픽셀들의 3D 중심점
- $P_{j,v}$: 뷰 $j$의 패치 $v$에 해당하는 $s \times s$ 픽셀 블록
- $\omega_j(u)$: 픽셀 $u$의 기하 신뢰도
- $X_j(u)$: 픽셀 $u$의 3D 좌표

계산 복잡도를 줄이기 위해 기하학적 클러스터링(Geometric Clustering)을 적용하여, 쿼리 픽셀이 속한 부모 패치 중심점 기준으로 모든 뷰에 걸쳐 3D 공간상 가장 가까운 $K = 2048$개의 키 패치를 검색하여 이웃 $\mathcal{N}_{3D}(i,u)$를 구성함. 각 쿼리 픽셀의 업샘플링된 피처 $q_i(u) \in \mathbb{R}^c$는 다음과 같이 가중 합산됨:

$$ q_i(u) = \sum_{(j,v) \in \mathcal{N}_{3D}(i,u)} \alpha_{(i,u),(j,v)} p_j(v) $$

- $q_i(u)$: 뷰 $i$의 픽셀 $u$ 위치에서 최종 생성된 업샘플링 피처
- $\alpha_{(i,u),(j,v)}$: 쿼리 $(i,u)$와 키 패치 $(j,v)$ 간의 소프트맥스 어텐션 가중치
- $p_j(v)$: 뷰 $j$ 패치 $v$의 원본 VFM 토큰

어텐션 로짓 $\ell_{(i,u),(j,v)}$는 상대적 3D 위치(3D RoPE)와 3D 패치 확장 경계(3D Patch Extent Bias) $b_{ext}$를 반영함:

$$ \ell_{(i,u),(j,v)} = s_{RoPE}\left(Q_i(u), K_j(v)\right) + b_{ext}\left(x_{i,u}, \mu_{j,v}, \Sigma_{j,v}\right) $$

- $s_{RoPE}$: 3D 회전 위치 임베딩이 적용된 쿼리-키 내적 유사도
- $b_{ext}$: 패치 내 픽셀들의 3D 공분산 $\Sigma_{j,v}$를 가우시안 분포로 모델링한 기하 편향

학습 손실 함수는 교차 뷰 일관성 손실 $\mathcal{L}_{cons}$와 로컬 크롭 감독 손실 $\mathcal{L}_{crop}$의 합 $\mathcal{L} = \lambda_{cons}\mathcal{L}_{cons} + \lambda_{crop}\mathcal{L}_{crop}$으로 구성됨 ($\lambda_{cons} = 0.3, \lambda_{crop} = 0.1$). 전 세대 연산 복잡도는 다중 뷰 전체 픽셀-패치 전역 어텐션의 $\mathcal{O}(N^2 H W h w (d+c))$에서 $\mathcal{O}(N H W \cdot K(d+c))$로 크게 감소함.

![Figure 3](/assets/img/papers/2612.10935/fig3.png)
*Figure 3. 3D 포인트맵 기반 기하학적 이웃 어텐션과 ManyUp의 아키텍처 구조 (출처: 논문)*

### 실험 결과
ScanNet++, Hypersim, CO3Dv2, DL3DV, BlendedMVS, Objaverse 등 13,315개의 다중 뷰 장면에서 학습을 진행함. 학습 시 DINOv3 ViT-H+/16, DINOv2 ViT-S/14, CLIP ViT-B/16, SigLIP 2 ViT-B/16, PixelCLIP ViT-B/16을 랜덤 샘플링하여 파인튜닝 없이 제로샷 인코더 아그노스틱 성능을 확보함.

ScanNet 및 Replica 데이터셋 대상 2D 개방형 어휘 의미론적 분할(LSeg 및 PixelCLIP 피처 기준) 평가 결과:
ScanNet 16-뷰 LSeg 평가에서 ManyUp은 mIoU 56.07%, Acc 81.80%를 기록하여 기존 2D 단일 인코더(53.88%, 80.76%), NeRF-DFF(52.59%, 79.01%), C3G(46.14%, 73.24%)를 상회함.
Replica 16-뷰 LSeg 평가에서도 mIoU 68.48%, Acc 91.05%로 최고 성능을 달성함.

![Figure 10](/assets/img/papers/2612.10935/fig10.png)
*Figure 10. ScanNet 및 Replica 데이터셋에서의 2D 개방형 어휘 의미론적 분할 시각화 비교 (출처: 논문)*

3D 선형 프로빙(Linear Probing) 평가 (DINOv3 피처 기반 3D 리프팅):
ScanNet200에서 mIoU 38.66%(GT 포인트맵) 및 37.56%(VGGT-\Omega$ 포인트맵)를 기록하여 기존 3D 전용 포인트 인코더인 Sonata(27.12%), Concerto(37.25%), Utonia(34.10%)의 단일 패스 성능을 넘어서며, Bilinear 리프팅(36.46%) 대비 향상됨.
ShapeNetPart 및 PartNetE 3D 파트 분할과 PartNet-Mobility 파트 인식 로봇 그래스핑(Grasping) 성능 평가:
DINOv3 백본 기준 ShapeNetPart mIoU 71.2%, PartNetE mIoU 51.9%, Grasping IoU16 78.8%, 첫 시도 성공률(Succ.@1) 53.8%를 달성하여 AnyUp(63.9%, 50.6%, 61.7%, 48.7%), Bilinear(65.8%, 50.0%, 72.3%, 52.1%) 대비 대폭 상승함.

![Figure 4](/assets/img/papers/2612.10935/fig4.png)
*Figure 4. ScanNet++ 및 ScanNet 실내 장면 포인트 구름에 대한 3D 피처 리프팅 결과 (출처: 논문)*

### 한계와 열린 질문
논문에서 명시한 한계:
첫째, ManyUp은 동결된 VFM 토큰의 가중 평균으로 피처를 합성하므로 입력 뷰 전체에서 포착되지 않은 카테고리/개념 정보는 복원할 수 없음.
둘째, 동적 장면에서 물체의 움직임이 있거나 3D 포인트맵 추정에 심각한 오차가 발생하는 경우 3D 이웃 구성이 오개치되어 교차 뷰 결합 품질이 저하됨.
셋째, 토큰마다 개별 2D 그리드 및 3D 패치를 정의하므로 비디오 VAE와 같이 시공간으로 압축된 다중 프레임 표상에는 직접 적용하기 어려움.

리뷰어 관점의 열린 질문:
첫째, VGGT-\Omega$ 등 오프더셸프 GFM의 포인트맵 정밀도에 의존하므로 시점 간 오목 영역이나 텍스처가 없는 벽면 등에서 3D K-NN 탐색의 견고성이 장기적으로 보장되는지 검증이 필요함.
둘째, $K=2048$ 고정 이웃 크기가 실시간 로봇 조작 제어 루프 환경에서 메모리 및 레이턴시 병목을 일으키지 않는지 다양한 에지 하드웨어 수준에서의 공정한 비교가 요구됨.

### 마치면서
<!-- ✏️ 내 생각 -->

<!-- ✏️ 마치면서에 내 생각을 쓰고, 다 고쳤으면 위의 published를 true로 -->

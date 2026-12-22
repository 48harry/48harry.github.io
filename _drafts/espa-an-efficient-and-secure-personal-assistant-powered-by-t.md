---
layout: post
title: "ESPA: An Efficient and Secure Personal Assistant Powered by Trillion-Parameter Models on Consumer Devices"
subtitle:
description: 데이터 이동을 줄여 MoE 모델을 모바일에서 돌려보자
tags:
  - paper-review
  - LLM
  - 성능
  - 보안
date: 2026-12-22 13:36:04 +0900
mathjax: true
author: Geunyeong Cho
published: true
---
논문 : [arXiv 2612.29160](https://arxiv.org/abs/2612.29160) · Zhixuan Liu, Ziyue Xu, Yixing Zhang et al.

### 배경

메일, 일정, 메신저를 대신 처리하는 개인 AI 비서는 기기에서 가장 민감한 데이터에 계속 접근해야 한다. 그런데 대부분은 클라우드 추론에 의존하므로 요청할 때마다 그 데이터가 모델 제공자에게 넘어간다. 로컬에서 작업을 조율하는 오픈소스 비서도 추론은 원격 API나 작은 로컬 모델에 맡긴다.

frontier 모델을 기기 안에서 직접 돌리면 제공자를 신뢰 경계 밖으로 뺄 수 있다. 문제는 열린 가중치 frontier 모델이 이미 조 단위 파라미터의 MoE 구조라는 점이다. DeepSeek-V4-Pro(1.6T, 토큰당 49B 활성)는 routed expert만 4비트로 765.6GiB를 차지해, 고급 노트북 GPU 메모리의 30배가 넘고 GPU와 호스트 메모리를 합친 것의 약 4배다.

### 문제 정의

저자들은 **메모리보다 큰 모델을 돌리는 상황에서 병목이 계산이 아니라 데이터 이동이며 그 이동의 상당 부분이 불필요하다고 본다.** 요청 하나의 지연 시간을 다음처럼 쓴다.

$$ T = \sum_{i=1}^{R} \left( t_{pre}(|P_i| - c_i) + n_i t_{tok} \right) $$

- $R$: 요청 하나에 필요한 모델 라운드 수
- $|P_i|$, $c_i$: $i$번째 라운드의 프롬프트 토큰 수와 이미 KV cache에 있는 prefix 길이
- $n_i$: 생성 토큰 수, $t_{pre}$, $t_{tok}$: prefill 시간과 토큰당 decode 시간

불필요한 이동은 세 층위에서 생긴다. 추론에서는 방금 내보낸 expert를 다시 읽는다. 맥락 처리에서는 앞부분을 요약으로 바꾸는 순간 KV cache가 무효가 되어 전체 기록을 다시 prefill한다. 도구 실행에서는 웹 페이지 하나를 읽을 때마다 라운드가 하나씩 늘어 쌓인 맥락을 다시 처리한다.

### 핵심 아이디어

(A)**ESPA**의 원칙은 데이터가 느린 경계를 최대 한 번만 건너고 이후에는 재사용되게 하며 외부와의 상호작용은 사용자가 승인한 것만 허용하는 것이다. 위 식의 항마다 구성 요소가 하나씩 붙는다.

![Figure 1](/assets/img/papers/2612.29160/fig1.svg)
*Figure 1. ESPA 전체 구조: LUMI 추론 엔진, Log-Structured Context, FusedSearch, 승인 기반 외부 접근 (출처: 논문)*

- LUMI는 expert를 저장장치, 호스트 메모리, GPU 메모리에 걸친 계층 캐시로 관리해 $t_{pre}$와 $t_{tok}$를 줄인다.
- Log-Structured Context(LSC)는 대화를 append-only 로그로 관리해 캐시된 prefix $c_i$를 최대화한다.
- FusedSearch는 검색, 페이지 읽기, 구절 선택을 도구 호출 하나로 묶어 $R$과 반환 텍스트를 줄인다.

보안은 추론을 기기 안에 두는 것에서 출발해, 무엇이 맥락에 들어오고 나가는지를 통제하는 문제로 좁힌다.

### 방법

LUMI는 MoE의 구조적 비대칭을 이용한다. attention, router, shared expert, embedding은 작고 모든 토큰이 쓰는 반면, routed expert는 파라미터 대부분을 차지하지만 드물게 쓰인다. DeepSeek-V4-Pro에서 전자는 약 17GiB, 23,424개 routed expert는 765.6GiB다. **밀집 부분은 GPU에 상주시키고 expert는 GPU ⊆ 호스트 ⊆ 저장장치의 포함 관계 캐시로 관리한다. 가중치가 읽기 전용이므로 GPU에서 내보내는 것은 메타데이터 갱신뿐**이다. 층마다 가장 자주 쓰는 expert를 위한 anchor 슬롯을 하나씩 둔다.

![Figure 3](/assets/img/papers/2612.29160/fig3.svg)
*Figure 3. LUMI의 3단 expert 캐시, wave 단위 prefill, 저장장치 읽기와 복사를 겹치는 decode (출처: 논문)*

decode 때는 층마다 GPU hit $h_1$, 호스트에만 있는 hit $h_2$, 저장장치 miss $m$으로 나누고, 호스트 복사를 저장장치 읽기와 겹쳐 이동 시간을 줄인다.

$$ t_{move} = \max\left( \frac{mb}{B_{ssd} }, \frac{h_2 b}{B_{h2d} } \right) + \frac{mb}{B_{h2d} } $$

- $b$: expert 한 개의 크기(DeepSeek-V4-Pro에서 33.47MiB)
- $B_{ssd}$, $B_{h2d}$: 저장장치 대역폭과 호스트에서 GPU로의 대역폭

전송 순서만 바꾸므로 출력은 그대로다. 남은 kernel launch 오버헤드(토큰당 약 12,000번)는 층마다 attention 영역과 expert 영역을 CUDA graph로 캡처해 없앤다. prefill은 GPU 슬롯 크기에 맞춘 wave 단위로 필요한 expert만 읽는다.

LSC는 로그 구조 저장장치에서 아이디어를 가져온다. KV cache를 통째로 재사용하려면 다음 프롬프트가 이전 프롬프트에 답변과 새 입력을 바이트 단위로 정확히 이어 붙인 것이어야 한다. 그래서 답변을 생성된 그대로 저장해 다시 쓰고, 창이 가득 차면 매 턴 조금씩 자르는 대신 드물게 크게 자른다. 기록이 예산 $B$를 넘으면 가장 오래된 라운드를 $\rho B$까지 잘라 500단어 이하 요약으로 바꾸고, 다시 $B$까지 자랄 때까지 자르는 지점을 고정한다. 이렇게 하면 턴당 평균 prefill 토큰이 창 크기와 무관하게 $\Delta/(1-\rho)$가 된다. 저자들은 평균 활용률 80%를 목표로 $\rho = 0.6$을 고른다. 창보다 큰 단일 입력은 생성 요약 대신 질문과 관련된 문장을 원문 그대로 뽑아 줄인다.

FusedSearch는 네 검색 엔진에 병렬로 질의해 3초 soft, 6초 hard 마감으로 결과를 모으고, 상위 3개 페이지를 3.8초 안에 병렬로 읽어 페이지당 최대 900자만 돌려준다.

보안 쪽은 다음과 같다.

- 도구, 기억, 웹에서 온 맥락 조각은 출처 표시와 함께 데이터로 감싼다.
- 사용자가 준 비밀번호는 대화별 보관소에 최대 2시간 두고 도구가 실행 시점에 넣으므로 모델이 보지 못한다.
- 메일 전송이나 검색처럼 네트워크를 넘는 모든 행동은 목적지와 내용을 보여 주고 승인을 받는다.
- 웹 페이지는 사용자 브라우저와 분리된 브라우저에서 공개 주소의 HTTPS만 연다.

![Figure 5](/assets/img/papers/2612.29160/fig5.png)
*Figure 5. 민감 정보 표시, 웹 조회 전송 기록, 사용자 브라우저와 분리된 웹 브라우저 (출처: 논문)*

### 실험 결과

기준 기기는 24GB GPU와 192GB 호스트 메모리를 가진 RTX 5090 노트북이다. MacBook Pro(M5 Max, 128GiB), iPhone 18 Pro Max(12GB) 등에서 2B부터 1.6T까지 11개 모델을 공개 형식 그대로 돌렸다.

- 노트북에서 1.6T DeepSeek-V4-Pro를 초당 2.07토큰으로 decode했다. expert 풀이 호스트 캐시보다 4.8배 큰 상태다. 기존 로컬 시스템이 보고한 최대 모델(753B)보다 2.1배 크다.
- 12GB GPU에서도 748B DeepSeek-V4.1-Flash 2비트 빌드가 초당 9.38토큰이었다. iPhone에서는 같은 모델이 초당 약 1.5토큰, 최대 메모리 1.2GB로 돌았고, 이는 기존 휴대폰 최대 모델(47B)의 16배다.
- 같은 기기 비교에서 메모리를 넘는 FP8 DeepSeek-V4.1-Flash는 oMLX 대비 decode가 0.55에서 8.30토큰/초로 15.1배, prefill이 9.7배 빨랐다. 메모리에 들어가는 8개 모델에서는 3개가 0.5% 이내로 같고 5개가 5~23% 빨랐다. iPhone에서는 LES보다 decode가 26% 빨랐다.
- 반대로 Q2 체크포인트 3개에서는 ds4와 Strata가 prefill이 7~20% 빨랐다. 이득은 모델 크기와 메모리의 비율이 클수록 커진다.

![Figure 6](/assets/img/papers/2612.29160/fig6.svg)
*Figure 6. MacBook Pro에서 체크포인트별 decode·prefill 처리량과 모델 크기 (출처: 논문)*

LUMI 분석도 자세하다. 무손실 설정에서 graph 캡처 결과는 kernel을 하나씩 실행한 결과와 bit 단위로 같았다. DeepSeek-V4-Pro 토큰 하나가 직렬 이동에서 1,020ms였는데, 전송을 겹치면 902ms, 층별 graph와 PCIe Gen5 드라이브를 쓰면 553ms로 줄었다. 이 중 297ms는 SSD에서 expert 약 98.5개를 읽는 시간으로, 남은 지연은 저장장치 대역폭이 결정한다. 기존 offloading 기법을 LUMI에 넣어 보면 추측 prefetch는 decode를 20% 느리게 했고, LFU 교체는 토큰 시간을 78% 늘렸으며, CPU expert 실행은 이득이 거의 없었다. expert 사용이 거의 균등하게 퍼져 있어 캐시 정책보다 용량이 적중률을 결정하기 때문이다.

LSC에서 KV cache를 턴 사이에 유지하면 MacBook Pro의 Qwen3.6 후속 턴 TTFT가 약 3초에서 0.05~0.08초로 줄었고 출력은 같았다. 약 288K 토큰 메시지를 약 1.66K 토큰으로 줄여도 세 모델 모두 숨긴 레코드를 맞혔고, 214,724 토큰 입력에서 TTFT가 84.28초에서 5.00초로 줄었다.

FusedSearch는 20개 질의에서 도구 호출을 4번에서 1번으로 줄였다. 모델에 돌려주는 글자 수 중앙값은 18,779자에서 3,087자로 6.3배 줄었고, 도구 시간 중앙값은 12.4초에서 6.8초였다.

### 한계와 열린 질문

저자들이 밝힌 실패 사례는 다음과 같다.

- 추출식 축약은 최신 질문 기준으로 문장을 뽑으므로 후속 질문에서 다른 문장을 뽑으면 KV cache가 어긋난다. 2,048 토큰 창에서 후속 TTFT가 1.73초에서 5.41초로 늘었다. 질문에 없는 개체가 빠질 수 있고 축약 실험은 합성 데이터다.
- KV 위치를 옮겨 재사용하는 방식은 비용만 모델링했고 출력 품질에 대한 영향은 평가하지 않았다.
- FusedSearch는 마감 때문에 평균 3개 중 1.85개 페이지만 읽는다(순차 읽기는 2.15개).

### 마치면서

지금 발전수준을 미루어 봤을때 개발자들(기업단위x, 개인)이 온프레미스 환경을 구축하기까지 1년정도본다. 다만 아직까진 민감데이터-상시비서 로컬화? 정도로만 보는게 적절할것같기도 하다.